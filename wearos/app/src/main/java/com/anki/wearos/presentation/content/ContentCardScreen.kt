package com.anki.wearos.presentation.content

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.wear.compose.foundation.lazy.ScalingLazyColumn
import androidx.wear.compose.foundation.lazy.items
import androidx.wear.compose.material.Chip
import androidx.wear.compose.material.ChipDefaults
import androidx.wear.compose.material.Text

/** Renders whatever content_type/blocks the backend returns — no per-content_type branching
 * here. This one composable IS "Today's Insight" / "Quick Question" / "Connection of the Day" /
 * "Curiosity" from FINAL_STEP Part 2: those are labels for what the orchestrator chose, not
 * separate UI implementations. Readable in under 20 seconds by construction — the backend
 * already bounds block length (adaptive_teacher.py's system prompt), this screen just lays it
 * out for a watch-sized ScalingLazyColumn. */
@Composable
fun ContentCardScreen(
    onDone: (followUpNotificationId: String?) -> Unit,
    viewModel: ContentCardViewModel = hiltViewModel(),
) {
    val state by viewModel.uiState.collectAsState()

    when (val current = state) {
        is ContentUiState.Loading -> Text("Loading…", modifier = Modifier.padding(16.dp))
        is ContentUiState.Error -> Text(current.message, modifier = Modifier.padding(16.dp))
        is ContentUiState.Responded -> onDone(current.followUpNotificationId)
        is ContentUiState.Ready -> {
            ScalingLazyColumn(
                modifier = Modifier.fillMaxWidth(),
                verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                item {
                    Text(current.notification.headline, style = androidx.wear.compose.material.MaterialTheme.typography.title3)
                }
                items(current.notification.blocks) { block ->
                    Text(block.content, style = androidx.wear.compose.material.MaterialTheme.typography.body2)
                }
                items(InteractionType.entries) { interaction ->
                    Chip(
                        label = { Text(interaction.label) },
                        onClick = { viewModel.respond(interaction) },
                        colors = ChipDefaults.secondaryChipColors(),
                        enabled = !current.submitting,
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
            }
        }
    }
}
