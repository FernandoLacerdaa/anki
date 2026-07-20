package com.anki.wearos.presentation.theme

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.unit.dp

/** Spacing and shape tokens (DESIGN.md: "Ensure consistency everywhere").
 *
 * Every screen pulls its padding, gaps and radii from here rather than picking numbers inline —
 * which is how a UI drifts into looking almost-but-not-quite aligned. One scale, used everywhere.
 * Values are chosen for a round watch face: side padding has to clear the curve, and touch targets
 * have to stay comfortable for a fingertip on a moving wrist. */
object AnkiSpacing {
    /** Between tightly related lines inside one component (a value and its label). */
    val tight = 3.dp

    /** Between elements inside a card. */
    val inner = 6.dp

    /** Between cards / list items. */
    val between = 8.dp

    /** A card's internal breathing room. */
    val cardHorizontal = 14.dp
    val cardVertical = 12.dp

    /** A scrolling list's content inset. Horizontal clears the round bezel. */
    val screenHorizontal = 12.dp
    val screenVertical = 8.dp

    /** Around centred single-message screens (empty, error, exhausted). */
    val screenCentered = 20.dp

    /** Separates a block of content from the actions below it. */
    val sectionGap = 12.dp
}

object AnkiShapes {
    /** Cards and chips. Soft, generous — reads modern without becoming a pill. */
    val card = RoundedCornerShape(18.dp)

    /** Something inset *inside* a card (a display equation). Tighter than its container, so the
     * nesting reads as intentional rather than as two competing rectangles. */
    val inset = RoundedCornerShape(12.dp)

    /** Small pill-ish elements: the progress track's rounded ends, the accent dot. */
    val badge = RoundedCornerShape(6.dp)

    /** Skeleton placeholder blocks. */
    val skeleton = RoundedCornerShape(8.dp)
}
