package com.anki.companion.data.upload

import android.content.Context
import android.net.Uri
import android.provider.OpenableColumns
import com.anki.companion.data.api.userMessage
import com.anki.companion.data.repository.DocumentRepository
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import java.io.File
import java.io.FileOutputStream
import javax.inject.Inject
import javax.inject.Singleton

/** One document on its way to becoming a Study Space. */
data class UploadItem(
    /** Stable identity for the list. Not the Uri — the same file can legitimately be shared twice,
     * and two shares of it must remain two separate rows. */
    val id: Long,
    val filename: String,
    /** Where it is going: a folder id, or null for unfiled. Lets each screen show only the uploads
     * that will land on it. */
    val folderId: String?,
    val status: UploadStatus,
)

sealed interface UploadStatus {
    data object Pending : UploadStatus
    data object Uploading : UploadStatus
    /** On the server. Processing continues there; the library takes over showing its state. */
    data object Done : UploadStatus
    data class Failed(val message: String) : UploadStatus
}

/**
 * Every upload in flight, app-wide.
 *
 * This used to live in the Add screen's ViewModel, which was fine while uploading happened in one
 * place. It now starts from two — the library's top level and the inside of a folder — and an
 * upload must survive the student navigating between them: start one in "Statistics", go back to
 * the library, and it still has to finish and still has to land in "Statistics". A screen-scoped
 * ViewModel dies with its screen, so the queue lives here, in a singleton with its own scope.
 *
 * `completions` ticks every time a document finishes uploading, so whichever library screen is
 * showing can refresh and replace the in-flight row with the real card.
 */
@Singleton
class UploadCoordinator @Inject constructor(
    private val repository: DocumentRepository,
    @ApplicationContext private val context: Context,
) {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    private val _uploads = MutableStateFlow<List<UploadItem>>(emptyList())
    val uploads: StateFlow<List<UploadItem>> = _uploads.asStateFlow()

    private val _completions = MutableStateFlow(0)
    val completions: StateFlow<Int> = _completions.asStateFlow()

    /**
     * Serialises uploads across ALL callers. The backend has one SQLite writer and each document
     * starts an expensive ingestion pass, so two screens each firing their own batch at once would
     * only contend for the write lock. One queue, one upload at a time, in the order asked.
     */
    private val sequential = Mutex()

    private var nextId = 0L

    /** Upload documents, filing each into [folderId] (null = unfiled) as it is created. */
    fun upload(uris: List<Uri>, folderId: String?) {
        if (uris.isEmpty()) return
        val queued = uris.map { uri ->
            UploadItem(id = nextId++, filename = displayName(uri), folderId = folderId, status = UploadStatus.Pending)
        }
        _uploads.update { it + queued }

        scope.launch {
            sequential.withLock {
                uris.forEachIndexed { index, uri ->
                    val item = queued[index]
                    set(item.id, UploadStatus.Uploading)
                    try {
                        uploadOne(uri, item.filename, folderId)
                        set(item.id, UploadStatus.Done)
                        _completions.update { it + 1 }
                    } catch (e: Exception) {
                        set(item.id, UploadStatus.Failed(userFacing(e)))
                    }
                }
            }
        }
    }

    /** Drop finished rows — once uploaded, the document is a real card in the library and the
     * in-flight row would just be a duplicate of it. Failures stay so they can't be missed. */
    fun clearFinished() {
        _uploads.update { items -> items.filter { it.status !is UploadStatus.Done } }
    }

    fun dismiss(id: Long) {
        _uploads.update { items -> items.filterNot { it.id == id } }
    }

    private suspend fun uploadOne(uri: Uri, filename: String, folderId: String?) {
        val resolver = context.contentResolver
        val mimeType = resolver.getType(uri) ?: "application/octet-stream"

        // Named after the ORIGINAL document, not a timestamp: the backend uses the name for the
        // storage key and as the Study Space's title when AI metadata fails. A library of
        // `upload_1738….pdf` is the opposite of a library of subjects.
        val tempFile = File(context.cacheDir, sanitize(filename))
        resolver.openInputStream(uri).use { input ->
            requireNotNull(input) { "Could not open the file" }
            FileOutputStream(tempFile).use { output -> input.copyTo(output) }
        }
        try {
            repository.uploadDocument(tempFile, mimeType, folderId)
        } finally {
            tempFile.delete()
        }
    }

    /** The document's real name. A content:// Uri's last path segment is often an opaque id, so
     * OpenableColumns.DISPLAY_NAME is the source, with a fallback chain since providers may return
     * nothing. */
    private fun displayName(uri: Uri): String {
        runCatching {
            context.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { cursor ->
                val column = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                if (column >= 0 && cursor.moveToFirst()) {
                    val name = cursor.getString(column)
                    if (!name.isNullOrBlank()) return name
                }
            }
        }
        return uri.lastPathSegment?.substringAfterLast('/')?.takeIf { it.isNotBlank() } ?: "document.pdf"
    }

    /** A provider-supplied name must not escape the cache directory — it comes from whichever app
     * did the sharing. */
    private fun sanitize(filename: String): String =
        filename.substringAfterLast('/').replace("..", "_").take(200).ifBlank { "document.pdf" }

    private fun userFacing(e: Exception): String = when (e) {
        is java.net.UnknownHostException, is java.net.ConnectException ->
            "Can't reach your library. Check the connection."
        is java.net.SocketTimeoutException -> "The upload timed out. Try again."
        is java.io.FileNotFoundException, is SecurityException -> "Couldn't read that file."
        // The server's own sentence: the monthly upload limit, a file over the size limit.
        is retrofit2.HttpException -> e.userMessage("Upload failed. Try again.")
        else -> "Upload failed. Try again."
    }

    private fun set(id: Long, status: UploadStatus) {
        _uploads.update { items -> items.map { if (it.id == id) it.copy(status = status) else it } }
    }
}
