package com.anki.companion

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import com.anki.companion.presentation.navigation.AnkiNavHost
import com.anki.companion.presentation.theme.AnkiCompanionTheme
import dagger.hilt.android.AndroidEntryPoint

@AndroidEntryPoint
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            AnkiCompanionTheme {
                AnkiNavHost()
            }
        }
    }
}
