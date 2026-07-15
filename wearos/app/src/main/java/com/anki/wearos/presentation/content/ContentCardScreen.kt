package com.anki.wearos.presentation.content

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.wear.compose.foundation.lazy.ScalingLazyColumn
import androidx.wear.compose.foundation.lazy.items
import androidx.wear.compose.material.Chip
import androidx.wear.compose.material.ChipDefaults
import androidx.wear.compose.material.MaterialTheme
import androidx.wear.compose.material.Text
import com.anki.wearos.data.api.dto.TeachingBlockDto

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
        is ContentUiState.Exhausted -> Text(
            "That's every angle I have on this one. Nothing new to add right now.",
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(16.dp),
        )
        is ContentUiState.Ready -> {
            ScalingLazyColumn(
                modifier = Modifier.fillMaxWidth(),
                verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                item {
                    Text(current.notification.headline, style = MaterialTheme.typography.title3)
                }
                // How this is being taught right now. Surfaced because Skip's promise is a
                // genuinely different way of thinking — the student should be able to see that
                // it changed, not just take our word for it.
                current.notification.strategy?.let { strategy ->
                    item {
                        Text(
                            strategy.replace('_', ' '),
                            style = MaterialTheme.typography.caption2,
                            color = MaterialTheme.colors.primaryVariant,
                        )
                    }
                }
                items(current.notification.blocks) { block -> TeachingBlock(block) }

                // Skip sits apart from the interaction chips on purpose: it is not a seventh way
                // of saying "done with this", it is "stay here, show me another perspective".
                item {
                    Chip(
                        label = { Text("Skip — another angle") },
                        onClick = { viewModel.skip() },
                        colors = ChipDefaults.primaryChipColors(),
                        enabled = !current.submitting,
                        modifier = Modifier.fillMaxWidth(),
                    )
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

/** A block's prose, plus its notation when it has any.
 *
 * There is no LaTeX typesetting engine on the watch, so the notation is shown verbatim in a
 * monospace face rather than rendered. That is a deliberate, stated limitation and still a large
 * improvement on the previous behaviour, where mathematics never left the backend at all: a
 * student can read `\hat\theta = (X^TX)^{-1}X^Ty` and know exactly which estimator is meant. */
@Composable
private fun TeachingBlock(block: TeachingBlockDto) {
    // A Column, not two loose Texts: a ScalingLazyColumn item is a single layout slot, so two
    // sibling emissions would be stacked without vertical arrangement rather than laid out.
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(block.content, style = MaterialTheme.typography.body2)
        block.latex?.takeIf { it.isNotBlank() }?.let { latex ->
            Text(
                latex,
                style = MaterialTheme.typography.body2.copy(fontFamily = FontFamily.Monospace),
                color = MaterialTheme.colors.secondary,
                modifier = Modifier.padding(vertical = 2.dp),
            )
        }
    }
}
