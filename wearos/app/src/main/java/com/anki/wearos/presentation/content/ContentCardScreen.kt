package com.anki.wearos.presentation.content

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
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
import androidx.wear.compose.material.MaterialTheme
import androidx.wear.compose.material.Text
import com.anki.wearos.data.api.dto.TeachingBlockDto
import com.anki.wearos.presentation.components.AccentDot
import com.anki.wearos.presentation.components.MessageState
import com.anki.wearos.presentation.components.SkeletonBlock
import com.anki.wearos.presentation.theme.AnkiPalette
import com.anki.wearos.presentation.theme.AnkiShapes
import com.anki.wearos.presentation.theme.AnkiSpacing

/** The study screen — the most important surface in the app (DESIGN.md).
 *
 * It renders whatever the backend chose to teach, with no per-content_type branching, and builds a
 * deliberate four-step hierarchy so the student always knows where they are and what they can do:
 *
 *   Study Space  (quiet, with an accent dot — context)
 *        ↓
 *   Teaching type (quieter still — how this is being taught)
 *        ↓
 *   Content       (the loudest thing on screen — headline, prose, equations)
 *        ↓
 *   Actions       (purple chips at the end — what's next)
 *
 * Everything that isn't the content is pitched down so it never competes with it. */
@Composable
fun ContentCardScreen(
    onDone: (followUpNotificationId: String?) -> Unit,
    viewModel: ContentCardViewModel = hiltViewModel(),
) {
    val state by viewModel.uiState.collectAsState()

    when (val current = state) {
        is ContentUiState.Loading -> LessonSkeleton(viewModel.spaceTitle)
        is ContentUiState.Error -> MessageState(
            title = "Couldn't load this",
            detail = current.message,
        )
        is ContentUiState.Responded -> onDone(current.followUpNotificationId)
        is ContentUiState.Exhausted -> MessageState(
            title = "That's every angle",
            detail = "Nothing new to add on this one right now.",
        )
        is ContentUiState.Ready -> {
            val listState = rememberScalingLazyListState()
            ScalingLazyColumn(
                state = listState,
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(horizontal = 14.dp, vertical = 10.dp),
                verticalArrangement = Arrangement.spacedBy(AnkiSpacing.between),
            ) {
                item { LessonHeader(spaceTitle = viewModel.spaceTitle, strategy = current.notification.strategy) }
                item {
                    Text(
                        current.notification.headline,
                        style = MaterialTheme.typography.title3,
                        color = MaterialTheme.colors.onSurface,
                    )
                }
                items(current.notification.blocks) { block -> TeachingBlock(block) }

                item { Spacer(Modifier.height(AnkiSpacing.tight)) }
                // Three actions, all asking to be taught differently — equal weight, so they share
                // the purple accent. Leaving is the native swipe-back gesture, not a button.
                item {
                    ActionChip(
                        label = "Another way",
                        onClick = { viewModel.skip() },
                        enabled = !current.submitting,
                    )
                }
                items(InteractionType.entries, key = { it.name }) { interaction ->
                    ActionChip(
                        label = interaction.label,
                        onClick = { viewModel.respond(interaction) },
                        enabled = !current.submitting,
                    )
                }
                item { Spacer(Modifier.height(AnkiSpacing.inner)) }
            }
        }
    }
}

/** Context, in two quiet lines: which space, and how it's being taught. The accent dot is the only
 * colour — it anchors the eye at the top without a decorative icon. */
@Composable
private fun LessonHeader(spaceTitle: String, strategy: String?) {
    Column(modifier = Modifier.fillMaxWidth().padding(top = AnkiSpacing.tight)) {
        if (spaceTitle.isNotBlank()) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                AccentDot()
                Spacer(Modifier.width(AnkiSpacing.inner))
                Text(
                    spaceTitle,
                    style = MaterialTheme.typography.caption2,
                    color = MaterialTheme.colors.onSurfaceVariant,
                    maxLines = 1,
                )
            }
        }
        strategy?.let {
            Text(
                it.replace('_', ' ').uppercase(),
                style = MaterialTheme.typography.caption3,
                color = AnkiPalette.violetSoft,
                modifier = Modifier.padding(top = AnkiSpacing.tight),
            )
        }
    }
}

/** A block's prose, plus its notation when it has any.
 *
 * `latex` arrives already rendered to Unicode by the backend (`θ̂ = (XᵀX)⁻¹Xᵀy`), so it's shown in
 * the normal proportional face — monospace would break the combining accents and read like code.
 * A display equation gets its own raised inset: centred, high contrast, with real breathing room,
 * so the eye finds the mathematics instantly among prose (DESIGN.md: formulas deserve special
 * treatment). A flat rounded rectangle costs nothing to render. */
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
                    .padding(top = AnkiSpacing.inner, bottom = AnkiSpacing.tight)
                    .clip(AnkiShapes.inset)
                    .background(AnkiPalette.surfaceRaised)
                    .padding(horizontal = 10.dp, vertical = 10.dp),
            )
        }
    }
}

/** One action chip. Single definition so every action on the screen is identically sized, shaped
 * and coloured — the consistency DESIGN.md asks for, enforced by construction rather than by
 * remembering to pass the same arguments three times. */
@Composable
private fun ActionChip(label: String, onClick: () -> Unit, enabled: Boolean) {
    Chip(
        label = { Text(label) },
        onClick = onClick,
        colors = ChipDefaults.primaryChipColors(),
        shape = AnkiShapes.card,
        enabled = enabled,
        modifier = Modifier.fillMaxWidth(),
    )
}

/** The lesson's silhouette while it loads — headline, a few prose lines, an equation inset. The
 * space title is already known from navigation, so the header is real, not a placeholder: the
 * screen never looks empty or broken (DESIGN.md). */
@Composable
private fun LessonSkeleton(spaceTitle: String) {
    ScalingLazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(horizontal = 14.dp, vertical = 10.dp),
        verticalArrangement = Arrangement.spacedBy(AnkiSpacing.between),
    ) {
        item { LessonHeader(spaceTitle = spaceTitle, strategy = null) }
        item { SkeletonBlock(height = 16.dp, fraction = 0.9f) }
        item { SkeletonBlock(height = 12.dp, fraction = 1f) }
        item { SkeletonBlock(height = 12.dp, fraction = 0.75f) }
        item { SkeletonBlock(height = 34.dp, fraction = 1f) }
    }
}
