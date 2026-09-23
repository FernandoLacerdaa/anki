package com.anki.wearos.presentation.library

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.anki.wearos.data.api.dto.StudySpaceCardDto
import com.anki.wearos.data.repository.LearningRepository
import com.anki.wearos.presentation.components.UserFacingError
import com.anki.wearos.presentation.components.toUserFacing
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import javax.inject.Inject

sealed interface LibraryUiState {
    data object Loading : LibraryUiState
    /** `pendingDelete` non-null means the student long-pressed a space and is being asked to
     * confirm removal — the confirmation is a state of the library, not a separate screen, so it
     * survives recomposition and a swipe-back cancels it cleanly. */
    data class Ready(
        val spaces: List<StudySpaceCardDto>,
        val opening: Boolean = false,
        val pendingDelete: StudySpaceCardDto? = null,
        /** A space failed to open. Shown inline under the list rather than replacing it: the
         * library is still perfectly usable, and blanking a working screen to report that one tap
         * failed loses more than it explains. */
        val openFailure: UserFacingError? = null,
    ) : LibraryUiState
    data object Empty : LibraryUiState
    data class Error(val error: UserFacingError) : LibraryUiState
}

/** The Study Library is the watch's home (IMPROVEMENTS.md). It lists Study Spaces — a single
 * lightweight API call — and, when the student taps one, asks the backend what to teach next
 * INSIDE that space. Zero business logic here: the library is a list, the selection is a
 * server call; all the reasoning stays in the backend. */
@HiltViewModel
class LibraryViewModel @Inject constructor(
    private val repository: LearningRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow<LibraryUiState>(LibraryUiState.Loading)
    val uiState: StateFlow<LibraryUiState> = _uiState.asStateFlow()

    init {
        refresh()
    }

    fun refresh() {
        _uiState.value = LibraryUiState.Loading
        viewModelScope.launch {
            try {
                val spaces = repository.listStudySpaces()
                _uiState.value = if (spaces.isEmpty()) LibraryUiState.Empty else LibraryUiState.Ready(spaces)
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
        _uiState.value = current.copy(opening = true, openFailure = null)
        viewModelScope.launch {
            try {
                val notification = repository.nextInSpace(studySpaceId)
                _uiState.value = current.copy(opening = false, openFailure = null)
                onOpened(notification.id)
            } catch (e: Exception) {
                // Previously this swallowed the failure entirely: the card un-dimmed and nothing
                // else happened, so a tap on an unreachable backend looked like the app had
                // ignored the student. Silence is not an acceptable response to a tap.
                _uiState.value = current.copy(opening = false, openFailure = e.toUserFacing())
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
        _uiState.value = if (remaining.isEmpty()) LibraryUiState.Empty else current.copy(spaces = remaining, pendingDelete = null)
        viewModelScope.launch {
            try {
                repository.deleteStudySpace(target.id)
            } catch (e: Exception) {
                refresh()
            }
        }
    }
}
