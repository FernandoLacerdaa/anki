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
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.LineBreak
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.Dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.wear.compose.foundation.lazy.ScalingLazyColumn
import androidx.wear.compose.foundation.lazy.ScalingLazyColumnDefaults
import androidx.wear.compose.foundation.lazy.items
import androidx.wear.compose.foundation.lazy.rememberScalingLazyListState
import androidx.wear.compose.material.Chip
import androidx.wear.compose.material.ChipDefaults
import androidx.wear.compose.material.MaterialTheme
import androidx.wear.compose.material.Text
import com.anki.wearos.data.api.dto.NotificationDto
import com.anki.wearos.presentation.components.AccentDot
import com.anki.wearos.presentation.components.AnkiScaffold
import com.anki.wearos.presentation.components.rotaryScroll
import com.anki.wearos.presentation.components.AnkiChips
import com.anki.wearos.presentation.components.ButtonLabel
import com.anki.wearos.presentation.components.ErrorState
import com.anki.wearos.presentation.components.MessageState
import com.anki.wearos.presentation.components.SkeletonBlock
import com.anki.wearos.presentation.components.humanizeStrategy
import com.anki.wearos.presentation.theme.AnkiPalette
import com.anki.wearos.presentation.theme.AnkiShapes
import com.anki.wearos.presentation.theme.AnkiSpacing
import com.anki.wearos.presentation.theme.AnkiType

/** Gap between paragraphs of one block — clearly larger than the 22sp line spacing inside them,
 * so a paragraph break is something the eye actually registers. */
private val PARAGRAPH_GAP = 12.dp

/** Extra room before a new block, on top of the paragraph gap: block > paragraph > line. */
private val BLOCK_EXTRA_GAP = 10.dp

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
        // Non-scrolling states still get the frame, so the time never disappears mid-flow.
        is ContentUiState.Loading -> AnkiScaffold(listState = null) { LessonSkeleton(viewModel.spaceTitle) }

        is ContentUiState.Error -> AnkiScaffold(listState = null) {
            ErrorState(error = current.error, onRetry = { viewModel.retry() })
        }

        is ContentUiState.Exhausted -> AnkiScaffold(listState = null) {
            MessageState(
                title = "That's every angle",
                detail = "Nothing new to add on this one right now.",
            )
        }

        // Already navigating away; keep the frame occupied so nothing flashes empty on the way out.
        is ContentUiState.Responded -> AnkiScaffold(listState = null) { LessonSkeleton(viewModel.spaceTitle) }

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
    // Computed once per lesson, not per recomposition: re-paragraphing is cheap, but a list that
    // rebuilt its items on every `submitting` flip would also churn their keys.
    val lines = remember(notification) { lessonLines(notification) }

    // The frame is per lesson, inside the crossfade, because the list state is: every lesson is a
    // fresh list that starts at the top, and its scroll indicator must track that list, not the
    // previous one.
    AnkiScaffold(listState = listState) {
    ScalingLazyColumn(
        state = listState,
        // The bezel is how a Galaxy Watch is meant to scroll. A finger dragged across the lesson
        // covers the very text being read.
        modifier = Modifier.fillMaxSize().rotaryScroll(listState),
        contentPadding = PaddingValues(horizontal = readingInset(), vertical = 10.dp),
        // Three distinct distances, each visibly larger than the last: line spacing (inside the
        // text style), the gap between paragraphs (here), and the extra gap before a new block
        // (`startsBlock`). The first version used a 6dp paragraph gap, which on screen was barely
        // larger than the line spacing — the text was split into paragraphs that nobody could see.
        verticalArrangement = Arrangement.spacedBy(PARAGRAPH_GAP),
        // Gentler than Wear's default 0.7 shrink. Text near the edge still recedes — it fades, and
        // shrinks a little — but no longer visibly collapses while you are part-way through it.
        scalingParams = ScalingLazyColumnDefaults.scalingParams(edgeScale = 0.92f, edgeAlpha = 0.45f),
    ) {
        item(key = "header") { LessonHeader(spaceTitle = spaceTitle, strategy = notification.strategy) }
        item(key = "headline") {
            Text(
                notification.headline,
                // Balanced breaking for the headline too: no single word stranded on its last line.
                style = MaterialTheme.typography.title3.copy(lineBreak = LineBreak.Heading),
                color = MaterialTheme.colors.onSurface,
                modifier = Modifier.padding(bottom = AnkiSpacing.tight),
            )
        }
        items(lines, key = { it.key }) { line -> LessonLineView(line) }

        item { Spacer(Modifier.height(AnkiSpacing.sectionGap)) }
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

/** One readable unit of a lesson. A teaching block is broken into several of these so that each
 * list item is short — see ReadableText.kt for why that matters on a scrolling watch list. */
private sealed interface LessonLine {
    val key: String
    /** True for the first line of a new block, which gets extra space above it. */
    val startsBlock: Boolean

    /** `label` is set only on a block's first paragraph. It lives inside the paragraph's item rather
     * than as an item of its own, so the paragraph gap never separates a label from its text. */
    data class Paragraph(
        override val key: String,
        val text: String,
        override val startsBlock: Boolean,
        val label: String? = null,
    ) : LessonLine
    data class Prompt(override val key: String, val label: String, val text: String) : LessonLine {
        override val startsBlock = true
    }
    data class Signpost(override val key: String, val label: String, val text: String) : LessonLine {
        override val startsBlock = true
    }
    data class Equation(override val key: String, val latex: String) : LessonLine {
        override val startsBlock = false
    }
}

/** Turns the backend's blocks into watch-sized lines. Pure: same lesson, same lines. */
private fun lessonLines(notification: NotificationDto): List<LessonLine> {
    val lines = mutableListOf<LessonLine>()
    var previousType: String? = null

    notification.blocks.forEachIndexed { blockIndex, block ->
        val type = block.blockType
        val text = block.content.trim()

        when {
            // A question is a pause, not more exposition: one raised card, kept whole.
            isPrompt(type) && text.isNotEmpty() ->
                lines += LessonLine.Prompt("b$blockIndex-prompt", blockLabel(type), text)

            // "Up next" is navigation, not content — quiet, at the end.
            isSignpost(type) && text.isNotEmpty() ->
                lines += LessonLine.Signpost("b$blockIndex-next", blockLabel(type), text)

            else -> {
                val label = blockLabel(type).takeIf { shouldLabel(type, previousType, notification.strategy) }
                splitIntoReadableParagraphs(text).forEachIndexed { i, paragraph ->
                    lines += LessonLine.Paragraph(
                        key = "b$blockIndex-p$i",
                        text = paragraph,
                        // Every block after the first opens with extra room, labelled or not.
                        startsBlock = i == 0 && blockIndex > 0,
                        label = if (i == 0) label else null,
                    )
                }
            }
        }

        block.latex?.takeIf { it.isNotBlank() }?.let { lines += LessonLine.Equation("b$blockIndex-eq", it) }
        previousType = type
    }
    return lines
}

@Composable
private fun LessonLineView(line: LessonLine) {
    val gap = if (line.startsBlock) Modifier.padding(top = BLOCK_EXTRA_GAP) else Modifier
    when (line) {
        is LessonLine.Paragraph -> Column(modifier = gap.fillMaxWidth()) {
            line.label?.let {
                Text(it, style = AnkiType.blockLabel, color = AnkiPalette.violetSoft)
                Spacer(Modifier.height(AnkiSpacing.tight))
            }
            Text(line.text, style = AnkiType.reading, color = MaterialTheme.colors.onSurface)
        }

        is LessonLine.Prompt -> Column(
            modifier = gap
                .fillMaxWidth()
                .clip(AnkiShapes.inset)
                .background(AnkiPalette.surfaceRaised)
                .padding(horizontal = 12.dp, vertical = 10.dp),
        ) {
            Text(line.label, style = AnkiType.blockLabel, color = AnkiPalette.violetSoft)
            Spacer(Modifier.height(AnkiSpacing.tight))
            Text(line.text, style = AnkiType.reading, color = MaterialTheme.colors.onSurface)
        }

        is LessonLine.Signpost -> Column(modifier = gap.fillMaxWidth()) {
            Text(line.label, style = AnkiType.blockLabel, color = MaterialTheme.colors.onSurfaceVariant)
            Spacer(Modifier.height(AnkiSpacing.tight))
            Text(
                line.text,
                style = MaterialTheme.typography.body2,
                color = MaterialTheme.colors.onSurfaceVariant,
            )
        }

        // `latex` arrives already rendered to Unicode by the backend (`θ̂ = (XᵀX)⁻¹Xᵀy`), so it is
        // shown in the proportional face — monospace would break the combining accents. A display
        // equation gets its own raised inset so the eye finds the mathematics among prose.
        is LessonLine.Equation -> Text(
            line.latex,
            style = MaterialTheme.typography.body1,
            color = MaterialTheme.colors.onSurface,
            textAlign = TextAlign.Center,
            modifier = Modifier
                .fillMaxWidth()
                .padding(vertical = AnkiSpacing.tight)
                .clip(AnkiShapes.inset)
                .background(AnkiPalette.surfaceRaised)
                .padding(horizontal = 10.dp, vertical = 10.dp)
                .semantics { contentDescription = "Equation" },
        )
    }
}

/**
 * Side inset for reading text, sized from the screen rather than fixed.
 *
 * A round screen is narrowest exactly where the top and bottom lines of a scrolling paragraph sit,
 * and a fixed 14dp left text there touching the bezel. ~10% of the width on a round face keeps
 * every line inside the circle — and a narrower measure is easier to read anyway: the eye loses
 * its place returning across a long line, even a short-long one.
 */
@Composable
private fun readingInset(): Dp {
    val configuration = LocalConfiguration.current
    return if (configuration.isScreenRound) (configuration.screenWidthDp * 0.10f).dp else 12.dp
}

/** One action chip. A single definition so every action is identically sized and shaped, with
 * `primary` the only thing that varies — the accent belongs to exactly one action per screen. */
@Composable
private fun ActionChip(label: String, onClick: () -> Unit, enabled: Boolean, primary: Boolean) {
    Chip(
        label = { ButtonLabel(label) },
        onClick = onClick,
        colors = if (primary) AnkiChips.primary() else AnkiChips.secondary(),
        border = if (primary) ChipDefaults.chipBorder() else AnkiChips.secondaryBorder(),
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
        contentPadding = PaddingValues(horizontal = readingInset(), vertical = 10.dp),
        verticalArrangement = Arrangement.spacedBy(AnkiSpacing.between),
    ) {
        item { LessonHeader(spaceTitle = spaceTitle, strategy = null) }
        item { SkeletonBlock(height = 16.dp, fraction = 0.9f) }
        item { SkeletonBlock(height = 12.dp, fraction = 1f) }
        item { SkeletonBlock(height = 12.dp, fraction = 0.75f) }
        item { SkeletonBlock(height = 34.dp, fraction = 1f) }
    }
}
