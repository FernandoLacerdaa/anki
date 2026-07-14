package com.anki.wearos.presentation.home

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.wear.compose.material.CircularProgressIndicator
import androidx.wear.compose.material.Text

/** Home: the watch's single entry point. No tab bar of "Insight / Question / Connection /
 * Curiosity" screens — the backend's orchestrator already picked which content_type is most
 * valuable right now (FINAL_STEP Part 2/3's screens are content_type-flavored *views* of this
 * one stream, rendered by ContentCardScreen based on whatever content_type comes back). */
@Composable
fun HomeScreen(
    onNotificationReady: (String) -> Unit,
    viewModel: HomeViewModel = hiltViewModel(),
) {
    val state by viewModel.uiState.collectAsState()

    LaunchedEffect(state) {
        if (state is HomeUiState.Ready) {
            onNotificationReady((state as HomeUiState.Ready).notificationId)
        }
    }

    Box(modifier = Modifier.fillMaxSize().padding(16.dp), contentAlignment = Alignment.Center) {
        when (val current = state) {
            is HomeUiState.Loading -> CircularProgressIndicator()
            is HomeUiState.Empty -> Text("Nothing new right now — check back later.", textAlign = androidx.compose.ui.text.style.TextAlign.Center)
            is HomeUiState.Error -> Text(current.message, textAlign = androidx.compose.ui.text.style.TextAlign.Center)
            is HomeUiState.Ready -> CircularProgressIndicator() // brief frame before navigation fires
        }
    }
}
