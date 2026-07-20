package com.anki.wearos.presentation.navigation

import android.net.Uri
import androidx.compose.runtime.Composable
import androidx.navigation.NavHostController
import androidx.navigation.NavType
import androidx.navigation.navArgument
import androidx.wear.compose.navigation.SwipeDismissableNavHost
import androidx.wear.compose.navigation.composable
import androidx.wear.compose.navigation.rememberSwipeDismissableNavController
import com.anki.wearos.presentation.content.ContentCardScreen
import com.anki.wearos.presentation.library.LibraryScreen
import com.anki.wearos.presentation.progress.ProgressScreen
import com.anki.wearos.presentation.settings.SettingsScreen

object Routes {
    const val LIBRARY = "library"
    const val CONTENT = "content/{notificationId}?space={space}"
    const val PROGRESS = "progress"
    const val SETTINGS = "settings"

    const val ARG_NOTIFICATION_ID = "notificationId"
    const val ARG_SPACE = "space"

    /** The study space's title rides along as a nav argument rather than coming from the API.
     * The student always enters a lesson *through* a space, so the library already knows the name
     * — asking the backend to repeat it on every notification would be a wider change for data the
     * client already has. Encoded because titles contain spaces and punctuation. */
    fun content(notificationId: String, spaceTitle: String) =
        "content/$notificationId?space=${Uri.encode(spaceTitle)}"
}

/** The watch opens into the Study Library, not a global feed. The student picks a space; the
 * backend returns what to teach next inside it (served from a precomputed pool, so the jump is
 * instant); ContentCardScreen renders it. Skip stays within the content screen; follow-ups
 * navigate onward carrying the same space title, so the header never goes blank mid-flow. */
@Composable
fun AnkiNavHost(navController: NavHostController = rememberSwipeDismissableNavController()) {
    SwipeDismissableNavHost(navController = navController, startDestination = Routes.LIBRARY) {
        composable(Routes.LIBRARY) {
            LibraryScreen(
                onOpenSpace = { notificationId, spaceTitle ->
                    navController.navigate(Routes.content(notificationId, spaceTitle))
                },
            )
        }
        composable(
            Routes.CONTENT,
            arguments = listOf(
                navArgument(Routes.ARG_NOTIFICATION_ID) { type = NavType.StringType },
                navArgument(Routes.ARG_SPACE) {
                    type = NavType.StringType
                    defaultValue = ""
                },
            ),
        ) { entry ->
            val spaceTitle = entry.arguments?.getString(Routes.ARG_SPACE).orEmpty()
            ContentCardScreen(
                onDone = { followUpId ->
                    if (followUpId != null) {
                        navController.navigate(Routes.content(followUpId, spaceTitle)) {
                            popUpTo(Routes.LIBRARY)
                        }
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
