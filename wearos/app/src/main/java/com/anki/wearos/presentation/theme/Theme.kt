package com.anki.wearos.presentation.theme

import androidx.compose.runtime.Composable
import androidx.wear.compose.material.MaterialTheme

/** Wear OS Material theming — dark-first (matches the doc's "dark mode" requirement; watches
 * are worn in all lighting, and OLED battery savings favor dark by default). Large-font /
 * accessibility variants are a MaterialTheme typography override, left as a follow-up (see
 * wearos/README.md limitations) rather than faked here. */
@Composable
fun AnkiWearTheme(content: @Composable () -> Unit) {
    MaterialTheme(content = content)
}
