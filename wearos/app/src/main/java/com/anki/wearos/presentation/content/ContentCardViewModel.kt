package com.anki.wearos.presentation.content

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.anki.wearos.data.api.dto.NotificationDto
import com.anki.wearos.data.repository.LearningRepository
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
    data class Error(val message: String) : ContentUiState
}

/** The interaction vocabulary — every tap is a network call to /notifications/{id}/interact, the
 * ONLY place these are interpreted (the Student Model update happens entirely server-side). This
 * ViewModel never grades anything itself.
 *
 * Pared down to only the actions that ask to be taught: "Too easy"/"Too difficult"/"Save for
 * later" went first (cognitive load, no educational payoff), then "Dismiss" and "Not relevant" —
 * Dismiss merely duplicated the watch's native swipe-back gesture, and "Not relevant" changed
 * nothing about what came next. Leaving is a gesture, not a button.
 *
 * Skip is NOT here — it is a request for a different teaching *strategy* on the same material,
 * with its own endpoint. */
enum class InteractionType(val apiValue: String, val label: String) {
    TEACH_ME_MORE("teach_me_more", "Teach me more"),
    SHOW_ANOTHER_ANALOGY("show_another_analogy", "Another analogy"),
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

    /** Skip replaces the card in place rather than navigating, so the student can press it
     * repeatedly and keep receiving new perspectives on the same material — which is the entire
     * point of the feature. The id therefore has to be mutable state, not the fixed nav argument. */
    private var currentNotificationId: String = startingNotificationId

    private val _uiState = MutableStateFlow<ContentUiState>(ContentUiState.Loading)
    val uiState: StateFlow<ContentUiState> = _uiState.asStateFlow()

    init {
        load(startingNotificationId)
    }

    private fun load(notificationId: String) {
        _uiState.value = ContentUiState.Loading
        viewModelScope.launch {
            try {
                currentNotificationId = notificationId
                _uiState.value = ContentUiState.Ready(repository.getNotification(notificationId))
            } catch (e: Exception) {
                _uiState.value = ContentUiState.Error("Couldn't load this — ${e.message}")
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
                _uiState.value = ContentUiState.Error("Couldn't send that — ${e.message}")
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
                    load(next)
                }
            } catch (e: Exception) {
                _uiState.value = ContentUiState.Error("Couldn't skip — ${e.message}")
            }
        }
    }
}
