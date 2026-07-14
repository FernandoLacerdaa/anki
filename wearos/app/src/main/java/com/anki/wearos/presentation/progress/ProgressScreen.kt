package com.anki.wearos.presentation.progress

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.wear.compose.foundation.lazy.ScalingLazyColumn
import androidx.wear.compose.material.Text

@Composable
fun ProgressScreen(viewModel: ProgressViewModel = hiltViewModel()) {
    val state by viewModel.uiState.collectAsState()

    when (val current = state) {
        is ProgressUiState.Loading -> Text("Loading…")
        is ProgressUiState.Error -> Text(current.message)
        is ProgressUiState.Ready -> {
            val summary = current.summary
            ScalingLazyColumn(modifier = Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                item { Text("${summary.conceptsTotal} concepts tracked") }
                item { Text("Mastery avg: %.2f".format(summary.masteryAvg)) }
                item { Text("Transfer avg: %.2f".format(summary.transferAbilityAvg)) }
                item { Text("Curiosity avg: %.2f".format(summary.curiosityAvg)) }
                item { Text("${summary.connectionsDiscoveredTotal} connections discovered") }
                item { Text("${summary.misconceptionsOpen} misconceptions open") }
            }
        }
    }
}
