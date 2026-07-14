package com.anki.wearos.presentation.progress

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.anki.wearos.data.api.dto.DashboardSummaryDto
import com.anki.wearos.data.repository.LearningRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import javax.inject.Inject

sealed interface ProgressUiState {
    data object Loading : ProgressUiState
    data class Ready(val summary: DashboardSummaryDto) : ProgressUiState
    data class Error(val message: String) : ProgressUiState
}

/** Deliberately NOT streaks/points (FINAL_STEP Part 6) — same summary the phone/web dashboard
 * shows, abbreviated for a watch-sized screen. The full graph exploration stays on the bigger
 * screen (Part 6's own scope); the watch shows the numbers only. */
@HiltViewModel
class ProgressViewModel @Inject constructor(
    private val repository: LearningRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow<ProgressUiState>(ProgressUiState.Loading)
    val uiState: StateFlow<ProgressUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            try {
                _uiState.value = ProgressUiState.Ready(repository.getDashboardSummary())
            } catch (e: Exception) {
                _uiState.value = ProgressUiState.Error("Couldn't load progress — ${e.message}")
            }
        }
    }
}
