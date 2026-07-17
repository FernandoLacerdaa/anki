package com.anki.wearos.presentation.content

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.wear.compose.foundation.lazy.ScalingLazyColumn
import androidx.wear.compose.foundation.lazy.items
import androidx.wear.compose.foundation.lazy.rememberScalingLazyListState
import androidx.wear.compose.material.Chip
import androidx.wear.compose.material.ChipDefaults
import androidx.wear.compose.material.CircularProgressIndicator
import androidx.wear.compose.material.MaterialTheme
import androidx.wear.compose.material.Text
import com.anki.wearos.data.api.dto.TeachingBlockDto

/** Renders whatever the backend chose to teach — no per-content_type branching. The teaching
 * content is the hero of this screen; the chrome (strategy label, action chips) is deliberately
 * quiet so it never competes with what's being learned (WATCH_DESING.md). One purple accent, on
 * the single primary action (Skip); everything else is monochrome. */
@Composable
fun ContentCardScreen(
    onDone: (followUpNotificationId: String?) -> Unit,
    viewModel: ContentCardViewModel = hiltViewModel(),
) {
    val state by viewModel.uiState.collectAsState()

    when (val current = state) {
        is ContentUiState.Loading -> Centered { CircularProgressIndicator(indicatorColor = MaterialTheme.colors.primary) }
        is ContentUiState.Error -> Centered { Quiet(current.message) }
        is ContentUiState.Responded -> onDone(current.followUpNotificationId)
        is ContentUiState.Exhausted -> Centered { Quiet("That's every angle I have on this.\nNothing new to add right now.") }
        is ContentUiState.Ready -> {
            val listState = rememberScalingLazyListState()
            ScalingLazyColumn(
                state = listState,
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(horizontal = 14.dp, vertical = 10.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                // How this is being taught — quiet metadata above the headline, so the student
                // can see the angle changed after a Skip without it shouting.
                current.notification.strategy?.let { strategy ->
                    item {
                        Text(
                            strategy.replace('_', ' ').uppercase(),
                            style = MaterialTheme.typography.caption3,
                            color = MaterialTheme.colors.onSurfaceVariant,
                            modifier = Modifier.padding(top = 4.dp),
                        )
                    }
                }
                item {
                    Text(
                        current.notification.headline,
                        style = MaterialTheme.typography.title3,
                        color = MaterialTheme.colors.onSurface,
                    )
                }
                items(current.notification.blocks) { block -> TeachingBlock(block) }

                item { Spacer(Modifier.height(2.dp)) }
                // Three actions, all asking to be taught differently — so they carry equal weight
                // and share the purple accent. (With only three, purple no longer competes with
                // the content the way seven chips would have.) Leaving is the native swipe-back
                // gesture, not a button.
                item {
                    Chip(
                        label = { Text("Another way") },
                        onClick = { viewModel.skip() },
                        colors = ChipDefaults.primaryChipColors(),
                        enabled = !current.submitting,
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
                items(InteractionType.entries, key = { it.name }) { interaction ->
                    Chip(
                        label = { Text(interaction.label) },
                        onClick = { viewModel.respond(interaction) },
                        colors = ChipDefaults.primaryChipColors(),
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
 * `latex` arrives already rendered to Unicode by the backend (`θ̂ = (XᵀX)⁻¹Xᵀy`), so it's shown in
 * the normal proportional face — a monospace face would break the combining accents and read like
 * code. A display equation sits in a quiet inset (surface colour, rounded, no shadow): the visual
 * separation is what lets the eye find the formula among prose on a small round screen, and a flat
 * background rectangle costs nothing to render. */
@Composable
private fun TeachingBlock(block: TeachingBlockDto) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(
            block.content,
            style = MaterialTheme.typography.body2,
            color = MaterialTheme.colors.onSurface,
        )
        block.latex?.takeIf { it.isNotBlank() }?.let { latex ->
            Text(
                latex,
                style = MaterialTheme.typography.body1,
                color = MaterialTheme.colors.onSurface,
                textAlign = TextAlign.Center,
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(top = 6.dp, bottom = 2.dp)
                    .clip(RoundedCornerShape(12.dp))
                    .background(MaterialTheme.colors.surface)
                    .padding(horizontal = 10.dp, vertical = 8.dp),
            )
        }
    }
}

@Composable
private fun Quiet(text: String) = Text(
    text,
    style = MaterialTheme.typography.body2,
    color = MaterialTheme.colors.onSurfaceVariant,
    textAlign = TextAlign.Center,
)

@Composable
private fun Centered(content: @Composable () -> Unit) {
    Column(
        modifier = Modifier.fillMaxSize().padding(20.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) { content() }
}
