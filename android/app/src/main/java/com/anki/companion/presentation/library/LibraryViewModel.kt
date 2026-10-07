package com.anki.companion.presentation.library

import android.net.Uri
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.anki.companion.data.api.dto.FolderDto
import com.anki.companion.data.api.dto.StudySpaceCardDto
import com.anki.companion.data.repository.DocumentRepository
import com.anki.companion.data.upload.UploadCoordinator
import com.anki.companion.data.upload.UploadItem
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.drop
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import javax.inject.Inject

sealed interface LibraryUiState {
    data object Loading : LibraryUiState
    data class Ready(
        /** The folder being viewed, or null at the top level. */
        val folder: FolderDto?,
        /** Shelves. Only populated at the top level — folders don't nest. */
        val folders: List<FolderDto>,
        /** Documents in this scope: unfiled ones at the top level, this folder's inside it. */
        val spaces: List<StudySpaceCardDto>,
        val pendingDelete: StudySpaceCardDto? = null,
        val acting: StudySpaceCardDto? = null,
        val creatingFolder: Boolean = false,
        val confirmingFolderRemoval: Boolean = false,
    ) : LibraryUiState
    data class Error(val message: String) : LibraryUiState
}

/**
 * The library, at one scope: the top level, or the inside of one folder.
 *
 * One ViewModel for both because the two screens are the same idea at different heights — a list
 * of documents you can add to, open, move and remove. The only difference is `folderId`, which
 * decides which documents are shown and where a new upload lands. Two near-identical ViewModels
 * would drift; one with a scope can't.
 */
@HiltViewModel
class LibraryViewModel @Inject constructor(
    private val repository: DocumentRepository,
    private val uploads: UploadCoordinator,
    savedStateHandle: SavedStateHandle,
) : ViewModel() {

    /** null = the library's top level. */
    val folderId: String? = savedStateHandle.get<String>("folderId")?.takeIf { it.isNotBlank() }

    private val _uiState = MutableStateFlow<LibraryUiState>(LibraryUiState.Loading)
    val uiState: StateFlow<LibraryUiState> = _uiState.asStateFlow()

    /** Uploads headed for THIS scope only. An upload into "Statistics" shows inside Statistics,
     * not at the top level — the student sees each document arriving where it will live. */
    val inFlight: StateFlow<List<UploadItem>> = uploads.uploads
        .map { items -> items.filter { it.folderId == folderId } }
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), emptyList())

    private var pollJob: Job? = null

    init {
        load(showSkeleton = true)
        // When an upload finishes, its in-flight row should become a real card. Skipping the first
        // emission, which is just the counter's current value at subscription.
        viewModelScope.launch {
            uploads.completions.drop(1).collect {
                load(showSkeleton = false)
                uploads.clearFinished()
            }
        }
    }

    fun refresh() = load(showSkeleton = true)

    /** `showSkeleton = false` is for refreshes the student didn't ask for — a poll, an upload
     * finishing. Blanking the list to a skeleton every four seconds would be worse than stale. */
    private fun load(showSkeleton: Boolean) {
        if (showSkeleton) _uiState.value = LibraryUiState.Loading
        viewModelScope.launch {
            try {
                val folders = repository.listFolders()
                val spaces = repository.listStudySpaces().filter { it.folderId == folderId }
                val folder = folderId?.let { id -> folders.firstOrNull { it.id == id } }

                if (folderId != null && folder == null) {
                    // The folder was removed (here or on another device). Nothing sensible to show.
                    _uiState.value = LibraryUiState.Error("This folder no longer exists.")
                    return@launch
                }

                val previous = _uiState.value as? LibraryUiState.Ready
                _uiState.value = LibraryUiState.Ready(
                    folder = folder,
                    folders = if (folderId == null) folders else emptyList(),
                    spaces = spaces,
                    // Keep any dialog that was open across a background refresh.
                    pendingDelete = previous?.pendingDelete,
                    acting = previous?.acting,
                    creatingFolder = previous?.creatingFolder ?: false,
                    confirmingFolderRemoval = previous?.confirmingFolderRemoval ?: false,
                )
                schedulePollIfProcessing(spaces)
            } catch (e: Exception) {
                if (showSkeleton || _uiState.value !is LibraryUiState.Ready) {
                    _uiState.value = LibraryUiState.Error(userFacing(e))
                }
                // A failed *background* refresh keeps the last good list rather than replacing it
                // with an error — one dropped poll shouldn't blank a working screen.
            }
        }
    }

    /**
     * While any document here is still being built, check back every few seconds.
     *
     * Without this, "Building…" never turned into "Ready" — the list was fetched once and then
     * frozen, so a 500-page book that finished in six minutes still looked unfinished ten minutes
     * later. Polling stops by itself the moment nothing is in progress, so an idle library costs
     * nothing.
     */
    private fun schedulePollIfProcessing(spaces: List<StudySpaceCardDto>) {
        pollJob?.cancel()
        if (spaces.none { it.status == "uploaded" || it.status == "processing" }) return
        pollJob = viewModelScope.launch {
            delay(POLL_INTERVAL_MS)
            if (isActive) load(showSkeleton = false)
        }
    }

    // --- Adding ---------------------------------------------------------------------------------

    /** Files land in whatever scope this screen is: unfiled at the top level, this folder inside
     * one. The backend files it in the same request, so it never appears in the wrong place. */
    fun add(uris: List<Uri>) = uploads.upload(uris, folderId)

    fun dismissUpload(id: Long) = uploads.dismiss(id)

    // --- Per-document actions -------------------------------------------------------------------

    fun openActions(space: StudySpaceCardDto) = updateReady { it.copy(acting = space) }

    fun closeActions() = updateReady { it.copy(acting = null) }

    fun requestDelete(space: StudySpaceCardDto) = updateReady { it.copy(acting = null, pendingDelete = space) }

    fun cancelDelete() = updateReady { it.copy(pendingDelete = null) }

    /** Drops the card at once — the backend soft-deletes instantly and purges in the background.
     * On failure, re-fetch so the list reverts to the truth instead of a guess. */
    fun confirmDelete() {
        val current = _uiState.value as? LibraryUiState.Ready ?: return
        val target = current.pendingDelete ?: return
        _uiState.value = current.copy(spaces = current.spaces.filterNot { it.id == target.id }, pendingDelete = null)
        viewModelScope.launch {
            try {
                repository.deleteStudySpace(target.id)
            } catch (e: Exception) {
                load(showSkeleton = false)
            }
        }
    }

    fun moveTo(destinationFolderId: String?) {
        val current = _uiState.value as? LibraryUiState.Ready ?: return
        val space = current.acting ?: return
        // It leaves this scope immediately; the move is cheap and almost never fails.
        _uiState.value = current.copy(spaces = current.spaces.filterNot { it.id == space.id }, acting = null)
        viewModelScope.launch {
            try {
                repository.moveToFolder(space.id, destinationFolderId)
            } catch (e: Exception) {
                // fall through to the reload, which restores the truth
            }
            load(showSkeleton = false)
        }
    }

    /** Every shelf, for the "move to" list — needed inside a folder too, where `folders` is empty
     * because folders don't nest. */
    suspend fun allFolders(): List<FolderDto> = runCatching { repository.listFolders() }.getOrDefault(emptyList())

    // --- Folders (top level) --------------------------------------------------------------------

    fun startCreatingFolder() = updateReady { it.copy(creatingFolder = true) }

    fun cancelCreatingFolder() = updateReady { it.copy(creatingFolder = false) }

    fun createFolder(name: String) {
        if (name.isBlank()) return
        updateReady { it.copy(creatingFolder = false) }
        viewModelScope.launch {
            runCatching { repository.createFolder(name.trim()) }
            load(showSkeleton = false)
        }
    }

    // --- This folder (folder level) -------------------------------------------------------------

    fun requestRemoveFolder() = updateReady { it.copy(confirmingFolderRemoval = true) }

    fun cancelRemoveFolder() = updateReady { it.copy(confirmingFolderRemoval = false) }

    /** Removes the shelf only; its documents survive, unfiled. `onRemoved` navigates back, since
     * the screen we're on is the folder that just stopped existing. */
    fun removeFolder(onRemoved: () -> Unit) {
        val id = folderId ?: return
        updateReady { it.copy(confirmingFolderRemoval = false) }
        viewModelScope.launch {
            runCatching { repository.deleteFolder(id) }
            onRemoved()
        }
    }

    private fun updateReady(transform: (LibraryUiState.Ready) -> LibraryUiState.Ready) {
        val current = _uiState.value as? LibraryUiState.Ready ?: return
        _uiState.value = transform(current)
    }

    private fun userFacing(e: Exception): String = when (e) {
        is java.net.UnknownHostException, is java.net.ConnectException, is java.net.SocketTimeoutException ->
            "Check that the backend is running and you're on the same Wi-Fi."
        else -> "Something went wrong loading your library."
    }

    private companion object {
        const val POLL_INTERVAL_MS = 4_000L
    }
}
