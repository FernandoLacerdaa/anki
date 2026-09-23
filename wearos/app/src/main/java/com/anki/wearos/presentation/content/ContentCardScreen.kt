package com.anki.wearos.presentation.content

import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.togetherWith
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
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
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
import com.anki.wearos.data.api.dto.NotificationDto
import com.anki.wearos.data.api.dto.TeachingBlockDto
import com.anki.wearos.presentation.components.AccentDot
import com.anki.wearos.presentation.components.ErrorState
import com.anki.wearos.presentation.components.MessageState
import com.anki.wearos.presentation.components.SkeletonBlock
import com.anki.wearos.presentation.components.humanizeStrategy
import com.anki.wearos.presentation.theme.AnkiPalette
import com.anki.wearos.presentation.theme.AnkiShapes
import com.anki.wearos.presentation.theme.AnkiSpacing

/** Transition timings. Short enough that the student never waits on the animation — the incoming
 * lesson fades in slightly slower than the outgoing one leaves, so there is never a blank frame
 * between them. NEW_DESIGN.MD: motion communicates continuity, never decoration. */
private const val FADE_IN_MILLIS = 160
private const val FADE_OUT_MILLIS = 110

/** The study screen — the most important surface in the app.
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
 *   Actions       (one accented action, the rest secondary — what's next)
 *
 * Everything that isn't the content is pitched down so it never competes with it. */
@Composable
fun ContentCardScreen(
    onDone: (followUpNotificationId: String?) -> Unit,
    viewModel: ContentCardViewModel = hiltViewModel(),
) {
    val state by viewModel.uiState.collectAsState()

    // Navigation is a side effect, so it belongs in an effect rather than in the composition.
    // Calling onDone() directly from the `when` ran it *during* composition, and re-ran it on
    // every recomposition until the destination actually changed — which is precisely the
    // repeated Library -> Space -> Library -> Space path NEW_DESIGN.MD requires to be reliable.
    val responded = state as? ContentUiState.Responded
    LaunchedEffect(responded) {
        if (responded != null) onDone(responded.followUpNotificationId)
    }

    when (val current = state) {
        is ContentUiState.Loading -> LessonSkeleton(viewModel.spaceTitle)

        is ContentUiState.Error -> ErrorState(
            error = current.error,
            onRetry = { viewModel.retry() },
        )

        is ContentUiState.Exhausted -> MessageState(
            title = "That's every angle",
            detail = "Nothing new to add on this one right now.",
        )

        // Already navigating away; keep the frame occupied so nothing flashes empty on the way out.
        is ContentUiState.Responded -> LessonSkeleton(viewModel.spaceTitle)

        is ContentUiState.Ready -> {
            // Crossfade between lessons rather than cutting. Skip and Continue replace the content
            // under a stable frame, so the change reads as "the professor explaining it another
            // way" instead of a screen reload.
            //
            // `targetState` is the notification, NOT the whole ui state: the state also carries
            // `submitting`, which flips on every tap, and keying on it would re-run the fade each
            // time the student pressed a chip. Reading `submitting` from the enclosing scope keeps
            // the animation tied to content identity alone.
            AnimatedContent(
                targetState = current.notification,
                transitionSpec = {
                    fadeIn(animationSpec = tween(FADE_IN_MILLIS)) togetherWith
                        fadeOut(animationSpec = tween(FADE_OUT_MILLIS))
                },
                label = "lesson",
            ) { notification ->
                LessonContent(
                    notification = notification,
                    submitting = current.submitting,
                    spaceTitle = viewModel.spaceTitle,
                    canContinue = viewModel.studySpaceId.isNotBlank(),
                    onSkip = { viewModel.skip() },
                    onContinue = { viewModel.continueInSpace() },
                    onRespond = { viewModel.respond(it) },
                )
            }
        }
    }
}

/** The lesson: context, headline, teaching content, then a minimal action area.
 *
 * The action area is where NEW_DESIGN.MD's hierarchy rule does real work. Every action used to be
 * an identical purple chip — three primary actions, which is the same as none. "Another way" now
 * carries the accent, as the one action the whole skip experience is built around; everything else
 * recedes to secondary. Same capabilities, one obvious default. Leaving is still the native
 * swipe-back gesture, never a button. */
@Composable
private fun LessonContent(
    notification: NotificationDto,
    submitting: Boolean,
    spaceTitle: String,
    canContinue: Boolean,
    onSkip: () -> Unit,
    onContinue: () -> Unit,
    onRespond: (InteractionType) -> Unit,
) {
    val listState = rememberScalingLazyListState()
    ScalingLazyColumn(
        state = listState,
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(horizontal = 14.dp, vertical = 10.dp),
        verticalArrangement = Arrangement.spacedBy(AnkiSpacing.between),
    ) {
        item { LessonHeader(spaceTitle = spaceTitle, strategy = notification.strategy) }
        item {
            Text(
                notification.headline,
                style = MaterialTheme.typography.title3,
                color = MaterialTheme.colors.onSurface,
            )
        }
        items(notification.blocks) { block -> TeachingBlock(block) }

        item { Spacer(Modifier.height(AnkiSpacing.tight)) }
        item {
            ActionChip(
                label = "Another way",
                onClick = onSkip,
                enabled = !submitting,
                primary = true,
            )
        }
        if (canContinue) {
            item {
                ActionChip(
                    label = "Continue",
                    onClick = onContinue,
                    enabled = !submitting,
                    primary = false,
                )
            }
        }
        items(InteractionType.entries, key = { it.name }) { interaction ->
            ActionChip(
                label = interaction.label,
                onClick = { onRespond(interaction) },
                enabled = !submitting,
                primary = false,
            )
        }
        item { Spacer(Modifier.height(AnkiSpacing.inner)) }
    }
}

/** Context, in two quiet lines: which space, and how it's being taught. The accent dot is the only
 * colour — it anchors the eye at the top without a decorative icon. The strategy is shown in
 * sentence case; it used to be upper-cased, which made a contextual label shout over the headline
 * it introduces (NEW_DESIGN.MD: no unnecessary capitalization). */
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
                    modifier = Modifier.semantics { contentDescription = "Study space: $spaceTitle" },
                )
            }
        }
        strategy?.let {
            Text(
                humanizeStrategy(it),
                style = MaterialTheme.typography.caption3,
                color = AnkiPalette.violetSoft,
                modifier = Modifier
                    .padding(top = AnkiSpacing.tight)
                    .semantics { contentDescription = "Taught as: ${humanizeStrategy(it)}" },
            )
        }
    }
}

/** A block's prose, plus its notation when it has any.
 *
 * `latex` arrives already rendered to Unicode by the backend (`θ̂ = (XᵀX)⁻¹Xᵀy`), so it's shown in
 * the normal proportional face — monospace would break the combining accents and read like code.
 * A display equation gets its own raised inset: centred, high contrast, with real breathing room,
 * so the eye finds the mathematics instantly among prose. A flat rounded rectangle costs nothing
 * to render, which is why notation can be first-class here without a rendering engine. */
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
                    .padding(horizontal = 10.dp, vertical = 10.dp)
                    .semantics { contentDescription = "Equation" },
            )
        }
    }
}

/** One action chip. A single definition so every action is identically sized and shaped, with
 * `primary` the only thing that varies — the accent belongs to exactly one action per screen. */
@Composable
private fun ActionChip(label: String, onClick: () -> Unit, enabled: Boolean, primary: Boolean) {
    Chip(
        label = { Text(label) },
        onClick = onClick,
        colors = if (primary) ChipDefaults.primaryChipColors() else ChipDefaults.secondaryChipColors(),
        shape = AnkiShapes.card,
        enabled = enabled,
        modifier = Modifier.fillMaxWidth(),
    )
}

/** The lesson's silhouette while it loads — headline, a few prose lines, an equation inset. The
 * space title is already known from navigation, so the header is real, not a placeholder: the
 * screen never looks empty or broken. Only the first load shows this; Skip and Continue keep the
 * previous lesson on screen until the next one arrives. */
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
