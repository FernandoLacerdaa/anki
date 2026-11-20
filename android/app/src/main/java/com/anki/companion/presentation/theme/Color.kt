package com.anki.companion.presentation.theme

import androidx.compose.material3.darkColorScheme
import androidx.compose.ui.graphics.Color

/**
 * One product, two devices.
 *
 * Every value below is the same hex as `wearos/…/theme/Color.kt`. That is the point: a student who
 * uploads on the phone and studies on the watch should not experience two apps that happen to share
 * a backend. The identity is carried by exact colour, not by "roughly the same dark theme".
 *
 * Deliberately dark-first and near-monochrome — near-black surfaces, near-white text, neutral
 * greys — with a single deep-violet accent spent only on the one action or state that deserves
 * attention. Pure black and pure white are both avoided; the slightly softened values read calmer
 * and more considered, with no gradient, shadow or effect anywhere.
 *
 * MAINTENANCE: these constants are duplicated rather than shared because `android/` and `wearos/`
 * are separate Gradle builds with different Material libraries (Material 3 vs Wear Material), so
 * there is no module either can depend on today. If they ever drift, the fix is a shared `:design`
 * module in one Gradle project, not a bigger comment.
 */

/** Near-black, not #000000, with a faint cool cast: the greys share a temperature with the violet
 * accent instead of sitting beside it as unrelated neutral grey. */
internal val Ink = Color(0xFF0B0B10)

/** Cards. Elevation is expressed as a step of surface colour, never a shadow: there is no light
 * source in this design, and a step of colour costs nothing to render. */
internal val Surface = Color(0xFF16161D)

/** A second step, for something nested inside a card. Two steps is the whole scale — a third
 * would be decoration rather than information. */
internal val SurfaceRaised = Color(0xFF1F1F28)

internal val OnInk = Color(0xFFF4F4F8)
internal val Muted = Color(0xFFA3A2B3)

/** The one accent. Deep, legible violet — attention, never decoration. */
internal val Purple = Color(0xFF8B7CF6)
internal val PurpleDeep = Color(0xFF6C5CE0)

/** Soft violet, for where purple would shout but neutral would lose the identity: a progress
 * fill, a secondary emphasis. */
internal val VioletSoft = Color(0xFFB9AEF9)

internal val Danger = Color(0xFFF0717A)
internal val Success = Color(0xFF6FCF8B)

/** Tokens Material 3's roles can't express, kept here so no screen invents a colour. */
object AnkiPalette {
    val surface = Surface
    val surfaceRaised = SurfaceRaised
    val violetSoft = VioletSoft
    val success = Success

    /** The unfilled part of a progress track: visible against a card, quiet against the eye. */
    val track = Color(0xFF2A2A35)

    /** Placeholder blocks while content loads. Between surface and track — enough to show the
     * shape of what's coming, not enough to read as content. */
    val skeleton = Color(0xFF202029)

    /** Hairline separators. Used sparingly; spacing separates better than lines do. */
    val divider = Color(0x14FFFFFF)

    /** A border that suggests an edge without drawing one. At this alpha it reads as a change in
     * material rather than as a line, which is what keeps a bordered card from looking like a
     * table cell. */
    val hairline = Color(0x1AFFFFFF)

    /** The accent at low alpha — for a tint behind something selected, where the full violet
     * would shout. */
    val accentWash = Color(0x1F8B7CF6)
}

/**
 * The game layer's colours — the one place this palette goes beyond violet.
 *
 * Colour here means EARNED: the flame is grey until there is a streak, a medal is grey until it is
 * won. Each flame tier is a distinct hue (not a shade of one) so a 30-day streak is recognisable at a
 * glance as a different thing from a 7-day one. Same hex values as the watch and the web dashboard.
 */
object GamePalette {
    val flameOut = Color(0xFF383845)
    val flameOutCore = Color(0xFF2A2A35)
    val ember = Color(0xFFFF8A3D)
    val emberCore = Color(0xFFFFD29A)
    val blaze = Purple
    val blazeCore = Color(0xFFD6CFFD)
    val gold = Color(0xFFF2C14E)
    val goldCore = Color(0xFFFFF1C4)
    val legend = Color(0xFF5EE6C4)
    val legendCore = Color(0xFFD9FFF4)

    val bronze = Color(0xFFD08C5B)
    val silver = Color(0xFFC9CCD6)

    /** Studied days in the week strip, by how much was studied. Solid steps of violet rather than
     * violet at low opacity, which goes grey and muddy over the dark ground. */
    val studiedLight = Color(0xFF3B3470)
    val studiedMid = Color(0xFF5A4CB0)
    val studiedFull = Color(0xFF8B7CF6)

    /** (outer, core) for a server flame tier. */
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

/**
 * Material 3 roles wired to the palette.
 *
 * Only a dark scheme exists. This is a deliberate single-look design rather than an oversight: the
 * watch is OLED-dark by necessity, and a phone app that flips to a light theme while its watch
 * counterpart stays dark would break the one-product feeling this file exists to create.
 */
val AnkiDarkColors = darkColorScheme(
    primary = Purple,
    onPrimary = Ink,
    primaryContainer = PurpleDeep,
    onPrimaryContainer = OnInk,
    secondary = VioletSoft,
    onSecondary = Ink,
    background = Ink,
    onBackground = OnInk,
    surface = Surface,
    onSurface = OnInk,
    surfaceVariant = SurfaceRaised,
    onSurfaceVariant = Muted,
    outline = Muted,
    outlineVariant = AnkiPalette.divider,
    error = Danger,
    onError = Ink,
)
