package com.anki.wearos

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.ui.Modifier
import androidx.wear.compose.material.MaterialTheme
import com.anki.wearos.presentation.navigation.AnkiNavHost
import com.anki.wearos.presentation.theme.AnkiWearTheme
import dagger.hilt.android.AndroidEntryPoint

@AndroidEntryPoint
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            AnkiWearTheme {
                // A single flat background fill so the palette's near-black reaches the round
                // edges — one colour, no gradient or vignette (WATCH_DESING.md: no visual effects).
                Box(modifier = Modifier.fillMaxSize().background(MaterialTheme.colors.background)) {
                    AnkiNavHost()
                }
            }
        }
    }
}
