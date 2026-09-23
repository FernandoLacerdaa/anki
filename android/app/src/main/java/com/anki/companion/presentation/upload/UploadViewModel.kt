package com.anki.companion.presentation.upload

import android.content.ContentResolver
import android.net.Uri
import android.provider.OpenableColumns
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.anki.companion.data.repository.DocumentRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import java.io.File
import java.io.FileOutputStream
import javax.inject.Inject

/** One document on its way to becoming a Study Space. */
data class UploadItem(
    /** Stable identity for the list. The Uri itself is not reliable as a key — the same file can
     * legitimately be shared twice, and two shares of it must remain two separate rows. */
    val id: Long,
    val filename: String,
    val status: UploadStatus,
)

sealed interface UploadStatus {
    data object Pending : UploadStatus
    data object Uploading : UploadStatus
    /** The bytes are on the server. Processing (parse → concepts → lessons) continues there for
     * a minute or two; the phone's job is over. */
    data class Done(val documentId: String) : UploadStatus
    data class Failed(val message: String) : UploadStatus
}

data class UploadUiState(val items: List<UploadItem> = emptyList()) {
    val isBusy: Boolean
        get() = items.any { it.status is UploadStatus.Pending || it.status is UploadStatus.Uploading }
}

/**
 * Turns documents — picked in-app, or shared in from Gmail/Drive/Chrome — into uploads.
 *
 * All the intelligence (parsing, OCR, concept extraction, the knowledge graph, teaching
 * opportunities) happens backend-side after the POST. This app's entire job is to get the bytes
 * across with the right name on them, which is why so much of what follows is about names.
 */
@HiltViewModel
class UploadViewModel @Inject constructor(
    private val repository: DocumentRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow(UploadUiState())
    val uiState: StateFlow<UploadUiState> = _uiState.asStateFlow()

    /** Shares already consumed, so an Activity recreation (rotation, process death) that
     * re-delivers the same intent doesn't upload the same documents a second time. */
    private val handledShares = mutableSetOf<String>()

    private var nextId = 0L

    /**
     * Upload everything the student just handed us.
     *
     * Sequential, not parallel, and deliberately so: the backend serialises writes (one SQLite
     * writer) and each document kicks off an expensive ingestion pass. Firing a shared pack of
     * eight lecture PDFs at it simultaneously would contend for the write lock and buy nothing —
     * the student isn't waiting on this screen, since processing continues server-side either way.
     */
    fun uploadAll(uris: List<Uri>, contentResolver: ContentResolver, cacheDir: File) {
        if (uris.isEmpty()) return

        // No de-duplication here on purpose. Picking the same file twice is a deliberate act, and
        // the backend gives each upload its own storage key, so two uploads of one PDF are two
        // Study Spaces rather than a collision. Replay protection belongs only on the share path,
        // where the *system* can hand us the same intent twice without the student asking.
        val queued = uris.map { uri ->
            UploadItem(id = nextId++, filename = displayName(uri, contentResolver), status = UploadStatus.Pending)
        }
        _uiState.value = UploadUiState(_uiState.value.items + queued)

        viewModelScope.launch {
            uris.forEachIndexed { index, uri ->
                val item = queued[index]
                update(item.id) { it.copy(status = UploadStatus.Uploading) }
                try {
                    val document = uploadOne(uri, item.filename, contentResolver, cacheDir)
                    update(item.id) { it.copy(status = UploadStatus.Done(document)) }
                } catch (e: Exception) {
                    update(item.id) { it.copy(status = UploadStatus.Failed(userFacing(e))) }
                }
            }
        }
    }

    /** Share-sheet entry point. `shareKey` identifies the delivered intent so the same share is
     * never processed twice across Activity recreations. */
    fun uploadShared(shareKey: String, uris: List<Uri>, contentResolver: ContentResolver, cacheDir: File) {
        if (uris.isEmpty()) return
        if (!handledShares.add(shareKey)) return
        uploadAll(uris, contentResolver, cacheDir)
    }

    fun clearFinished() {
        _uiState.value = UploadUiState(_uiState.value.items.filter { it.status !is UploadStatus.Done })
    }

    private suspend fun uploadOne(
        uri: Uri,
        filename: String,
        contentResolver: ContentResolver,
        cacheDir: File,
    ): String {
        val mimeType = contentResolver.getType(uri) ?: "application/octet-stream"

        // The temp file is named after the ORIGINAL document, not after a timestamp. The name is
        // not cosmetic: the backend puts it in the storage key and falls back to it for the Study
        // Space's title when AI metadata generation fails. Uploading as `upload_1738...pdf` meant
        // a library of timestamps instead of a library of subjects — the opposite of the point.
        val tempFile = File(cacheDir, sanitize(filename))
        contentResolver.openInputStream(uri).use { input ->
            requireNotNull(input) { "Could not open the shared file" }
            FileOutputStream(tempFile).use { output -> input.copyTo(output) }
        }
        try {
            return repository.uploadDocument(tempFile, mimeType).id
        } finally {
            tempFile.delete()
        }
    }

    /**
     * The document's real name, as the sending app knows it.
     *
     * A shared Uri is a content:// handle, not a path — `uri.lastPathSegment` is frequently an
     * opaque id like `msg-f:15…`. OpenableColumns.DISPLAY_NAME is the only reliable source, and
     * providers are allowed to return nothing, so there is a fallback chain rather than a `!!`.
     */
    private fun displayName(uri: Uri, contentResolver: ContentResolver): String {
        runCatching {
            contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { cursor ->
                val column = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                if (column >= 0 && cursor.moveToFirst()) {
                    val name = cursor.getString(column)
                    if (!name.isNullOrBlank()) return name
                }
            }
        }
        return uri.lastPathSegment?.substringAfterLast('/')?.takeIf { it.isNotBlank() } ?: "document.pdf"
    }

    /** Keeps a provider-supplied name from escaping the cache directory. The name is attacker-
     * adjacent data — it comes from whichever app did the sharing. */
    private fun sanitize(filename: String): String =
        filename.substringAfterLast('/').replace("..", "_").take(200).ifBlank { "document.pdf" }

    private fun userFacing(e: Exception): String = when (e) {
        is java.net.UnknownHostException, is java.net.ConnectException ->
            "Can't reach your library. Check the connection."
        is java.net.SocketTimeoutException -> "The upload timed out. Try again."
        else -> "Upload failed. Try again."
    }

    private fun update(id: Long, transform: (UploadItem) -> UploadItem) {
        _uiState.value = UploadUiState(
            _uiState.value.items.map { if (it.id == id) transform(it) else it },
        )
    }
}
