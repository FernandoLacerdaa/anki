package com.anki.wearos.presentation.streak

import android.app.Application
import android.graphics.Bitmap
import androidx.activity.ComponentActivity
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.test.hasScrollAction
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.performSemanticsAction
import androidx.compose.ui.unit.dp
import androidx.wear.compose.material.HorizontalPageIndicator
import androidx.wear.compose.material.MaterialTheme
import androidx.wear.compose.material.PageIndicatorState
import com.anki.wearos.data.api.dto.AchievementDto
import com.anki.wearos.data.api.dto.LevelDto
import com.anki.wearos.data.api.dto.RepairOfferDto
import com.anki.wearos.data.api.dto.StreakDayDto
import com.anki.wearos.data.api.dto.StreakDto
import com.anki.wearos.presentation.RoundWatch
import com.anki.wearos.presentation.ScreenRenderer
import com.anki.wearos.presentation.theme.AnkiWearTheme
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.ParameterizedRobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.time.LocalDate

/**
 * Renders the streak page in the states a student actually meets — no streak yet, a young streak,
 * a long one with the goal met and a badge just earned, a broken streak being repaired, and a
 * three-digit legend — on a 40mm round screen, with the home pager's page dots drawn where the pager
 * draws them. Frames go to `build/screenshots/streak_<state>.png`.
 *
 * One state per run, each on a fresh screen: swapping states inside one composition left each new
 * list pre-scrolled, which the real pager never does.
 */
@RunWith(ParameterizedRobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = RoundWatch.QUALIFIERS, application = Application::class)
class StreakRenderTest(private val state: State) {

    @get:Rule
    val compose = createAndroidComposeRule<ComponentActivity>()

    data class State(val name: String, val streak: StreakDto, val unlocked: AchievementDto? = null, val unlockedCount: Int = 0) {
        override fun toString() = name
    }

    @Test
    fun rendersTheStreakPage() {
        compose.setContent {
            AnkiWearTheme {
                Box(Modifier.fillMaxSize().background(MaterialTheme.colors.background)) {
                    StreakContent(state.streak, state.unlocked, state.unlockedCount, active = true)
                    // Exactly as HomePager draws it: the streak is page 2 of 2.
                    HorizontalPageIndicator(
                        pageIndicatorState = object : PageIndicatorState {
                            override val pageOffset = 0f
                            override val selectedPage = 1
                            override val pageCount = 2
                        },
                        modifier = Modifier.align(Alignment.BottomCenter).padding(bottom = 6.dp),
                    )
                }
            }
        }

        val screen = ScreenRenderer(compose)
        screen.pauseClock()
        screen.settle()
        val frames = mutableListOf<Bitmap>()
        repeat(4) {
            val frame = screen.snapshot()
            if (frames.lastOrNull()?.sameAs(frame) == true) return@repeat
            frames += frame
            compose.onNode(hasScrollAction()).performSemanticsAction(SemanticsActions.ScrollBy) { it(0f, frame.height * 0.5f) }
            screen.settle()
        }
        assertTrue("${state.name} rendered nothing", frames.isNotEmpty())
        screen.save(state.name, frames)
    }

    companion object {
        @JvmStatic
        @ParameterizedRobolectricTestRunner.Parameters(name = "{0}")
        fun states(): List<Array<Any>> = listOf(
            State("streak_none", streak(current = 0, longest = 4, flame = "out", goal = 5, today = 0, days = "........s...t", level = LevelDto(2, "Curious", 140, 0.9f, 10))),
            State("streak_ember", streak(current = 4, longest = 4, flame = "ember", goal = 3, today = 1, days = "...ssss", nextMilestone = 7, lastMilestone = 3)),
            State(
                "streak_blaze_goal_met",
                streak(current = 12, longest = 12, flame = "blaze", goal = 3, today = 4, days = "ssssrssssssss", rest = 1, nextMilestone = 14, lastMilestone = 7, level = LevelDto(6, "Student", 820, 0.4f, 230)),
                unlocked = AchievementDto("streak_7", "One week strong", "silver", true),
                unlockedCount = 1,
            ),
            State(
                "streak_repair",
                streak(current = 1, longest = 12, flame = "ember", goal = 3, today = 1, days = "sssssssmt", repair = RepairOfferDto(atStake = 12, needed = 3, done = 1)),
            ),
            State("streak_legend", streak(current = 124, longest = 124, flame = "legend", goal = 10, today = 7, days = "sssssss", rest = 2, nextMilestone = 180, lastMilestone = 100, level = LevelDto(19, "Master", 9_400, 0.7f, 260))),
        ).map { arrayOf<Any>(it) }

        /** `days` reads oldest to newest, one char per day ending today: s studied, r rested, m missed,
         * t today (not yet studied), . before the first study day. Padded to the 35-day strip. */
        private fun streak(
            current: Int,
            longest: Int,
            flame: String,
            goal: Int,
            today: Int,
            days: String,
            rest: Int = 0,
            nextMilestone: Int? = 3,
            lastMilestone: Int? = null,
            repair: RepairOfferDto? = null,
            level: LevelDto = LevelDto(3, "Apprentice", 260, 0.3f, 240),
        ): StreakDto {
            val codes = days.padStart(35, '.')
            val start = LocalDate.of(2026, 10, 7).minusDays(34)
            val cells = codes.mapIndexed { i, c ->
                val state = when (c) {
                    's' -> "studied"; 'r' -> "rested"; 'm' -> "missed"; 't' -> "today"; else -> "before"
                }
                StreakDayDto(start.plusDays(i.toLong()).toString(), state, if (c == 's') 1 + (i * 5) % 7 else 0)
            }.toMutableList()
            if (today > 0) cells[cells.lastIndex] = cells.last().copy(state = "studied", count = today)
            return StreakDto(
                current = current,
                longest = longest,
                studiedToday = today > 0,
                flame = flame,
                restDays = rest,
                maxRestDays = 2,
                nextRestDayIn = if (rest >= 2) 0 else 4,
                nextMilestone = nextMilestone,
                lastMilestone = lastMilestone,
                dailyGoal = goal,
                todayLessons = today,
                goalMetToday = today >= goal,
                repair = repair,
                level = level,
                days = cells,
            )
        }
    }
}
