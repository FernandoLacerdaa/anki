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
    data class Error(val message: String) : ContentUiState
}

/** FINAL_STEP Part 4's exact interaction vocabulary — every tap is a network call to
 * /notifications/{id}/interact, which is the ONLY place these interactions are interpreted
 * (the Student Model update happens entirely server-side). This ViewModel never grades
 * anything itself. */
enum class InteractionType(val apiValue: String, val label: String) {
    DISMISS("dismiss", "Dismiss"),
    SAVE_FOR_LATER("save_for_later", "Save for later"),
    TEACH_ME_MORE("teach_me_more", "Teach me more"),
    SHOW_ANOTHER_ANALOGY("show_another_analogy", "Another analogy"),
    TOO_EASY("too_easy", "Too easy"),
    TOO_DIFFICULT("too_difficult", "Too difficult"),
    NOT_RELEVANT("not_relevant", "Not relevant"),
}

@HiltViewModel
class ContentCardViewModel @Inject constructor(
    private val repository: LearningRepository,
    savedStateHandle: SavedStateHandle,
) : ViewModel() {

    private val notificationId: String = checkNotNull(savedStateHandle["notificationId"])

    private val _uiState = MutableStateFlow<ContentUiState>(ContentUiState.Loading)
    val uiState: StateFlow<ContentUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            try {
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
                val result = repository.interact(notificationId, interaction.apiValue)
                _uiState.value = ContentUiState.Responded(result.followUpNotificationId)
            } catch (e: Exception) {
                _uiState.value = ContentUiState.Error("Couldn't send that — ${e.message}")
            }
        }
    }
}
