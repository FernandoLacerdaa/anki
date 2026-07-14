package com.anki.wearos

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import com.anki.wearos.presentation.navigation.AnkiNavHost
import com.anki.wearos.presentation.theme.AnkiWearTheme
import dagger.hilt.android.AndroidEntryPoint

@AndroidEntryPoint
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            AnkiWearTheme {
                AnkiNavHost()
            }
        }
    }
}
