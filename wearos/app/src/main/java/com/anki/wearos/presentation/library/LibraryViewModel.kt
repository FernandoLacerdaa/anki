package com.anki.wearos.presentation.library

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.anki.wearos.data.api.dto.FolderDto
import com.anki.wearos.data.api.dto.StudySpaceCardDto
import com.anki.wearos.data.repository.LearningRepository
import com.anki.wearos.presentation.components.UserFacingError
import com.anki.wearos.presentation.components.toUserFacing
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import javax.inject.Inject

sealed interface LibraryUiState {
    data object Loading : LibraryUiState
    /** `pendingDelete` non-null means the student long-pressed a space and is being asked to
     * confirm removal — the confirmation is a state of the library, not a separate screen, so it
     * survives recomposition and a swipe-back cancels it cleanly. */
    data class Ready(
        /** Shelves — only at the top level, since folders don't nest. */
        val folders: List<FolderDto>,
        /** Documents in this scope: unfiled ones at the top level, this folder's inside one. */
        val spaces: List<StudySpaceCardDto>,
        /** The folder being viewed, or null at the top level. */
        val folder: FolderDto? = null,
        val opening: Boolean = false,
        /** The space being opened, so its card alone can say "Opening…". */
        val openingId: String? = null,
        val pendingDelete: StudySpaceCardDto? = null,
        /** A space failed to open. Shown inline under the list rather than replacing it: the
         * library is still perfectly usable, and blanking a working screen to report that one tap
         * failed loses more than it explains. */
        val openFailure: UserFacingError? = null,
    ) : LibraryUiState
    data object Empty : LibraryUiState
    data class Error(val error: UserFacingError) : LibraryUiState
}

/** The Study Library — the watch's home, organized exactly like the phone's: shelves first, then
 * the documents that aren't on one. Tapping a shelf opens the same screen scoped to that folder;
 * tapping a document asks the backend what to teach next INSIDE it.
 *
 * One ViewModel for both levels — `folderId` is the only difference — so the top level and the
 * inside of a folder can't drift apart. Zero business logic: the library is a list, the selection is
 * a server call, all the reasoning stays in the backend. */
@HiltViewModel
class LibraryViewModel @Inject constructor(
    private val repository: LearningRepository,
    savedStateHandle: SavedStateHandle,
) : ViewModel() {

    /** null = the library's top level. */
    val folderId: String? = savedStateHandle.get<String>("folderId")?.takeIf { it.isNotBlank() }

    private val _uiState = MutableStateFlow<LibraryUiState>(LibraryUiState.Loading)
    val uiState: StateFlow<LibraryUiState> = _uiState.asStateFlow()

    init {
        refresh()
    }

    fun refresh() {
        _uiState.value = LibraryUiState.Loading
        viewModelScope.launch {
            try {
                // Both lists at once: two round trips in series on a watch radio is a visible wait.
                val (folders, allSpaces) = coroutineScope {
                    val f = async { repository.listFolders() }
                    val s = async { repository.listStudySpaces() }
                    f.await() to s.await()
                }
                val spaces = allSpaces.filter { it.folderId == folderId }
                val folder = folderId?.let { id -> folders.firstOrNull { it.id == id } }
                val shelves = if (folderId == null) folders else emptyList()

                _uiState.value = when {
                    // The folder was removed from the phone while this screen was open.
                    folderId != null && folder == null -> LibraryUiState.Empty
                    spaces.isEmpty() && shelves.isEmpty() -> LibraryUiState.Empty
                    else -> LibraryUiState.Ready(folders = shelves, spaces = spaces, folder = folder)
                }
            } catch (e: Exception) {
                _uiState.value = LibraryUiState.Error(e.toUserFacing())
            }
        }
    }

    /** Opens a Study Space: asks the backend for the next teaching opportunity in it, then hands
     * the resulting notification id to the caller to navigate to. The backend serves this from a
     * precomputed pool, so it returns almost instantly.
     *
     * The `opening` flag is reset to idle BEFORE navigating. This is the fix for the "open one
     * space, go back, second space does nothing" bug (CORRECT.md Task 3): this ViewModel is
     * retained on the library's back-stack entry, so if `opening` stayed true after navigating
     * away, returning to the library would render every card `enabled = !opening` = disabled, and
     * further taps would be silently ignored. The flag describes a transient action, not durable
     * state, so it must not outlive the action. */
    fun openSpace(studySpaceId: String, onOpened: (notificationId: String) -> Unit) {
        val current = _uiState.value
        if (current !is LibraryUiState.Ready || current.opening) return
        _uiState.value = current.copy(opening = true, openingId = studySpaceId, openFailure = null)
        viewModelScope.launch {
            try {
                val notification = repository.nextInSpace(studySpaceId)
                _uiState.value = current.copy(opening = false, openingId = null, openFailure = null)
                onOpened(notification.id)
            } catch (e: Exception) {
                // Previously this swallowed the failure entirely: the card un-dimmed and nothing
                // else happened, so a tap on an unreachable backend looked like the app had
                // ignored the student. Silence is not an acceptable response to a tap.
                _uiState.value = current.copy(opening = false, openingId = null, openFailure = e.toUserFacing())
            }
        }
    }

    /** Long-press on a space → ask to confirm. Deletion is irreversible and an accidental tap on a
     * watch is easy, so it never happens on a single gesture. */
    fun requestDelete(space: StudySpaceCardDto) {
        val current = _uiState.value
        if (current is LibraryUiState.Ready) _uiState.value = current.copy(pendingDelete = space)
    }

    fun cancelDelete() {
        val current = _uiState.value
        if (current is LibraryUiState.Ready) _uiState.value = current.copy(pendingDelete = null)
    }

    /** Confirmed removal. Optimistically drops the space from the list at once — matching the
     * backend's instant soft-delete (the heavy cleanup runs asynchronously server-side) — so the
     * library responds immediately. On failure, re-fetch to restore the true state. */
    fun confirmDelete() {
        val current = _uiState.value
        val target = (current as? LibraryUiState.Ready)?.pendingDelete ?: return
        val remaining = current.spaces.filterNot { it.id == target.id }
        // Only truly empty if there are no shelves either — deleting the last unfiled document
        // must not hide folders that still have documents in them.
        _uiState.value = if (remaining.isEmpty() && current.folders.isEmpty()) {
            LibraryUiState.Empty
        } else {
            current.copy(spaces = remaining, pendingDelete = null)
        }
        viewModelScope.launch {
            try {
                repository.deleteStudySpace(target.id)
            } catch (e: Exception) {
                refresh()
            }
        }
    }
}
