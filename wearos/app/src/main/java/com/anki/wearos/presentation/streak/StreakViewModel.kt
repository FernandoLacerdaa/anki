package com.anki.wearos.presentation.streak

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.anki.wearos.data.api.dto.AchievementDto
import com.anki.wearos.data.api.dto.StreakDto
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

sealed interface StreakUiState {
    data object Loading : StreakUiState
    data class Ready(
        val streak: StreakDto,
        /** The most recently earned, not-yet-celebrated achievement, if any. Shown as a nudge; the
         * phone plays the celebration and marks it seen, so the watch never consumes it. */
        val unlocked: AchievementDto? = null,
        val unlockedCount: Int = 0,
    ) : StreakUiState
    data class Error(val error: UserFacingError) : StreakUiState
}

/** The streak page beside the library. Read-only: the streak is computed server-side from real
 * learning, so the watch only ever displays it. */
@HiltViewModel
class StreakViewModel @Inject constructor(
    private val repository: LearningRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow<StreakUiState>(StreakUiState.Loading)
    val uiState: StateFlow<StreakUiState> = _uiState.asStateFlow()

    /**
     * Called each time the page comes into view, not just once. The common path is: study a lesson,
     * come back to the library, swipe over to see the streak — and the student should see today
     * turn to "done" right then, not after restarting the app. Keeps the last good value on screen
     * while refreshing, so the swipe never lands on a skeleton.
     */
    fun refresh() {
        viewModelScope.launch {
            try {
                _uiState.value = coroutineScope {
                    // Achievements are a bonus line: a failure there must not cost the streak.
                    val achievements = async { runCatching { repository.getAchievements() }.getOrNull() }
                    val streak = repository.getStreak()
                    val fresh = achievements.await()?.achievements.orEmpty().filter { it.new }
                    StreakUiState.Ready(streak, fresh.lastOrNull(), fresh.size)
                }
            } catch (e: Exception) {
                if (_uiState.value !is StreakUiState.Ready) {
                    _uiState.value = StreakUiState.Error(e.toUserFacing())
                }
                // A failed background refresh keeps the streak that was already showing.
            }
        }
    }
}
