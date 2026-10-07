package com.anki.wearos.presentation.home

import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.wear.compose.material.HorizontalPageIndicator
import androidx.wear.compose.material.PageIndicatorState
import com.anki.wearos.presentation.library.LibraryScreen
import com.anki.wearos.presentation.streak.StreakScreen
import com.anki.wearos.presentation.streak.StreakViewModel

private const val PAGE_COUNT = 2
private const val PAGE_STREAK = 1

/**
 * The watch's home: the library, and one swipe left, the streak.
 *
 * A horizontal pager is how Wear OS lays out sibling pages (watch faces, tiles, the system's own
 * apps), so swiping left to reach the streak needs no explanation. It cannot collide with going
 * back: swipe-RIGHT is the system's dismiss gesture, and this pager only exists on the start
 * destination, where there is nothing to dismiss to. Inside a folder or a lesson the pager is gone
 * and swiping right still means back, exactly as everywhere else on the watch.
 *
 * The page dots are the only signal the second page exists — without them it would be a hidden
 * feature that most people never find.
 */
@OptIn(ExperimentalFoundationApi::class)
@Composable
fun HomePager(
    onOpenSpace: (notificationId: String, spaceTitle: String, spaceId: String) -> Unit,
    onOpenFolder: (folderId: String) -> Unit,
) {
    val pagerState = rememberPagerState(pageCount = { PAGE_COUNT })
    // Scoped to this destination rather than to the page, so it survives swiping back and forth
    // instead of reloading from scratch on every visit.
    val streakViewModel: StreakViewModel = hiltViewModel()

    // Refresh whenever the streak page comes into view: study a lesson, return, swipe over, and
    // today should already read as done.
    LaunchedEffect(pagerState.currentPage) {
        if (pagerState.currentPage == PAGE_STREAK) streakViewModel.refresh()
    }

    Box(modifier = Modifier.fillMaxSize()) {
        HorizontalPager(state = pagerState, modifier = Modifier.fillMaxSize()) { page ->
            // Only the page on screen holds the bezel's focus. Both pages are composed at once, and
            // without this the hidden one could win focus and the bezel would scroll a list nobody
            // can see.
            when (page) {
                0 -> LibraryScreen(
                    onOpenSpace = onOpenSpace,
                    onOpenFolder = onOpenFolder,
                    active = pagerState.currentPage == 0,
                )
                else -> StreakScreen(viewModel = streakViewModel, active = pagerState.currentPage == PAGE_STREAK)
            }
        }

        val indicatorState = remember(pagerState) {
            object : PageIndicatorState {
                override val pageOffset: Float get() = pagerState.currentPageOffsetFraction
                override val selectedPage: Int get() = pagerState.currentPage
                override val pageCount: Int get() = PAGE_COUNT
            }
        }
        HorizontalPageIndicator(
            pageIndicatorState = indicatorState,
            modifier = Modifier.align(Alignment.BottomCenter).padding(bottom = 6.dp),
        )
    }
}
