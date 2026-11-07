package com.anki.wearos.presentation.pairing

import android.app.Application
import androidx.activity.ComponentActivity
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.ui.Modifier
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.wear.compose.material.MaterialTheme
import com.anki.wearos.presentation.RoundWatch
import com.anki.wearos.presentation.ScreenRenderer
import com.anki.wearos.presentation.components.AnkiScaffold
import com.anki.wearos.presentation.theme.AnkiWearTheme
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

/** The signed-out watch: a code to type into the phone. Written to `build/screenshots/pairing.png`. */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [34], qualifiers = RoundWatch.QUALIFIERS, application = Application::class)
class PairingRenderTest {

    @get:Rule
    val compose = createAndroidComposeRule<ComponentActivity>()

    @Test
    fun rendersThePairingCode() {
        compose.setContent {
            AnkiWearTheme {
                Box(Modifier.fillMaxSize().background(MaterialTheme.colors.background)) {
                    AnkiScaffold(listState = null) { PairingCode("K7Q2PM") }
                }
            }
        }
        val screen = ScreenRenderer(compose)
        screen.pauseClock()
        screen.settle()
        screen.snapshot()
        screen.save("pairing", listOf(screen.snapshot()))
    }
}
