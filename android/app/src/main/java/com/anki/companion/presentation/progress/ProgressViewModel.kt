package com.anki.companion.presentation.progress

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.anki.companion.data.api.dto.AchievementDto
import com.anki.companion.data.api.dto.AchievementsDto
import com.anki.companion.data.api.dto.StreakDto
import com.anki.companion.data.api.dto.StudySpaceCardDto
import com.anki.companion.data.api.dto.StudySpaceProgressDto
import com.anki.companion.data.repository.DocumentRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import javax.inject.Inject

sealed interface ProgressUiState {
    data object Loading : ProgressUiState
    /** Every subject, most-progressed first. Reuses the library's card data — progress and concept
     * count are already on it, so the overview costs no extra request. */
    data class Overview(
        val subjects: List<StudySpaceCardDto>,
        /** Null when the streak couldn't be loaded. It's secondary: a failure there must not blank
         * the subjects, which are the reason the screen exists. */
        val streak: StreakDto?,
        /** Null on failure, for the same reason as the streak. */
        val achievements: AchievementsDto?,
    ) : ProgressUiState
    data class Subject(val progress: StudySpaceProgressDto) : ProgressUiState
    data class Error(val message: String) : ProgressUiState
}

/**
 * Progress, at two levels: every subject at a glance, or one subject in detail.
 *
 * Deliberately no graph. The previous dashboard drew every concept across every subject as a
 * force-directed network — 326 nodes for this library — and a graph past a dozen nodes cannot be
 * read on a phone. What the student actually wants to know is how far along each subject is, what
 * comes next, and what they are forgetting; that is three numbers and three short lists.
 */
@HiltViewModel
class ProgressViewModel @Inject constructor(
    private val repository: DocumentRepository,
    savedStateHandle: SavedStateHandle,
) : ViewModel() {

    /** null = the overview of all subjects. */
    private val studySpaceId: String? = savedStateHandle.get<String>("studySpaceId")?.takeIf { it.isNotBlank() }

    private val _uiState = MutableStateFlow<ProgressUiState>(ProgressUiState.Loading)
    val uiState: StateFlow<ProgressUiState> = _uiState.asStateFlow()

    /** Achievements earned but not yet celebrated, shown one at a time; the head is on screen. */
    private val _celebrating = MutableStateFlow<List<AchievementDto>>(emptyList())
    val celebrating: StateFlow<List<AchievementDto>> = _celebrating.asStateFlow()

    init {
        refresh()
    }

    /** Changing the goal reloads quietly — the card updates in place rather than flashing a skeleton. */
    fun setDailyGoal(goal: Int) {
        viewModelScope.launch {
            runCatching { repository.setDailyGoal(goal) }
            refresh(quiet = true)
        }
    }

    /** Marked seen only after the LAST one is dismissed: leaving mid-way means seeing the rest
     * again next time, not missing them. */
    fun dismissCelebration() {
        val rest = _celebrating.value.drop(1)
        _celebrating.value = rest
        if (rest.isEmpty()) {
            viewModelScope.launch { runCatching { repository.markAchievementsSeen() } }
        }
    }

    fun refresh(quiet: Boolean = false) {
        if (!quiet) _uiState.value = ProgressUiState.Loading
        viewModelScope.launch {
            _uiState.value = try {
                if (studySpaceId == null) {
                    coroutineScope {
                        // Fetched together, not one after the other — two round trips in series
                        // would make the tab feel slow for no reason.
                        val streak = async { runCatching { repository.getStreak() }.getOrNull() }
                        val achievements = async { runCatching { repository.getAchievements() }.getOrNull() }
                        // Only subjects that have something to learn: a space with no concepts (an
                        // upload whose processing failed) has no progress to show.
                        val subjects = repository.listStudySpaces()
                            .filter { it.conceptCount > 0 }
                            .sortedByDescending { it.progress }
                        val earned = achievements.await()
                        // Only queue when nothing is on screen: a quiet reload mid-celebration
                        // must not restart the sequence.
                        if (_celebrating.value.isEmpty()) {
                            _celebrating.value = earned?.achievements.orEmpty().filter { it.new }
                        }
                        ProgressUiState.Overview(subjects, streak.await(), earned)
                    }
                } else {
                    ProgressUiState.Subject(repository.getProgress(studySpaceId))
                }
            } catch (e: Exception) {
                ProgressUiState.Error(
                    when (e) {
                        is java.net.UnknownHostException, is java.net.ConnectException, is java.net.SocketTimeoutException ->
                            "Check that the backend is running and you're on the same Wi-Fi."
                        else -> "Something went wrong loading your progress."
                    },
                )
            }
        }
    }
}
