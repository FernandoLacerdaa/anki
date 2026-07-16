package com.anki.wearos.presentation.progress

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.wear.compose.foundation.lazy.ScalingLazyColumn
import androidx.wear.compose.foundation.lazy.rememberScalingLazyListState
import androidx.wear.compose.material.CircularProgressIndicator
import androidx.wear.compose.material.MaterialTheme
import androidx.wear.compose.material.Text

/** A quiet progress readout. Each stat is a strong value over a muted label, so the numbers read
 * at a glance and the labels recede — hierarchy through typography, not decoration (WATCH_DESING.md).
 * No charts or gauges: those would be visual complexity a watch glance can't use. */
@Composable
fun ProgressScreen(viewModel: ProgressViewModel = hiltViewModel()) {
    val state by viewModel.uiState.collectAsState()

    when (val current = state) {
        is ProgressUiState.Loading -> Centered { CircularProgressIndicator(indicatorColor = MaterialTheme.colors.primary) }
        is ProgressUiState.Error -> Centered {
            Text(
                current.message,
                style = MaterialTheme.typography.body2,
                color = MaterialTheme.colors.onSurfaceVariant,
                textAlign = TextAlign.Center,
            )
        }
        is ProgressUiState.Ready -> {
            val summary = current.summary
            val listState = rememberScalingLazyListState()
            ScalingLazyColumn(
                state = listState,
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(horizontal = 16.dp, vertical = 8.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                item {
                    Text(
                        "Progress",
                        style = MaterialTheme.typography.caption2,
                        color = MaterialTheme.colors.onSurfaceVariant,
                        modifier = Modifier.padding(top = 6.dp),
                    )
                }
                item { Stat("${summary.conceptsTotal}", "concepts tracked") }
                item { Stat("%.0f%%".format(summary.masteryAvg * 100), "average mastery") }
                item { Stat("%.0f%%".format(summary.transferAbilityAvg * 100), "transfer ability") }
                item { Stat("%.0f%%".format(summary.curiosityAvg * 100), "curiosity") }
                item { Stat("${summary.misconceptionsOpen}", "open misconceptions") }
            }
        }
    }
}

@Composable
private fun Stat(value: String, label: String) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(value, style = MaterialTheme.typography.title3, color = MaterialTheme.colors.onSurface)
        Text(label, style = MaterialTheme.typography.caption3, color = MaterialTheme.colors.onSurfaceVariant)
    }
}

@Composable
private fun Centered(content: @Composable () -> Unit) {
    Column(
        modifier = Modifier.fillMaxSize().padding(20.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) { content() }
}
