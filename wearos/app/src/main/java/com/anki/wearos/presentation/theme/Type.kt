package com.anki.wearos.presentation.theme

import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.LineBreak
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.sp
import androidx.wear.compose.material.Typography

/** Typography is the primary design element (WATCH_DESING.md): hierarchy and spacing carry the
 * design, not decoration. No custom font is bundled (an asset + extra weights would cost startup
 * and memory for no real gain on a watch) — this is the system face, tuned for a strong hierarchy
 * and generous line spacing so the educational content itself reads beautifully.
 *
 * Only the roles the app actually uses are overridden; the rest keep Wear Material defaults. */
val AnkiTypography = Typography(
    // Study-space titles, teaching headlines — the loudest thing on screen.
    title3 = TextStyle(
        fontFamily = FontFamily.Default,
        fontWeight = FontWeight.SemiBold,
        fontSize = 17.sp,
        lineHeight = 22.sp,
        letterSpacing = 0.sp,
    ),
    // Teaching prose — the content the student reads. Airy line height for comfortable reading.
    body2 = TextStyle(
        fontFamily = FontFamily.Default,
        fontWeight = FontWeight.Normal,
        fontSize = 14.sp,
        lineHeight = 20.sp,
        letterSpacing = 0.1.sp,
    ),
    // Display equations — a touch larger and calmer than prose so notation stands on its own.
    body1 = TextStyle(
        fontFamily = FontFamily.Default,
        fontWeight = FontWeight.Medium,
        fontSize = 15.sp,
        lineHeight = 22.sp,
        letterSpacing = 0.sp,
    ),
    // Metadata: concept counts, the "how this is taught" label. Quiet, wide-tracked, small.
    caption2 = TextStyle(
        fontFamily = FontFamily.Default,
        fontWeight = FontWeight.Medium,
        fontSize = 12.sp,
        lineHeight = 15.sp,
        letterSpacing = 0.4.sp,
    ),
    // The quietest tier: "Never studied", secondary metadata.
    caption3 = TextStyle(
        fontFamily = FontFamily.Default,
        fontWeight = FontWeight.Normal,
        fontSize = 11.sp,
        lineHeight = 14.sp,
        letterSpacing = 0.4.sp,
    ),
)

/**
 * Text styles outside the Wear Material role set — chiefly the one the lesson itself is read in.
 */
object AnkiType {
    /**
     * Lesson prose: the thing the student actually reads, so it gets its own style instead of
     * borrowing `body2`, which also has to serve captions and dialog copy.
     *
     * Sized and spaced for reading on a wrist rather than for fitting more in:
     * - 15sp, one step up from body2's 14sp — at arm's length on a moving wrist, the smaller size is
     *   where legibility goes first.
     * - 22sp line height (~1.47×). Generous leading is what makes a narrow column readable; tight
     *   leading on short lines turns a paragraph into a block of texture.
     * - `LineBreak.Paragraph`: balanced, high-quality line breaking. On a column only ~24 characters
     *   wide the default greedy breaker leaves a ragged right edge and orphaned last words; this
     *   evens line lengths across the whole paragraph. Hyphenation is deliberately left off — it
     *   uses the device locale, and English lessons on a Portuguese-locale watch would be broken
     *   with the wrong language's rules.
     * - Centred. On a round screen, start-aligned text runs into the curve at the top and bottom of
     *   the circle and reads as off-centre. Wear OS guidance is to centre text that is short and
     *   start-align long text — so the lesson is cut into short paragraphs (see ReadableText.kt)
     *   precisely so it can be centred. Balanced line breaking keeps a centred paragraph's edges even.
     */
    val reading = TextStyle(
        fontFamily = FontFamily.Default,
        fontWeight = FontWeight.Normal,
        fontSize = 15.sp,
        lineHeight = 22.sp,
        letterSpacing = 0.1.sp,
        lineBreak = LineBreak.Paragraph,
        textAlign = TextAlign.Center,
    )

    /** A block's label ("Think about it", "In practice"): small, medium weight, tracked. Drawn
     * inside a pill on the lesson screen, so it reads as a landmark rather than as more text. */
    val blockLabel = TextStyle(
        fontFamily = FontFamily.Default,
        fontWeight = FontWeight.Medium,
        fontSize = 11.sp,
        lineHeight = 14.sp,
        letterSpacing = 0.4.sp,
    )
}
