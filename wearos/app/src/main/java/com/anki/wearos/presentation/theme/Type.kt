package com.anki.wearos.presentation.theme

import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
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
