package com.anki.companion.presentation.theme

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.unit.dp

/**
 * Spacing and shape, in one place, so the UI can't drift into looking almost-aligned.
 *
 * The watch's scale re-pitched for a phone: the same *ratios*, roughly 1.5x the absolute values,
 * because a 1.2" round screen has to claw back every pixel while a phone has room to breathe and
 * looks cramped without it. Radii match the watch exactly — corner radius is a signature, and a
 * 18dp card on the watch next to a 4dp card on the phone would read as two different products.
 */
object AnkiSpacing {
    /** Between tightly related lines — a value and its label. */
    val tight = 4.dp

    /** Between elements inside a card. */
    val inner = 8.dp

    /** Between cards and list rows. */
    val between = 12.dp

    /** A card's internal breathing room. */
    val cardHorizontal = 16.dp
    val cardVertical = 14.dp

    /** A screen's content inset. */
    val screenHorizontal = 20.dp
    val screenVertical = 16.dp

    /** Around centred single-message screens (empty, error). */
    val screenCentered = 32.dp

    /** Separates a block of content from the actions below it. */
    val sectionGap = 20.dp

    /** Minimum comfortable touch target. Below this, a fingertip on the move misses. */
    val touchTarget = 48.dp
}

object AnkiShapes {
    /** Cards. Soft and generous — modern without becoming a pill. Matches the watch. */
    val card = RoundedCornerShape(18.dp)

    /** Something inset inside a card, tighter than its container so the nesting reads as
     * intentional rather than as two competing rectangles. */
    val inset = RoundedCornerShape(12.dp)

    /** Buttons. */
    val button = RoundedCornerShape(14.dp)

    /** Small pill-ish elements: progress track ends, status dots. */
    val badge = RoundedCornerShape(6.dp)
}
