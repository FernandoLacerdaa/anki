package com.anki.companion.presentation.theme

import androidx.compose.material3.Typography
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.sp

/**
 * Typography does the work that decoration would otherwise be asked to do.
 *
 * Same principle and same character as the watch's scale, re-pitched for a phone: a watch reads at
 * arm's length in a glance, a phone is read at conversational distance, so the sizes step up while
 * the weights, tracking and restraint stay identical. No bundled font — the system face is what
 * makes an app feel native on the device it is on, and an asset would cost startup time and memory
 * for no gain.
 *
 * Only the roles the app actually uses are defined; the rest keep Material 3 defaults.
 */
private val Sans = FontFamily.Default

val AnkiTypography = Typography(
    // Screen titles. The loudest thing on a screen, and still not loud.
    headlineSmall = TextStyle(
        fontFamily = Sans,
        fontWeight = FontWeight.SemiBold,
        fontSize = 23.sp,
        lineHeight = 29.sp,
        letterSpacing = (-0.2).sp,  // large text needs slightly tighter tracking to look set, not spaced
    ),
    // A card's subject: a document name, a Study Space title.
    titleMedium = TextStyle(
        fontFamily = Sans,
        fontWeight = FontWeight.Medium,
        fontSize = 16.sp,
        lineHeight = 21.sp,
        letterSpacing = 0.sp,
    ),
    // Body copy, and the one explanatory line under a title.
    bodyMedium = TextStyle(
        fontFamily = Sans,
        fontWeight = FontWeight.Normal,
        fontSize = 14.sp,
        lineHeight = 20.sp,
        letterSpacing = 0.1.sp,
    ),
    // Metadata: status, counts, timestamps. Quiet, wide-tracked, small.
    bodySmall = TextStyle(
        fontFamily = Sans,
        fontWeight = FontWeight.Normal,
        fontSize = 12.5.sp,
        lineHeight = 17.sp,
        letterSpacing = 0.3.sp,
    ),
    // The editorial eyebrow: section labels and the app mark. Wide tracking at a small size is
    // what makes a label read as typeset rather than as leftover text — it is the cheapest
    // typographic signal that someone made a decision here.
    labelSmall = TextStyle(
        fontFamily = Sans,
        fontWeight = FontWeight.Medium,
        fontSize = 11.sp,
        lineHeight = 14.sp,
        letterSpacing = 1.2.sp,
    ),
    // Buttons. Sentence case, never SHOUTING — the same rule the watch follows.
    labelLarge = TextStyle(
        fontFamily = Sans,
        fontWeight = FontWeight.Medium,
        fontSize = 14.5.sp,
        lineHeight = 18.sp,
        letterSpacing = 0.1.sp,
    ),
)
