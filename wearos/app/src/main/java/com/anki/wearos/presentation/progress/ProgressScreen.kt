package com.anki.wearos.presentation.progress

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.wear.compose.foundation.lazy.ScalingLazyColumn
import androidx.wear.compose.foundation.lazy.items
import androidx.wear.compose.foundation.lazy.rememberScalingLazyListState
import androidx.wear.compose.material.MaterialTheme
import androidx.wear.compose.material.Text
import com.anki.wearos.presentation.components.MessageState
import com.anki.wearos.presentation.components.ProgressTrack
import com.anki.wearos.presentation.components.SkeletonBlock
import com.anki.wearos.presentation.theme.AnkiSpacing

/** A quiet progress readout. Each stat is a strong value over a muted label — hierarchy through
 * typography, not decoration (DESIGN.md). The three that are proportions get a thin track, because
 * a bar is read at a glance where a number has to be interpreted. No charts or gauges: visual
 * complexity a wrist glance can't use. */
@Composable
fun ProgressScreen(viewModel: ProgressViewModel = hiltViewModel()) {
    val state by viewModel.uiState.collectAsState()

    when (val current = state) {
        is ProgressUiState.Loading -> ProgressSkeleton()
        is ProgressUiState.Error -> MessageState(
            title = "Couldn't load progress",
            detail = "Check the connection and try again.",
        )
        is ProgressUiState.Ready -> {
            val summary = current.summary
            val listState = rememberScalingLazyListState()
            ScalingLazyColumn(
                state = listState,
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(horizontal = 16.dp, vertical = AnkiSpacing.screenVertical),
                verticalArrangement = Arrangement.spacedBy(AnkiSpacing.between),
            ) {
                item { ScreenLabel("Progress") }
                item { Stat("${summary.conceptsTotal}", "concepts tracked") }
                item { Stat("${(summary.masteryAvg * 100).toInt()}%", "average mastery", summary.masteryAvg.toFloat()) }
                item {
                    Stat(
                        "${(summary.transferAbilityAvg * 100).toInt()}%",
                        "transfer ability",
                        summary.transferAbilityAvg.toFloat(),
                    )
                }
                item { Stat("${(summary.curiosityAvg * 100).toInt()}%", "curiosity", summary.curiosityAvg.toFloat()) }
                item { Stat("${summary.misconceptionsOpen}", "open misconceptions") }
                item { Spacer(Modifier.height(AnkiSpacing.between)) }
            }
        }
    }
}

@Composable
private fun ScreenLabel(text: String) {
    Text(
        text,
        style = MaterialTheme.typography.caption2,
        color = MaterialTheme.colors.onSurfaceVariant,
        modifier = Modifier.padding(top = AnkiSpacing.inner, bottom = AnkiSpacing.tight),
    )
}

@Composable
private fun Stat(value: String, label: String, progress: Float? = null) {
    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(AnkiSpacing.tight),
    ) {
        Text(value, style = MaterialTheme.typography.title3, color = MaterialTheme.colors.onSurface)
        Text(label, style = MaterialTheme.typography.caption3, color = MaterialTheme.colors.onSurfaceVariant)
        if (progress != null) {
            Spacer(Modifier.height(AnkiSpacing.tight))
            ProgressTrack(progress = progress, height = 3.dp)
        }
    }
}

@Composable
private fun ProgressSkeleton() {
    ScalingLazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(horizontal = 16.dp, vertical = AnkiSpacing.screenVertical),
        verticalArrangement = Arrangement.spacedBy(AnkiSpacing.between),
    ) {
        item { ScreenLabel("Progress") }
        items(4) {
            Column(verticalArrangement = Arrangement.spacedBy(AnkiSpacing.tight)) {
                SkeletonBlock(height = 16.dp, fraction = 0.35f)
                SkeletonBlock(height = 9.dp, fraction = 0.6f)
            }
        }
    }
}
