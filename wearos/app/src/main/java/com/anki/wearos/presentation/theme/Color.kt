package com.anki.wearos.presentation.theme

import androidx.compose.ui.graphics.Color
import androidx.wear.compose.material.Colors

/** The restrained palette (WATCH_DESING.md): mostly monochrome — near-black surfaces, near-white
 * text, neutral grays — with a single deep-purple accent used sparingly for the one action or
 * state that deserves attention. Pure black/white is avoided in favour of very slightly softened
 * values, which read as calmer and more premium (Linear / Nothing OS) without any gradient, shadow
 * or effect. Dark-first: watches are worn in all light and OLED black costs no battery. */

// Near-black, not #000000 — a hair of warmth reads softer than a void.
private val Ink = Color(0xFF14213D)
private val Surface = Color(0xFF1C2C4D) // cards: elevation by colour, never by shadow
private val OnInk = Color(0xFFF4EDE0) // primary text
private val Muted = Color(0xFFB3AFA6) // secondary text / metadata

// The one accent. Deep, legible violet — attention, never decoration.
private val Purple = Color(0xFFFF6B5B)
private val PurpleDeep = Color(0xFFE5503F)
private val OnPurple = Color(0xFF14213D)

private val Danger = Color(0xFFF0606A)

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
    val surfaceRaised = Color(0xFF25365A)

    /** The pressed-state wash: purple at low alpha, so feedback is felt, not announced. */
    val pressedTint = Purple.copy(alpha = 0.12f)

    /** Soft violet — the secondary accent. Used where purple would be too loud but neutral would
     * lose the identity: the filled part of a progress track, a selected badge. */
    val violetSoft = Color(0xFFFFA99F)

    /** The unfilled part of a progress track. Visible against the card, quiet against the eye. */
    val track = Color(0xFF2F4068)

    /** Completion — "done for today", a learned concept. Same value as the phone app's, so the two
     * palettes stay identical; it was missing here until the streak needed it. */
    val success = Color(0xFF6FCF8B)

    /** Skeleton placeholder blocks while content loads. Between surface and track: present enough
     * to show the shape of what's coming, quiet enough not to read as content. */
    val skeleton = Color(0xFF22324F)

    /** The fill of every non-primary button.
     *
     * Deliberately much lighter than the card surface. Buttons used to share `Surface` (#1C2C4D),
     * which is 1.10:1 against the screen — a button you could barely locate. This is 1.56:1
     * against the screen, so it reads as a solid, tappable object on a wrist in daylight, while
     * white text on it is 11.5:1, well past the 7:1 enhanced-contrast bar. */
    val buttonSurface = Color(0xFF2F4270)

    /** A hairline around secondary buttons, so their edge holds even when the screen is dimmed
     * or viewed at an angle — the two conditions a watch is actually read in. */
    val buttonBorder = Color(0xFF4A5D86)

    /** Button label colour. Pure-ish white rather than OnInk's softened tone: a label is read in
     * a glance, not studied, so it gets the maximum contrast the palette offers. */
    val buttonText = Color(0xFFFFFFFF)
}

/**
 * The game layer's colours — identical hex to the phone's GamePalette and the web dashboard.
 * Colour here means EARNED: the flame is grey until there is a streak.
 */
object GamePalette {
    val flameOut = Color(0xFF3A4B70)
    val flameOutCore = Color(0xFF2F4068)
    val ember = Color(0xFFFF8A3D)
    val emberCore = Color(0xFFFFD29A)
    val blaze = Color(0xFFFF6B5B)
    val blazeCore = Color(0xFFD6CFFD)
    val gold = Color(0xFFF2C14E)
    val goldCore = Color(0xFFFFF1C4)
    val legend = Color(0xFF5EE6C4)
    val legendCore = Color(0xFFD9FFF4)

    val bronze = Color(0xFFD08C5B)
    val silver = Color(0xFFC9CCD6)

    /** Studied days in the week strip, by how much was studied. Coral darkened, not faded: coral at
     * low opacity over navy turns a muddy mauve, while a darker coral stays recognisably coral. */
    val studiedLight = Color(0xFF993F37)
    val studiedMid = Color(0xFFCC5649)
    val studiedFull = Color(0xFFFF6B5B)

    fun flame(tier: String): Pair<Color, Color> = when (tier) {
        "ember" -> ember to emberCore
        "blaze" -> blaze to blazeCore
        "gold" -> gold to goldCore
        "legend" -> legend to legendCore
        else -> flameOut to flameOutCore
    }

    fun medal(tier: String): Color = when (tier) {
        "gold" -> gold
        "silver" -> silver
        else -> bronze
    }
}

/** Wear Material colour roles wired to the palette. `primary` = the purple accent, so any
 * `ChipDefaults.primaryChipColors()` (the single primary action per screen) picks it up
 * automatically.
 *
 * Every role below must have a DISTINCT colour value. Wear's `contentColorFor(background)` picks a
 * text colour by matching the background against these roles by value, in a fixed order, and
 * `secondaryVariant` is checked before `surface`. This file used to give both the same value, so a
 * surface-coloured button asked for its text colour, matched `secondaryVariant` first, and got
 * `onSecondary` — near-black. Secondary button labels rendered at 1.10:1 contrast: present, and
 * effectively invisible. Buttons now set their colours explicitly (see AnkiChips) rather than
 * relying on this lookup, and the collision is removed so nothing else can fall into it. */
val AnkiColors = Colors(
    primary = Purple,
    primaryVariant = PurpleDeep,
    secondary = AnkiPalette.violetSoft,
    secondaryVariant = PurpleDeep,  // must not equal `surface` — see the note above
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
