package com.anki.wearos.presentation.library

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.anki.wearos.data.api.dto.StudySpaceCardDto
import com.anki.wearos.data.repository.LearningRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import javax.inject.Inject

sealed interface LibraryUiState {
    data object Loading : LibraryUiState
    data class Ready(val spaces: List<StudySpaceCardDto>, val opening: Boolean = false) : LibraryUiState
    data object Empty : LibraryUiState
    data class Error(val message: String) : LibraryUiState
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
                _uiState.value = LibraryUiState.Error("Can't reach the backend — check your connection.")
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
        _uiState.value = current.copy(opening = true)
        viewModelScope.launch {
            try {
                val notification = repository.nextInSpace(studySpaceId)
                _uiState.value = current.copy(opening = false)
                onOpened(notification.id)
            } catch (e: Exception) {
                _uiState.value = current.copy(opening = false)
            }
        }
    }

    fun deleteSpace(studySpaceId: String) {
        viewModelScope.launch {
            try {
                repository.deleteStudySpace(studySpaceId)
                // Optimistic: drop it from the list immediately, matching the backend's instant
                // soft-delete (cleanup finishes asynchronously server-side).
                val current = _uiState.value
                if (current is LibraryUiState.Ready) {
                    val remaining = current.spaces.filterNot { it.id == studySpaceId }
                    _uiState.value = if (remaining.isEmpty()) LibraryUiState.Empty else current.copy(spaces = remaining)
                }
            } catch (e: Exception) {
                refresh()
            }
        }
    }
}
