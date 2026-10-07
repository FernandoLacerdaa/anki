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
import com.anki.wearos.presentation.home.HomePager
import com.anki.wearos.presentation.library.LibraryScreen

object Routes {
    const val LIBRARY = "library"
    const val FOLDER = "folder/{folderId}"
    const val CONTENT = "content/{notificationId}?space={space}&spaceId={spaceId}"

    const val ARG_NOTIFICATION_ID = "notificationId"
    const val ARG_SPACE = "space"
    const val ARG_SPACE_ID = "spaceId"

    /** The study space's title rides along as a nav argument rather than coming from the API.
     * The student always enters a lesson *through* a space, so the library already knows the name
     * — asking the backend to repeat it on every notification would be a wider change for data the
     * client already has. Encoded because titles contain spaces and punctuation. */
    fun folder(folderId: String) = "folder/${Uri.encode(folderId)}"

    fun content(notificationId: String, spaceTitle: String, spaceId: String) =
        "content/$notificationId?space=${Uri.encode(spaceTitle)}&spaceId=${Uri.encode(spaceId)}"
}

/** The watch opens into the Study Library — a list of independent subjects (NEW_STRUCTURE.MD §20).
 *
 * There are exactly two destinations, and both are inside one Study Space. The Progress and
 * Settings routes are gone: Progress rendered account-wide totals from `/dashboard/summary`, which
 * is the cross-subject view this architecture removes, and neither route was reachable from any
 * screen — dead UI describing an architecture that no longer exists. The student picks a space; the
 * backend returns what to teach next inside it (served from a precomputed pool, so the jump is
 * instant); ContentCardScreen renders it. Skip stays within the content screen; follow-ups
 * navigate onward carrying the same space title, so the header never goes blank mid-flow. */
@Composable
fun AnkiNavHost(navController: NavHostController = rememberSwipeDismissableNavController()) {
    SwipeDismissableNavHost(navController = navController, startDestination = Routes.LIBRARY) {
        // Home is a pager: the library, and one swipe left, the study streak.
        composable(Routes.LIBRARY) {
            HomePager(
                onOpenSpace = { notificationId, spaceTitle, spaceId ->
                    navController.navigate(Routes.content(notificationId, spaceTitle, spaceId))
                },
                onOpenFolder = { folderId -> navController.navigate(Routes.folder(folderId)) },
            )
        }
        // A folder is the library screen scoped to one shelf: LibraryViewModel reads `folderId`
        // from this back-stack entry. Swipe-to-dismiss returns to the top level, as the rest of
        // Wear OS does — no back button needed.
        composable(
            Routes.FOLDER,
            arguments = listOf(navArgument("folderId") { type = NavType.StringType }),
        ) {
            LibraryScreen(
                onOpenSpace = { notificationId, spaceTitle, spaceId ->
                    navController.navigate(Routes.content(notificationId, spaceTitle, spaceId))
                },
                onOpenFolder = {},  // folders don't nest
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
                // Carried so the lesson screen can offer "Continue" — asking the backend for the
                // next opportunity in the SAME space, rather than sending the student back to the
                // library to tap it again. Optional: a lesson reached without a known space simply
                // doesn't show the action.
                navArgument(Routes.ARG_SPACE_ID) {
                    type = NavType.StringType
                    defaultValue = ""
                },
            ),
        ) { entry ->
            val spaceTitle = entry.arguments?.getString(Routes.ARG_SPACE).orEmpty()
            val spaceId = entry.arguments?.getString(Routes.ARG_SPACE_ID).orEmpty()
            ContentCardScreen(
                onDone = { followUpId ->
                    // Back to where the lesson was opened from, not to the top of the library. Both
                    // branches used to target Routes.LIBRARY, which was right while the library was
                    // flat — but a lesson opened inside a folder would then finish by dumping the
                    // student at the top level, and they'd have to find their folder again.
                    if (followUpId != null) {
                        // Replace THIS lesson with the follow-up, keeping the folder beneath it.
                        navController.navigate(Routes.content(followUpId, spaceTitle, spaceId)) {
                            popUpTo(Routes.CONTENT) { inclusive = true }
                        }
                    } else {
                        navController.popBackStack()
                    }
                },
            )
        }
    }
}
