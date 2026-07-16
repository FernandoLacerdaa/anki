package com.anki.wearos.presentation.theme

import androidx.compose.ui.graphics.Color
import androidx.wear.compose.material.Colors

/** The restrained palette (WATCH_DESING.md): mostly monochrome — near-black surfaces, near-white
 * text, neutral grays — with a single deep-purple accent used sparingly for the one action or
 * state that deserves attention. Pure black/white is avoided in favour of very slightly softened
 * values, which read as calmer and more premium (Linear / Nothing OS) without any gradient, shadow
 * or effect. Dark-first: watches are worn in all light and OLED black costs no battery. */

// Near-black, not #000000 — a hair of warmth reads softer than a void.
private val Ink = Color(0xFF0A0A0B)
private val Surface = Color(0xFF161619) // cards: elevation by colour, never by shadow
private val OnInk = Color(0xFFF4F4F6) // primary text
private val Muted = Color(0xFF9A9AA2) // secondary text / metadata

// The one accent. Deep, legible violet — attention, never decoration.
private val Purple = Color(0xFF8B7CF6)
private val PurpleDeep = Color(0xFF6C5CE0)
private val OnPurple = Color(0xFF0A0A0B)

private val Danger = Color(0xFFE06C75)

/** Wear Material colour roles wired to the palette. `primary` = the purple accent, so any
 * `ChipDefaults.primaryChipColors()` (the single primary action per screen) picks it up
 * automatically; `surface` drives the muted secondary chips and cards. */
val AnkiColors = Colors(
    primary = Purple,
    primaryVariant = PurpleDeep,
    secondary = Muted,
    secondaryVariant = Surface,
    background = Ink,
    surface = Surface,
    error = Danger,
    onPrimary = OnPurple,
    onSecondary = Ink,
    onBackground = OnInk,
    onSurface = OnInk,
    onSurfaceVariant = Muted,
    onError = OnInk,
)
