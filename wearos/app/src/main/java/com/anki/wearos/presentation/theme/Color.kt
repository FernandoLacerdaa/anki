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

/** Tokens the Material `Colors` roles can't express, kept here so no screen invents a colour.
 *
 * Elevation is expressed as a *step of surface colour*, never a shadow: on an OLED watch a shadow
 * is both a rendering cost and a visual lie (there is no light source), whereas a lighter surface
 * reads as "nearer" for free. Two steps are enough for the whole app — a card, and something
 * inset inside a card (a formula). A third step would be decoration, not information. */
object AnkiPalette {
    /** Base card surface — one step above the background. */
    val surface = Surface

    /** A second step, for content nested inside a card (display equations, badges). */
    val surfaceRaised = Color(0xFF1F1F24)

    /** The pressed-state wash: purple at low alpha, so feedback is felt, not announced. */
    val pressedTint = Purple.copy(alpha = 0.12f)

    /** Soft violet — the secondary accent. Used where purple would be too loud but neutral would
     * lose the identity: the filled part of a progress track, a selected badge. */
    val violetSoft = Color(0xFFB9AEF9)

    /** The unfilled part of a progress track. Visible against the card, quiet against the eye. */
    val track = Color(0xFF2C2C33)

    /** Skeleton placeholder blocks while content loads. Between surface and track: present enough
     * to show the shape of what's coming, quiet enough not to read as content. */
    val skeleton = Color(0xFF232329)
}

/** Wear Material colour roles wired to the palette. `primary` = the purple accent, so any
 * `ChipDefaults.primaryChipColors()` (the single primary action per screen) picks it up
 * automatically; `surface` drives the muted secondary chips and cards. */
val AnkiColors = Colors(
    primary = Purple,
    primaryVariant = PurpleDeep,
    secondary = AnkiPalette.violetSoft,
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
