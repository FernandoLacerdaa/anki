package com.anki.companion.presentation.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable

/**
 * The phone app's theme — the same visual identity as the watch, from one place.
 *
 * Deliberately NOT following the system light/dark setting, and deliberately not using Material You
 * dynamic colour. Both would be the conventional choice for a standalone phone app, and both would
 * undo the point of this file: the identity is the near-black surface and the one violet accent,
 * shared with the watch. Letting the wallpaper recolour the phone app would make the pair look
 * unrelated on half of all devices.
 */
@Composable
fun AnkiCompanionTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = AnkiDarkColors,
        typography = AnkiTypography,
        content = content,
    )
}
