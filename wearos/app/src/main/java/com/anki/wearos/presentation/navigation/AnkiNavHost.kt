package com.anki.wearos.presentation.navigation

import androidx.compose.runtime.Composable
import androidx.navigation.NavHostController
import androidx.wear.compose.navigation.SwipeDismissableNavHost
import androidx.wear.compose.navigation.composable
import androidx.wear.compose.navigation.rememberSwipeDismissableNavController
import com.anki.wearos.presentation.content.ContentCardScreen
import com.anki.wearos.presentation.home.HomeScreen
import com.anki.wearos.presentation.progress.ProgressScreen
import com.anki.wearos.presentation.settings.SettingsScreen

private object Routes {
    const val HOME = "home"
    const val CONTENT = "content/{notificationId}"
    const val PROGRESS = "progress"
    const val SETTINGS = "settings"

    fun content(notificationId: String) = "content/$notificationId"
}

@Composable
fun AnkiNavHost(navController: NavHostController = rememberSwipeDismissableNavController()) {
    SwipeDismissableNavHost(navController = navController, startDestination = Routes.HOME) {
        composable(Routes.HOME) {
            HomeScreen(onNotificationReady = { id -> navController.navigate(Routes.content(id)) })
        }
        composable(Routes.CONTENT) {
            ContentCardScreen(
                onDone = { followUpId ->
                    if (followUpId != null) {
                        navController.navigate(Routes.content(followUpId)) { popUpTo(Routes.HOME) }
                    } else {
                        navController.popBackStack(Routes.HOME, inclusive = false)
                    }
                },
            )
        }
        composable(Routes.PROGRESS) { ProgressScreen() }
        composable(Routes.SETTINGS) { SettingsScreen() }
    }
}
