package com.anki.wearos.presentation.content

import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.composed
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.positionChange
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.LineBreak
import androidx.compose.ui.text.style.TextOverflow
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
import kotlin.math.abs
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch

/** Gap between paragraphs of one block — clearly larger than the 22sp line spacing inside them,
 * so a paragraph break is something the eye actually registers. */
private val PARAGRAPH_GAP = 12.dp

/** Extra room before a new block, on top of the paragraph gap: block > paragraph > line. */
private val BLOCK_EXTRA_GAP = 12.dp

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
 * swipe-back gesture, never a button, and swiping left is Continue — the next card, as in a deck. */
@Composable
internal fun LessonContent(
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
        modifier = Modifier
            .fillMaxSize()
            .rotaryScroll(listState)
            .swipeToNextCard(enabled = canContinue && !submitting, onNext = onContinue),
        contentPadding = PaddingValues(horizontal = readingInset(), vertical = 10.dp),
        // Three distinct distances, each visibly larger than the last: line spacing (inside the
        // text style), the gap between paragraphs (here), and the extra gap before a new block
        // (`startsBlock`). The first version used a 6dp paragraph gap, which on screen was barely
        // larger than the line spacing — the text was split into paragraphs that nobody could see.
        verticalArrangement = Arrangement.spacedBy(PARAGRAPH_GAP),
        // Gentler than Wear's default 0.7 shrink, firmer than the 0.92 this used to be. Paragraphs
        // are now short, so shrinking near the edge no longer collapses text mid-read — and at 0.92
        // lines near the top and bottom stayed full width and ran off the curve of the screen.
        scalingParams = ScalingLazyColumnDefaults.scalingParams(edgeScale = 0.84f, edgeAlpha = 0.4f),
    ) {
        item(key = "header") { LessonHeader(spaceTitle = spaceTitle, strategy = notification.strategy) }
        item(key = "headline") {
            Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.fillMaxWidth()) {
                Text(
                    notification.headline,
                    // Balanced breaking for the headline too: no single word stranded on its last line.
                    style = MaterialTheme.typography.title3.copy(lineBreak = LineBreak.Heading),
                    color = MaterialTheme.colors.onSurface,
                    textAlign = TextAlign.Center,
                )
                // A short rule: the headline ends here and the lesson begins.
                Spacer(Modifier.height(10.dp))
                Box(
                    Modifier
                        .size(width = 22.dp, height = 2.dp)
                        .clip(RoundedCornerShape(1.dp))
                        .background(AnkiPalette.violetSoft.copy(alpha = 0.6f)),
                )
                Spacer(Modifier.height(AnkiSpacing.tight))
            }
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

/** How far left a swipe must travel before letting go moves to the next card. Short of it, the
 * card springs back, so a drag that started as a scroll can't turn the page by accident. */
private val SWIPE_NEXT_DISTANCE = 48.dp

/** Swipe left for the next card, as in a flashcard deck.
 *
 * Only a leftward drag is claimed. A rightward one is left untouched so the watch's native
 * swipe-back still closes the lesson, and a mostly vertical one is left to the list so it still
 * scrolls. The card follows the finger and fades a little, so the gesture is felt before it lands. */
private fun Modifier.swipeToNextCard(enabled: Boolean, onNext: () -> Unit): Modifier = composed {
    val offset = remember { Animatable(0f) }
    val currentEnabled by rememberUpdatedState(enabled)
    val currentOnNext by rememberUpdatedState(onNext)
    this
        .graphicsLayer {
            translationX = offset.value
            alpha = 1f - 0.5f * (-offset.value / size.width).coerceIn(0f, 1f)
        }
        .pointerInput(Unit) {
            val slop = viewConfiguration.touchSlop
            val threshold = SWIPE_NEXT_DISTANCE.toPx()
            coroutineScope {
                awaitEachGesture {
                    val down = awaitFirstDown(requireUnconsumed = false)
                    if (!currentEnabled) return@awaitEachGesture
                    var dx = 0f
                    var dy = 0f
                    var claimed = false
                    while (true) {
                        val change = awaitPointerEvent().changes.firstOrNull { it.id == down.id } ?: break
                        if (!change.pressed) break
                        val delta = change.positionChange()
                        dx += delta.x
                        dy += delta.y
                        if (!claimed) {
                            if (abs(dy) > slop && abs(dy) > abs(dx)) return@awaitEachGesture // a scroll
                            if (dx > slop) return@awaitEachGesture // swipe back: not ours
                            if (-dx > slop) claimed = true
                        }
                        if (claimed) {
                            change.consume()
                            launch { offset.snapTo(minOf(0f, dx)) }
                        }
                    }
                    if (!claimed) return@awaitEachGesture
                    if (-dx > threshold) {
                        currentOnNext()
                        launch { offset.animateTo(-size.width.toFloat(), tween(FADE_OUT_MILLIS)) }
                    } else {
                        launch { offset.animateTo(0f, spring()) }
                    }
                }
            }
        }
}

/** Context, in two quiet centred lines: which space, and how it's being taught. The accent dot is
 * the only colour — it anchors the eye at the top without a decorative icon. The strategy is shown in
 * sentence case; it used to be upper-cased, which made a contextual label shout over the headline
 * it introduces (NEW_DESIGN.MD: no unnecessary capitalization). A long space title ends in an
 * ellipsis rather than being cut mid-word at the edge of the circle. */
@Composable
private fun LessonHeader(spaceTitle: String, strategy: String?) {
    Column(
        modifier = Modifier.fillMaxWidth().padding(top = AnkiSpacing.tight),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        if (spaceTitle.isNotBlank()) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                AccentDot()
                Spacer(Modifier.width(6.dp))
                Text(
                    spaceTitle,
                    style = MaterialTheme.typography.caption2,
                    color = MaterialTheme.colors.onSurfaceVariant,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier
                        .weight(1f, fill = false)
                        .semantics { contentDescription = "Study space: $spaceTitle" },
                )
            }
        }
        strategy?.let {
            Text(
                humanizeStrategy(it),
                style = MaterialTheme.typography.caption3,
                color = AnkiPalette.violetSoft,
                textAlign = TextAlign.Center,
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
    /** A question, kept as one card — but its text is still broken into short paragraphs inside
     * it, so a long reflection doesn't become a 13-line block. */
    data class Prompt(override val key: String, val label: String, val paragraphs: List<String>) : LessonLine {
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
        val text = keepFractionsTogether(block.content.trim())

        when {
            // A question is a pause, not more exposition: one raised card, kept whole.
            isPrompt(type) && text.isNotEmpty() ->
                lines += LessonLine.Prompt("b$blockIndex-prompt", blockLabel(type), splitIntoReadableParagraphs(text))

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

        block.latex?.takeIf { it.isNotBlank() }?.let { lines += LessonLine.Equation("b$blockIndex-eq", keepFractionsTogether(it)) }
        previousType = type
    }
    return lines
}

/** Every line is centred — header, headline, labels, prose — so the lesson sits in the middle of the
 * round screen as one column instead of hugging its left edge. */
@Composable
private fun LessonLineView(line: LessonLine) {
    val gap = if (line.startsBlock) Modifier.padding(top = BLOCK_EXTRA_GAP) else Modifier
    when (line) {
        is LessonLine.Paragraph -> Column(modifier = gap.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
            line.label?.let {
                BlockLabel(it)
                Spacer(Modifier.height(6.dp))
            }
            Text(line.text, style = AnkiType.reading, color = MaterialTheme.colors.onSurface, modifier = Modifier.fillMaxWidth())
        }

        is LessonLine.Prompt -> Column(
            modifier = gap
                .fillMaxWidth()
                .clip(AnkiShapes.inset)
                .background(AnkiPalette.surfaceRaised)
                .padding(horizontal = 12.dp, vertical = 10.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            BlockLabel(line.label)
            line.paragraphs.forEachIndexed { i, paragraph ->
                Spacer(Modifier.height(if (i == 0) 6.dp else PARAGRAPH_GAP))
                Text(paragraph, style = AnkiType.reading, color = MaterialTheme.colors.onSurface, modifier = Modifier.fillMaxWidth())
            }
        }

        is LessonLine.Signpost -> Column(modifier = gap.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
            BlockLabel(line.label, color = MaterialTheme.colors.onSurfaceVariant)
            Spacer(Modifier.height(6.dp))
            Text(
                line.text,
                style = MaterialTheme.typography.body2,
                color = MaterialTheme.colors.onSurfaceVariant,
                textAlign = TextAlign.Center,
                modifier = Modifier.fillMaxWidth(),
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

/** A block's label as a small pill: a landmark the eye can find while scrolling, where plain small
 * text above a paragraph read as just another line. */
@Composable
private fun BlockLabel(text: String, color: Color = AnkiPalette.violetSoft) {
    Text(
        text,
        style = AnkiType.blockLabel,
        color = color,
        maxLines = 1,
        modifier = Modifier
            .clip(RoundedCornerShape(50))
            .background(color.copy(alpha = 0.14f))
            .padding(horizontal = 9.dp, vertical = 3.dp),
    )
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
    return if (configuration.isScreenRound) (configuration.screenWidthDp * 0.11f).dp else 12.dp
}

/** One action chip. A single definition so every action is identically sized and shaped, with
 * `primary` the only thing that varies — the accent belongs to exactly one action per screen. */
@Composable
private fun ActionChip(label: String, onClick: () -> Unit, enabled: Boolean, primary: Boolean) {
    Chip(
        label = { ButtonLabel(label, centered = true) },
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
