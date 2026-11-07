package com.anki.wearos.presentation.content

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.anki.wearos.data.api.dto.NotificationDto
import com.anki.wearos.data.repository.LearningRepository
import com.anki.wearos.presentation.components.UserFacingError
import com.anki.wearos.presentation.components.toUserFacing
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import javax.inject.Inject

sealed interface ContentUiState {
    data object Loading : ContentUiState
    data class Ready(val notification: NotificationDto, val submitting: Boolean = false) : ContentUiState
    data class Responded(val followUpNotificationId: String?) : ContentUiState
    /** Every angle this material supports has been shown. An honest end state, not an error —
     * the backend refuses to reword an explanation just to have something to return. */
    data object Exhausted : ContentUiState
    /** Structured, already-humanised copy — never a raw exception message. See UserFacingError. */
    data class Error(val error: UserFacingError) : ContentUiState
}

/** The interaction vocabulary — every tap is a network call to /notifications/{id}/interact, the
 * ONLY place these are interpreted (the Student Model update happens entirely server-side). This
 * ViewModel never grades anything itself.
 *
 * Pared down to only the actions that ask to be taught: "Too easy"/"Too difficult"/"Save for
 * later" went first (cognitive load, no educational payoff), then "Dismiss" and "Not relevant" —
 * Dismiss merely duplicated the watch's native swipe-back gesture, and "Not relevant" changed
 * nothing about what came next. Leaving is a gesture, not a button. "Another analogy" went last:
 * it overlapped "Another way", which already asks for a different explanation.
 *
 * Skip is NOT here — it is a request for a different teaching *strategy* on the same material,
 * with its own endpoint. */
enum class InteractionType(val apiValue: String, val label: String) {
    TEACH_ME_MORE("teach_me_more", "Teach me more"),
}

@HiltViewModel
class ContentCardViewModel @Inject constructor(
    private val repository: LearningRepository,
    savedStateHandle: SavedStateHandle,
) : ViewModel() {

    private val startingNotificationId: String = checkNotNull(savedStateHandle["notificationId"])

    /** The study space this lesson belongs to, carried in from the library so the screen can show
     * the student where they are (DESIGN.md's hierarchy: Space → Type → Content → Actions).
     * Presentation only — it never influences what is taught. */
    val spaceTitle: String = savedStateHandle.get<String>("space").orEmpty()

    /** The space this lesson belongs to, so "Continue" can ask for the next opportunity inside it
     * without bouncing the student back to the library. Empty when the lesson was opened from a
     * path that doesn't know its space, in which case Continue is not offered at all. */
    val studySpaceId: String = savedStateHandle.get<String>("spaceId").orEmpty()

    /** Skip replaces the card in place rather than navigating, so the student can press it
     * repeatedly and keep receiving new perspectives on the same material — which is the entire
     * point of the feature. The id therefore has to be mutable state, not the fixed nav argument. */
    private var currentNotificationId: String = startingNotificationId

    private val _uiState = MutableStateFlow<ContentUiState>(ContentUiState.Loading)
    val uiState: StateFlow<ContentUiState> = _uiState.asStateFlow()

    init {
        load(startingNotificationId)
    }

    /** `showSkeleton = false` keeps the lesson currently on screen visible while the next one is
     * fetched, instead of blanking to a skeleton first.
     *
     * That matters for Skip and Continue specifically: the backend serves both from a precomputed
     * pool in tens of milliseconds, so a skeleton would appear and vanish faster than it could be
     * read — a flash of nothing, which reads as jank rather than as progress. NEW_DESIGN.MD asks
     * for exactly this ("avoid unnecessary loading, prefer pre-generated content"). The skeleton
     * is still used for the first load, where there is genuinely nothing to show yet. */
    private fun load(notificationId: String, showSkeleton: Boolean = true) {
        if (showSkeleton) _uiState.value = ContentUiState.Loading
        viewModelScope.launch {
            try {
                val notification = repository.getNotification(notificationId)
                currentNotificationId = notificationId
                _uiState.value = ContentUiState.Ready(notification)
            } catch (e: Exception) {
                _uiState.value = ContentUiState.Error(e.toUserFacing())
            }
        }
    }

    /** Re-run whatever failed. The error screen's one action (NEW_DESIGN.MD: errors are
     * actionable), and enough for every retryable case here — a failed load, interact or skip all
     * leave the lesson id untouched, so reloading it is the correct recovery in all three. */
    fun retry() {
        load(currentNotificationId)
    }

    /** "I'm done with this one — what's next in this space?"
     *
     * The explicit Continue step of the primary journey (open → choose → read → skip if desired →
     * continue). It reuses the same endpoint the library uses to open a space, so there is no new
     * server-side capability here; the student simply never has to go back to the library and tap
     * the same space again to keep studying. */
    fun continueInSpace() {
        val current = _uiState.value
        if (current !is ContentUiState.Ready || current.submitting) return
        if (studySpaceId.isBlank()) return
        _uiState.value = current.copy(submitting = true)

        viewModelScope.launch {
            try {
                val next = repository.nextInSpace(studySpaceId)
                currentNotificationId = next.id
                _uiState.value = ContentUiState.Ready(next)
            } catch (e: Exception) {
                _uiState.value = ContentUiState.Error(e.toUserFacing())
            }
        }
    }

    fun respond(interaction: InteractionType) {
        val current = _uiState.value
        if (current !is ContentUiState.Ready) return
        _uiState.value = current.copy(submitting = true)

        viewModelScope.launch {
            try {
                val result = repository.interact(currentNotificationId, interaction.apiValue)
                _uiState.value = ContentUiState.Responded(result.followUpNotificationId)
            } catch (e: Exception) {
                _uiState.value = ContentUiState.Error(e.toUserFacing())
            }
        }
    }

    /** "Not this — teach me the same material a different way."
     *
     * The backend decides WHICH different way (a different teaching strategy, and where possible
     * a different family of strategy entirely). The watch adds no logic here beyond asking. */
    fun skip() {
        val current = _uiState.value
        if (current !is ContentUiState.Ready) return
        _uiState.value = current.copy(submitting = true)

        viewModelScope.launch {
            try {
                val result = repository.skip(currentNotificationId)
                val next = result.nextNotificationId
                if (result.exhausted || next == null) {
                    _uiState.value = ContentUiState.Exhausted
                } else {
                    load(next, showSkeleton = false)
                }
            } catch (e: Exception) {
                _uiState.value = ContentUiState.Error(e.toUserFacing())
            }
        }
    }
}
