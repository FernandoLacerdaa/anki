package com.anki.wearos.presentation.components

import androidx.compose.foundation.focusable
import androidx.compose.foundation.gestures.scrollBy
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.input.rotary.onRotaryScrollEvent
import androidx.wear.compose.foundation.lazy.ScalingLazyListState
import androidx.wear.compose.material.PositionIndicator
import androidx.wear.compose.material.Scaffold
import androidx.wear.compose.material.TimeText
import androidx.wear.compose.material.scrollAway
import kotlinx.coroutines.launch

/**
 * Every screen's frame: the time along the top, and a scroll indicator along the right edge.
 *
 * Both were missing, and both are what makes a Wear OS app feel native rather than like a phone
 * screen shrunk onto a wrist. The time is the one thing a watch must never hide — an app that covers
 * it has taken the watch away from its owner. The curved position indicator is the only way to tell,
 * on a round screen with no visible scrollbar, how much of a lesson is left.
 *
 * The time scrolls away as the student reads, so it never sits on top of the lesson, and returns at
 * the top of the list. No vignette: an earlier brief (WATCH_DESING.md) ruled out visual effects, and
 * this frame is about function, not decoration.
 *
 * `listState` is null for screens that don't scroll (a message, an error): they still get the time.
 * `showPositionIndicator = false` is for a screen whose edge already carries meaning — the streak
 * page's goal ring runs along the bezel, and the indicator would be drawn on top of it.
 * `timeAnchorItem` is the item whose resting position counts as "the top": a list that opens centred
 * on a later item must say so, or the time treats the opening position as scrolled and hides itself.
 */
@Composable
fun AnkiScaffold(
    listState: ScalingLazyListState?,
    showPositionIndicator: Boolean = true,
    timeAnchorItem: Int = 1,
    content: @Composable () -> Unit,
) {
    Scaffold(
        timeText = {
            TimeText(modifier = if (listState != null) Modifier.scrollAway(listState, itemIndex = timeAnchorItem) else Modifier)
        },
        positionIndicator = {
            if (listState != null && showPositionIndicator) PositionIndicator(scalingLazyListState = listState)
        },
    ) {
        content()
    }
}

/**
 * Scroll a list with the watch's bezel or crown.
 *
 * On a Galaxy Watch the bezel is the primary way to scroll — dragging a finger across a 1.2" screen
 * covers the very text being read. Rotary events go to whatever has focus, so the list must hold it;
 * `active` lets a screen that shares the display with another (the two pages of the home pager)
 * claim focus only while it is the one on screen. Without that, the off-screen page could hold focus
 * and the bezel would scroll a list nobody can see.
 */
@Composable
fun Modifier.rotaryScroll(listState: ScalingLazyListState, active: Boolean = true): Modifier {
    val focusRequester = remember { FocusRequester() }
    val scope = rememberCoroutineScope()
    LaunchedEffect(active) {
        // requestFocus throws if the node isn't attached yet (first frame); a later recomposition
        // with active = true retries, so a missed first attempt is harmless.
        if (active) runCatching { focusRequester.requestFocus() }
    }
    return this
        .onRotaryScrollEvent { event ->
            scope.launch { listState.scrollBy(event.verticalScrollPixels) }
            true
        }
        .focusRequester(focusRequester)
        .focusable()
}
