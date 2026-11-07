package com.anki.wearos.presentation.content

import android.app.Application
import androidx.activity.ComponentActivity
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.swipeDown
import androidx.compose.ui.test.swipeLeft
import androidx.compose.ui.test.swipeRight
import androidx.compose.ui.test.swipeUp
import com.anki.wearos.presentation.RoundWatch
import com.anki.wearos.presentation.theme.AnkiWearTheme
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

/** Swiping left on a lesson is Continue — the next card — and nothing else is. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34], qualifiers = RoundWatch.QUALIFIERS, application = Application::class)
class LessonSwipeTest {

    @get:Rule
    val compose = createAndroidComposeRule<ComponentActivity>()

    private var nexts = 0

    private fun lesson(canContinue: Boolean = true, submitting: Boolean = false) {
        compose.setContent {
            AnkiWearTheme {
                LessonContent(
                    notification = LessonRenderTest.SAMPLE,
                    submitting = submitting,
                    spaceTitle = "Data Structures",
                    canContinue = canContinue,
                    onSkip = {},
                    onContinue = { nexts++ },
                    onRespond = {},
                )
            }
        }
    }

    @Test
    fun `swiping left moves to the next card`() {
        lesson()
        compose.onRoot().performTouchInput { swipeLeft() }
        compose.waitForIdle()
        assertEquals(1, nexts)
    }

    @Test
    fun `swiping right is left to the watch's swipe-back`() {
        lesson()
        compose.onRoot().performTouchInput { swipeRight() }
        compose.waitForIdle()
        assertEquals(0, nexts)
    }

    @Test
    fun `scrolling the lesson never turns the card`() {
        lesson()
        compose.onRoot().performTouchInput { swipeUp() }
        compose.onRoot().performTouchInput { swipeDown() }
        compose.waitForIdle()
        assertEquals(0, nexts)
    }

    @Test
    fun `a short drag springs back instead of turning the card`() {
        lesson()
        compose.onRoot().performTouchInput {
            swipeLeft(startX = centerX, endX = centerX - 30f)
        }
        compose.waitForIdle()
        assertEquals(0, nexts)
    }

    @Test
    fun `no swipe while the next card is already loading`() {
        lesson(submitting = true)
        compose.onRoot().performTouchInput { swipeLeft() }
        compose.waitForIdle()
        assertEquals(0, nexts)
    }
}
