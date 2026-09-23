package com.anki.companion.presentation.navigation

import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Scaffold
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import com.anki.companion.presentation.dashboard.DashboardScreen
import com.anki.companion.presentation.history.HistoryScreen
import com.anki.companion.presentation.upload.UploadScreen

private data class Tab(val route: String, val label: String)

private val TABS = listOf(
    Tab("upload", "Upload"),
    Tab("history", "History"),
    Tab("dashboard", "Dashboard"),
)

/** `sharedUris` are documents handed in by another app through the share sheet. They are passed
 * down rather than read from a global: the upload screen is the only thing that can act on them,
 * and routing them through navigation keeps "where did this document come from" explicit. */
@Composable
fun AnkiNavHost(
    sharedUris: List<android.net.Uri> = emptyList(),
    shareKey: String? = null,
    navController: NavHostController = rememberNavController(),
) {
    Scaffold(
        bottomBar = {
            val backStackEntry by navController.currentBackStackEntryAsState()
            val currentRoute = backStackEntry?.destination?.route
            NavigationBar {
                TABS.forEach { tab ->
                    NavigationBarItem(
                        selected = currentRoute == tab.route,
                        onClick = { navController.navigate(tab.route) { launchSingleTop = true } },
                        label = { Text(tab.label) },
                        icon = {},
                    )
                }
            }
        },
    ) { padding ->
        NavHost(navController = navController, startDestination = "upload", modifier = Modifier.padding(padding)) {
            composable("upload") {
                UploadScreen(
                    sharedUris = sharedUris,
                    shareKey = shareKey,
                    onUploaded = { navController.navigate("history") },
                )
            }
            composable("history") { HistoryScreen() }
            composable("dashboard") { DashboardScreen() }
        }
    }
}
