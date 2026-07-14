package com.anki.wearos.presentation.home

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.anki.wearos.data.repository.LearningRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import javax.inject.Inject

sealed interface HomeUiState {
    data object Loading : HomeUiState
    data class Ready(val notificationId: String, val headline: String) : HomeUiState
    data object Empty : HomeUiState // orchestrator has nothing eligible right now
    data class Error(val message: String) : HomeUiState
}

/** Zero business logic: this ViewModel's only job is "ask the backend for the next thing to
 * teach, show a loading/empty/error state, hand off to ContentCardScreen." The decision of
 * WHAT to show was already made server-side by the Learning Orchestrator. */
@HiltViewModel
class HomeViewModel @Inject constructor(
    private val repository: LearningRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow<HomeUiState>(HomeUiState.Loading)
    val uiState: StateFlow<HomeUiState> = _uiState.asStateFlow()

    init {
        loadNext()
    }

    fun loadNext() {
        _uiState.value = HomeUiState.Loading
        viewModelScope.launch {
            try {
                val queued = repository.getQueuedNotifications()
                val notification = queued.firstOrNull() ?: repository.generateNotification()
                _uiState.value = HomeUiState.Ready(notification.id, notification.headline)
            } catch (e: retrofit2.HttpException) {
                _uiState.value = if (e.code() == 404) HomeUiState.Empty else HomeUiState.Error("Server error (${e.code()})")
            } catch (e: java.io.IOException) {
                _uiState.value = HomeUiState.Error("Can't reach the backend — check your connection.")
            }
        }
    }
}
