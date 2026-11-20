package com.anki.companion.presentation.components

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.clickable
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.anki.companion.presentation.theme.AnkiPalette
import com.anki.companion.presentation.theme.AnkiShapes
import com.anki.companion.presentation.theme.AnkiSpacing

/**
 * The phone's shared vocabulary, mirroring the watch's `AnkiComponents.kt`.
 *
 * Each of these is a flat rectangle of colour and some text. No shadows, no gradients, no images,
 * no animation — the premium feeling has to come from hierarchy, spacing and restraint, which are
 * also free to render. Same discipline on both devices.
 */

/** A card. The single container in the app: every list row, every panel is one of these. */
@Composable
fun AnkiCard(
    modifier: Modifier = Modifier,
    raised: Boolean = false,
    content: @Composable ColumnScope.() -> Unit,
) {
    Column(
        modifier = modifier
            .fillMaxWidth()
            .clip(AnkiShapes.card)
            .background(if (raised) AnkiPalette.surfaceRaised else AnkiPalette.surface)
            .padding(horizontal = AnkiSpacing.cardHorizontal, vertical = AnkiSpacing.cardVertical),
        verticalArrangement = Arrangement.spacedBy(AnkiSpacing.tight),
        content = content,
    )
}

/** A thin progress track — two rounded rectangles, the cheapest possible "how far in am I", and
 * more glanceable than a percentage. Clamped, so a bad value can never draw outside the track. */
@Composable
fun ProgressTrack(
    progress: Float,
    modifier: Modifier = Modifier,
    height: Dp = 5.dp,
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

/** A status dot. The smallest possible state marker, used instead of an icon wherever an icon
 * would be decoration. */
@Composable
fun StatusDot(color: Color, size: Dp = 7.dp) {
    Box(modifier = Modifier.size(size).clip(AnkiShapes.badge).background(color))
}

/** A skeleton block: the silhouette of content that hasn't arrived.
 *
 * Deliberately not shimmering — a shimmer is an infinite animation, i.e. a frame loop that never
 * idles, for decoration. A static block says the same thing for free. */
@Composable
fun SkeletonBlock(height: Dp = 14.dp, fraction: Float = 1f) {
    Box(
        modifier = Modifier
            .fillMaxWidth(fraction)
            .height(height)
            .clip(AnkiShapes.inset)
            .background(AnkiPalette.skeleton),
    )
}

/** A meaningful empty or error state: what's true, then what happens next. Never "Nothing here." */
@Composable
fun MessageState(title: String, detail: String? = null, action: (@Composable () -> Unit)? = null) {
    Column(
        modifier = Modifier.fillMaxSize().padding(AnkiSpacing.screenCentered),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Text(
            title,
            style = MaterialTheme.typography.titleMedium,
            color = MaterialTheme.colorScheme.onSurface,
            textAlign = TextAlign.Center,
        )
        if (detail != null) {
            Spacer(Modifier.height(AnkiSpacing.inner))
            Text(
                detail,
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                textAlign = TextAlign.Center,
            )
        }
        if (action != null) {
            Spacer(Modifier.height(AnkiSpacing.sectionGap))
            action()
        }
    }
}

/** The small tracked label above a section — the one piece of typography doing editorial work.
 * Upper-cased here rather than in the caller so the tracking and the casing always travel
 * together; a tracked label in sentence case reads as a mistake. */
@Composable
fun SectionLabel(text: String, modifier: Modifier = Modifier) {
    Text(
        text.uppercase(),
        style = MaterialTheme.typography.labelSmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
        modifier = modifier,
    )
}

/** A screen's header: the product mark, then the screen's own name.
 *
 * Two lines instead of one, because a single bare title is the thing that makes an app look like a
 * wireframe. The mark is tiny and muted — present, never competing. */
@Composable
fun ScreenHeader(
    title: String,
    eyebrow: String = "Palmful",
    onEyebrowClick: (() -> Unit)? = null,
    trailing: (@Composable () -> Unit)? = null,
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.Bottom,
    ) {
        Column(modifier = Modifier.weight(1f)) {
            // Inside a folder the eyebrow becomes the way back ("‹ Library") — the breadcrumb and
            // the back button are the same element, which is why it costs no extra chrome.
            SectionLabel(
                eyebrow,
                modifier = if (onEyebrowClick != null) Modifier.clickable(onClick = onEyebrowClick) else Modifier,
            )
            Spacer(Modifier.height(AnkiSpacing.tight))
            Text(
                title,
                style = MaterialTheme.typography.headlineSmall,
                color = MaterialTheme.colorScheme.onSurface,
                maxLines = 2,
                overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis,
            )
        }
        trailing?.invoke()
    }
}

/** A bordered, tappable surface. The alternative to a filled button for something that is a
 * *place* rather than an action — a drop zone, a large target. The border is a hairline, so it
 * reads as an edge rather than a box. */
@Composable
fun OutlinedSurface(
    onClick: () -> Unit,
    enabled: Boolean = true,
    modifier: Modifier = Modifier,
    content: @Composable ColumnScope.() -> Unit,
) {
    Column(
        modifier = modifier
            .fillMaxWidth()
            .clip(AnkiShapes.card)
            .background(AnkiPalette.surface)
            .border(1.dp, AnkiPalette.hairline, AnkiShapes.card)
            .clickable(enabled = enabled, onClick = onClick)
            .padding(horizontal = AnkiSpacing.cardHorizontal, vertical = AnkiSpacing.sectionGap),
        horizontalAlignment = Alignment.CenterHorizontally,
        // Centred vertically so the zone reads the same whether it is 120dp tall or most of the
        // screen — the caller decides its height, this decides how it sits.
        verticalArrangement = Arrangement.Center,
        content = content,
    )
}
