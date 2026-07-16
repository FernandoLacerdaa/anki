package com.anki.wearos.presentation.navigation

import androidx.compose.runtime.Composable
import androidx.navigation.NavHostController
import androidx.wear.compose.navigation.SwipeDismissableNavHost
import androidx.wear.compose.navigation.composable
import androidx.wear.compose.navigation.rememberSwipeDismissableNavController
import com.anki.wearos.presentation.content.ContentCardScreen
import com.anki.wearos.presentation.library.LibraryScreen
import com.anki.wearos.presentation.progress.ProgressScreen
import com.anki.wearos.presentation.settings.SettingsScreen

private object Routes {
    const val LIBRARY = "library"
    const val CONTENT = "content/{notificationId}"
    const val PROGRESS = "progress"
    const val SETTINGS = "settings"

    fun content(notificationId: String) = "content/$notificationId"
}

/** The watch opens into the Study Library (IMPROVEMENTS.md), not a single global feed. The
 * student picks a Study Space; the backend returns what to teach next inside it (served from a
 * precomputed pool, so the jump is instant); that notification is rendered by ContentCardScreen.
 * Skip and follow-ups stay within the content flow and pop back to the library when done. */
@Composable
fun AnkiNavHost(navController: NavHostController = rememberSwipeDismissableNavController()) {
    SwipeDismissableNavHost(navController = navController, startDestination = Routes.LIBRARY) {
        composable(Routes.LIBRARY) {
            LibraryScreen(onOpenSpace = { notificationId -> navController.navigate(Routes.content(notificationId)) })
        }
        composable(Routes.CONTENT) {
            ContentCardScreen(
                onDone = { followUpId ->
                    if (followUpId != null) {
                        navController.navigate(Routes.content(followUpId)) { popUpTo(Routes.LIBRARY) }
                    } else {
                        navController.popBackStack(Routes.LIBRARY, inclusive = false)
                    }
                },
            )
        }
        composable(Routes.PROGRESS) { ProgressScreen() }
        composable(Routes.SETTINGS) { SettingsScreen() }
    }
}
