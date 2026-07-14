package com.anki.companion.presentation.navigation

import androidx.compose.material3.Scaffold
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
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

@Composable
fun AnkiNavHost(navController: NavHostController = rememberNavController()) {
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
        NavHost(navController = navController, startDestination = "upload", modifier = androidx.compose.ui.Modifier.padding(padding)) {
            composable("upload") { UploadScreen(onUploaded = { navController.navigate("history") }) }
            composable("history") { HistoryScreen() }
            composable("dashboard") { DashboardScreen() }
        }
    }
}
