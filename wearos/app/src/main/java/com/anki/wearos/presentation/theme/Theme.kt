package com.anki.wearos.presentation.theme

import androidx.compose.runtime.Composable
import androidx.wear.compose.material.MaterialTheme

/** Wear OS Material theming — dark-first, monochrome-with-purple-accent (WATCH_DESING.md). The
 * visual identity lives entirely in `AnkiColors` and `AnkiTypography`, so every screen inherits a
 * consistent, restrained look from one place rather than styling colours ad hoc. Purely a theme
 * wrapper: no state, no cost beyond the CompositionLocals Material already provides. */
@Composable
fun AnkiWearTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colors = AnkiColors,
        typography = AnkiTypography,
        content = content,
    )
}
