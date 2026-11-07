package com.anki.wearos

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.animation.Crossfade
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.wear.compose.material.MaterialTheme
import com.anki.wearos.data.auth.WatchSession
import com.anki.wearos.presentation.navigation.AnkiNavHost
import com.anki.wearos.presentation.pairing.PairingScreen
import com.anki.wearos.presentation.theme.AnkiWearTheme
import dagger.hilt.android.AndroidEntryPoint
import javax.inject.Inject

@AndroidEntryPoint
class MainActivity : ComponentActivity() {

    @Inject lateinit var session: WatchSession

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            AnkiWearTheme {
                // A single flat background fill so the palette's near-black reaches the round
                // edges — one colour, no gradient or vignette (WATCH_DESING.md: no visual effects).
                Box(modifier = Modifier.fillMaxSize().background(MaterialTheme.colors.background)) {
                    // Signed out, the watch shows a code to type into the phone; nothing else
                    // exists until it is paired. A 401 later (signed out from the phone) clears the
                    // session and brings the code back by itself.
                    val signedIn by session.signedIn.collectAsState()
                    Crossfade(targetState = signedIn, label = "session") { paired ->
                        if (paired) AnkiNavHost() else PairingScreen()
                    }
                }
            }
        }
    }
}
