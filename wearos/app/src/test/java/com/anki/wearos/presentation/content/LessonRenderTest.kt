package com.anki.wearos.presentation.content

import android.app.Application
import android.graphics.Bitmap
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.test.hasScrollAction
import androidx.activity.ComponentActivity
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.performSemanticsAction
import androidx.wear.compose.material.MaterialTheme
import com.anki.wearos.data.api.dto.NotificationDto
import com.anki.wearos.data.api.dto.TeachingBlockDto
import com.anki.wearos.presentation.RoundWatch
import com.anki.wearos.presentation.ScreenRenderer
import com.anki.wearos.presentation.theme.AnkiWearTheme
import com.squareup.moshi.Moshi
import com.squareup.moshi.kotlin.reflect.KotlinJsonAdapterFactory
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.File

/**
 * Renders the lesson screen to PNG on a 216dp round screen — a 40mm Galaxy Watch.
 *
 * This app has no emulator image and the watch is rarely attached, so before this test nothing on
 * the watch had ever been seen by anyone but the student. Each lesson is drawn, scrolled a screen at
 * a time, masked to a circle and laid out left-to-right in `build/screenshots/<name>.png`.
 *
 * It asserts only that every lesson renders; whether it reads well is for a person to judge from
 * the images. Real lessons can be added without committing them:
 * `./gradlew :app:testDebugUnitTest --tests '*LessonRenderTest*' -PlessonFixtures=/dir/of/json`.
 */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = RoundWatch.QUALIFIERS, application = Application::class)
class LessonRenderTest {

    @get:Rule
    val compose = createAndroidComposeRule<ComponentActivity>()

    @Test
    fun rendersEveryLessonOnARoundScreen() {
        val lessons = listOf(Triple("sample", "Data Structures", SAMPLE)) + fixtures()
        var current by mutableStateOf(lessons.first())
        compose.setContent {
            AnkiWearTheme {
                // The screen's ground, exactly as MainActivity paints it.
                Box(Modifier.fillMaxSize().background(MaterialTheme.colors.background)) {
                    // Keyed so each lesson starts from the top with its own list state.
                    key(current.third.id) {
                        LessonContent(
                            notification = current.third,
                            submitting = false,
                            spaceTitle = current.second,
                            canContinue = true,
                            onSkip = {},
                            onContinue = {},
                            onRespond = {},
                        )
                    }
                }
            }
        }

        val screen = ScreenRenderer(compose)
        screen.pauseClock()
        for (lesson in lessons) {
            compose.runOnUiThread { current = lesson }
            screen.settle()
            // The first draw after swapping lessons lays the new list out but paints the old one;
            // draw once and discard it, then settle again.
            screen.snapshot()
            screen.settle()
            val frames = mutableListOf<Bitmap>()
            repeat(MAX_FRAMES) {
                val frame = screen.snapshot()
                if (frames.lastOrNull()?.sameAs(frame) == true) return@repeat // reached the end
                frames += frame
                compose.onNode(hasScrollAction()).performSemanticsAction(SemanticsActions.ScrollBy) {
                    it(0f, frame.height * SCROLL_FRACTION)
                }
                screen.settle()
            }
            assertTrue("${lesson.first} rendered nothing", frames.isNotEmpty())
            screen.save(lesson.first, frames)
        }
    }

    private fun fixtures(): List<Triple<String, String, NotificationDto>> {
        val dir = System.getProperty("lessonFixtures").orEmpty().takeIf { it.isNotBlank() } ?: return emptyList()
        val adapter = Moshi.Builder().add(KotlinJsonAdapterFactory()).build().adapter(NotificationDto::class.java)
        return File(dir).listFiles { f -> f.extension == "json" }.orEmpty().sortedBy { it.name }.map {
            Triple(it.nameWithoutExtension, "Maximum Likelihood Estimation in Linear Models", adapter.fromJson(it.readText())!!)
        }
    }

    internal companion object {
        private const val MAX_FRAMES = 12
        private const val SCROLL_FRACTION = 0.6f

        /** Shaped like a real lesson — five blocks of 100–250 characters, an equation, a question —
         * but invented, so no student's material is committed. */
        val SAMPLE = NotificationDto(
            id = "sample",
            status = "queued",
            conceptId = "c1",
            contentType = "explanation",
            headline = "Why a hash map finds anything in constant time",
            blocks = listOf(
                TeachingBlockDto(
                    "intuition",
                    "A hash map turns a key into an address. Instead of searching shelf by shelf, it computes exactly " +
                        "which shelf the item must be on and walks straight there. The work does not grow with the size of the library.",
                ),
                TeachingBlockDto(
                    "analogy",
                    "Think of a coat check. You hand over your coat and get ticket 42. Later you don't search the rack; " +
                        "the attendant goes directly to hook 42.",
                ),
                TeachingBlockDto(
                    "formula",
                    "The address is the hash of the key, folded into the table's size.",
                    latex = "index = h(key) mod m",
                ),
                TeachingBlockDto(
                    "hidden_assumptions",
                    "This only holds if the hash spreads keys evenly. If many keys land on the same index, that bucket " +
                        "becomes a list to search, and lookups slow to O(n) in the worst case.",
                ),
                TeachingBlockDto("reflection", "What would happen to lookups if every key hashed to the same index?"),
                TeachingBlockDto("next_concept", "Next: how resizing keeps buckets short as the map grows."),
            ),
            grounding = "",
            strategy = "intuition_first",
            reason = emptyMap(),
            createdAt = "2026-10-07T00:00:00Z",
        )
    }
}
