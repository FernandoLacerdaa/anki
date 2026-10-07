package com.anki.wearos.presentation.components

import androidx.compose.foundation.background
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.text.font.FontWeight
import androidx.wear.compose.material.Chip
import androidx.wear.compose.material.ChipDefaults
import androidx.wear.compose.material.MaterialTheme
import androidx.wear.compose.material.Text
import com.anki.wearos.presentation.theme.AnkiPalette
import com.anki.wearos.presentation.theme.AnkiShapes
import com.anki.wearos.presentation.theme.AnkiSpacing

/** The shared vocabulary every screen builds from (DESIGN.md: component consistency).
 *
 * Each of these is a flat rectangle of colour and a Text — no shadows, no gradients, no images, no
 * animation. That is deliberate: on a watch the premium feeling has to come from hierarchy and
 * restraint, and anything that costs frames costs more than it's worth. */

/** A thin progress track. Two rounded rectangles — the cheapest possible way to show "how far in
 * am I", and far more glanceable on a wrist than a percentage. Fully clamped, so a bad value can
 * never draw outside the track. */
@Composable
fun ProgressTrack(
    progress: Float,
    modifier: Modifier = Modifier,
    height: Dp = 4.dp,
    color: Color = AnkiPalette.violetSoft,
) {
    val safe = progress.coerceIn(0f, 1f)
    Box(
        modifier = modifier
            .fillMaxWidth()
            .height(height)
            .clip(AnkiShapes.badge)
            .background(AnkiPalette.track),
    ) {
        if (safe > 0f) {
            Box(
                modifier = Modifier
                    .fillMaxWidth(safe)
                    .height(height)
                    .clip(AnkiShapes.badge)
                    .background(color),
            )
        }
    }
}

/** A skeleton block: the silhouette of content that hasn't arrived yet.
 *
 * DESIGN.md prefers skeletons to spinners, and the reason is honest feedback — a skeleton says
 * "a card is coming, here is its shape", where a spinner only says "wait". Deliberately NOT
 * shimmering: a shimmer is an infinite animation, which on a watch means never letting the frame
 * loop idle, for decoration. Static blocks communicate the same thing for free. */
@Composable
fun SkeletonBlock(width: Dp? = null, height: Dp = 12.dp, fraction: Float = 1f) {
    val base = Modifier
        .height(height)
        .clip(AnkiShapes.skeleton)
        .background(AnkiPalette.skeleton)
    Box(modifier = if (width != null) base.width(width) else base.fillMaxWidth(fraction))
}

/** The skeleton of a study-space card — same shape, padding and radius as the real card, so the
 * list doesn't jump when content lands. */
@Composable
fun StudySpaceCardSkeleton() {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clip(AnkiShapes.card)
            .background(AnkiPalette.surface)
            .padding(horizontal = AnkiSpacing.cardHorizontal, vertical = AnkiSpacing.cardVertical),
        verticalArrangement = Arrangement.spacedBy(AnkiSpacing.inner),
    ) {
        SkeletonBlock(height = 14.dp, fraction = 0.85f)
        SkeletonBlock(height = 10.dp, fraction = 0.5f)
        SkeletonBlock(height = 4.dp, fraction = 1f)
    }
}

/** A meaningful empty/message state (DESIGN.md: "Never make the application feel broken").
 * A headline that says what's true, and one quiet line telling the student what happens next. */
@Composable
fun MessageState(title: String, detail: String? = null) {
    Column(
        modifier = Modifier.fillMaxSize().padding(AnkiSpacing.screenCentered),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Text(
            title,
            style = MaterialTheme.typography.title3,
            color = MaterialTheme.colors.onSurface,
            textAlign = TextAlign.Center,
        )
        if (detail != null) {
            Spacer(Modifier.height(AnkiSpacing.inner))
            Text(
                detail,
                style = MaterialTheme.typography.body2,
                color = MaterialTheme.colors.onSurfaceVariant,
                textAlign = TextAlign.Center,
            )
        }
    }
}

/** A single accent dot — the smallest possible "this one is live" marker. Used instead of an icon
 * where an icon would be decoration (DESIGN.md: never use icons purely for decoration). */
@Composable
fun AccentDot(color: Color = MaterialTheme.colors.primary, size: Dp = 5.dp) {
    Box(
        modifier = Modifier
            .size(size)
            .clip(AnkiShapes.badge)
            .background(color),
    )
}

/** An error the student can actually act on (NEW_DESIGN.MD: errors must be calm and actionable).
 *
 * A message with no way forward is a dead end — the student's only option was to swipe away and
 * hope. When the failure is one a retry can fix, this offers exactly one button; when it isn't,
 * it stays a message rather than offering an action that would fail identically. */
@Composable
fun ErrorState(error: UserFacingError, onRetry: (() -> Unit)? = null) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(AnkiSpacing.screenCentered),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Text(
            error.title,
            style = MaterialTheme.typography.title3,
            color = MaterialTheme.colors.onSurface,
            textAlign = TextAlign.Center,
        )
        Spacer(Modifier.height(AnkiSpacing.inner))
        Text(
            error.detail,
            style = MaterialTheme.typography.body2,
            color = MaterialTheme.colors.onSurfaceVariant,
            textAlign = TextAlign.Center,
        )
        if (onRetry != null && error.retryable) {
            Spacer(Modifier.height(AnkiSpacing.sectionGap))
            Chip(
                label = { ButtonLabel("Try again") },
                onClick = onRetry,
                colors = AnkiChips.secondary(),
                border = AnkiChips.secondaryBorder(),
                shape = AnkiShapes.card,
                modifier = Modifier.fillMaxWidth(),
            )
        }
    }
}

/** A teaching strategy's API name as a person would read it: `hidden_assumption` -> "Hidden
 * assumption". The screen used to shout these in all-caps, which NEW_DESIGN.MD rules out
 * ("no unnecessary capitalization") and which made a quiet contextual label compete with the
 * headline it sits above. Sentence case keeps it a label. */
fun humanizeStrategy(raw: String): String =
    raw.replace('_', ' ')
        .trim()
        .replaceFirstChar { it.uppercase() }

/**
 * The app's two button styles, with every colour stated explicitly.
 *
 * Never use `ChipDefaults.secondaryChipColors()` here. It derives the label colour by looking the
 * background up in the theme by value, and a palette collision once made every secondary label
 * near-black on a near-black button (1.10:1 contrast — unreadable). Explicit colours cannot be
 * silently re-resolved by a theme change.
 */
object AnkiChips {
    /** The one accent action per screen. Dark label on violet: 5.95:1. */
    @Composable
    fun primary() = ChipDefaults.chipColors(
        backgroundColor = MaterialTheme.colors.primary,
        contentColor = MaterialTheme.colors.onPrimary,
        secondaryContentColor = MaterialTheme.colors.onPrimary,
        iconColor = MaterialTheme.colors.onPrimary,
    )

    /** Every other action. A light, clearly-bounded button with a white label: 11.5:1. */
    @Composable
    fun secondary() = ChipDefaults.chipColors(
        backgroundColor = AnkiPalette.buttonSurface,
        contentColor = AnkiPalette.buttonText,
        secondaryContentColor = AnkiPalette.buttonText,
        iconColor = AnkiPalette.buttonText,
    )

    /** The hairline that keeps a secondary button's edge visible on a dimmed or angled screen. */
    @Composable
    fun secondaryBorder() = ChipDefaults.chipBorder(
        borderStroke = BorderStroke(1.dp, AnkiPalette.buttonBorder),
    )
}

/** A button label. Medium weight and a touch larger than body text, because a label is read in a
 * glance on a moving wrist — regular weight at small sizes is where legibility goes first.
 * `centered` for screens whose content is a centred column, where a start-aligned label breaks it. */
@Composable
fun ButtonLabel(text: String, centered: Boolean = false) {
    Text(
        text,
        fontWeight = FontWeight.Medium,
        fontSize = 15.sp,
        maxLines = 1,
        textAlign = if (centered) TextAlign.Center else null,
        modifier = if (centered) Modifier.fillMaxWidth() else Modifier,
    )
}
