package com.anki.companion.presentation.navigation

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.selection.selectable
import androidx.compose.material3.Scaffold
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.dp
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.NavType
import androidx.navigation.navArgument
import com.anki.companion.presentation.account.AccountScreen
import com.anki.companion.presentation.library.LibraryScreen
import com.anki.companion.presentation.progress.ProgressScreen
import com.anki.companion.presentation.theme.AnkiPalette
import com.anki.companion.presentation.theme.AnkiShapes
import com.anki.companion.presentation.theme.AnkiSpacing

private data class Tab(val route: String, val label: String)

/**
 * Three tabs. There was once an "Add" tab, which was the only place documents could be uploaded —
 * one tap away from where they actually live. Adding now happens inside the Library, at the level
 * the document belongs to. Account holds what isn't studying: the allowance, the watch, sign-out.
 */
private val TABS = listOf(
    Tab(Routes.LIBRARY, "Library"),
    Tab(Routes.PROGRESS, "Progress"),
    Tab(Routes.ACCOUNT, "Account"),
)

private object Routes {
    const val LIBRARY = "library"
    const val FOLDER = "folder/{folderId}"
    const val PROGRESS = "progress"
    const val SUBJECT = "progress/{studySpaceId}"
    const val ACCOUNT = "account"

    fun folder(id: String) = "folder/${android.net.Uri.encode(id)}"
    fun subject(id: String) = "progress/${android.net.Uri.encode(id)}"
}

/** Shared documents are no longer routed through here — MainActivity hands them straight to the
 * UploadCoordinator, so a share is processed whichever screen is showing. */
@Composable
fun AnkiNavHost(navController: NavHostController = rememberNavController()) {
    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        bottomBar = {
            val backStackEntry by navController.currentBackStackEntryAsState()
            val currentRoute = backStackEntry?.destination?.route
            AnkiTabBar(
                currentRoute = when (currentRoute) {
                    Routes.FOLDER -> Routes.LIBRARY
                    Routes.SUBJECT -> Routes.PROGRESS
                    else -> currentRoute
                },
                onSelect = { route ->
                    navController.navigate(route) {
                        // Tapping a tab always lands on its root — tapping Library from inside a
                        // folder goes to the top of the library, not back into the folder.
                        popUpTo(Routes.LIBRARY) { inclusive = route == Routes.LIBRARY }
                        launchSingleTop = true
                    }
                },
            )
        },
    ) { padding ->
        NavHost(
            navController = navController,
            startDestination = Routes.LIBRARY,
            modifier = Modifier.padding(padding),
        ) {
            composable(Routes.LIBRARY) {
                LibraryScreen(
                    onOpenFolder = { id -> navController.navigate(Routes.folder(id)) },
                    onBack = { navController.popBackStack() },
                )
            }
            composable(
                Routes.FOLDER,
                arguments = listOf(navArgument("folderId") { type = NavType.StringType }),
            ) {
                // The same screen, scoped to one folder: LibraryViewModel reads `folderId` from the
                // back-stack entry, and uploads started here land in this folder.
                LibraryScreen(
                    onOpenFolder = {},  // folders don't nest
                    onBack = { navController.popBackStack() },
                )
            }
            composable(Routes.PROGRESS) {
                ProgressScreen(
                    onOpenSubject = { id -> navController.navigate(Routes.subject(id)) },
                    onBack = { navController.popBackStack() },
                )
            }
            composable(
                Routes.SUBJECT,
                arguments = listOf(navArgument("studySpaceId") { type = NavType.StringType }),
            ) {
                ProgressScreen(onOpenSubject = {}, onBack = { navController.popBackStack() })
            }
            composable(Routes.ACCOUNT) { AccountScreen() }
        }
    }
}

/**
 * The tab bar, built rather than inherited.
 *
 * Material's `NavigationBar` draws a filled pill behind the selected label and reserves space for
 * icons whether or not you supply them, which with text-only tabs looks like a component
 * someone forgot to finish. This is the same three targets with a different signal: a short accent
 * rule above the active label, and weight plus colour carrying the rest. Everything else is
 * negative space.
 *
 * The hairline along the top is the only line in the app — the bar needs to feel attached to the
 * screen's edge rather than floating on it.
 */
@Composable
private fun AnkiTabBar(currentRoute: String?, onSelect: (String) -> Unit) {
    Column(modifier = Modifier.fillMaxWidth().background(MaterialTheme.colorScheme.background)) {
        Box(modifier = Modifier.fillMaxWidth().height(1.dp).background(AnkiPalette.hairline))
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(top = AnkiSpacing.inner, bottom = AnkiSpacing.between)
                // Android 15+ draws apps under the system navigation bar; the bar's background
                // runs underneath it, while the tabs stay above it, clear of the gesture handle.
                .navigationBarsPadding(),
            horizontalArrangement = Arrangement.SpaceEvenly,
        ) {
            TABS.forEach { tab ->
                TabItem(
                    label = tab.label,
                    selected = currentRoute == tab.route,
                    onClick = { onSelect(tab.route) },
                )
            }
        }
    }
}

@Composable
private fun TabItem(label: String, selected: Boolean, onClick: () -> Unit) {
    // The colour crossfades; the rule appears. Animating the label's colour rather than sliding an
    // indicator keeps the whole thing to one cheap property animation — motion that confirms the
    // tap without ever being the reason a frame is late.
    val labelColor by animateColorAsState(
        targetValue = if (selected) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant,
        animationSpec = tween(140),
        label = "tabLabel",
    )
    val interactionSource = remember { MutableInteractionSource() }

    Column(
        horizontalAlignment = Alignment.CenterHorizontally,
        modifier = Modifier
            .selectable(
                selected = selected,
                interactionSource = interactionSource,
                indication = null,  // the rule and the colour ARE the indication; a ripple double-signals
                onClick = onClick,
            )
            .padding(horizontal = AnkiSpacing.sectionGap, vertical = AnkiSpacing.tight),
    ) {
        Box(
            modifier = Modifier
                .width(18.dp)
                .height(2.dp)
                .clip(AnkiShapes.badge)
                .background(if (selected) MaterialTheme.colorScheme.primary else androidx.compose.ui.graphics.Color.Transparent),
        )
        Spacer(Modifier.height(AnkiSpacing.inner))
        Text(label, style = MaterialTheme.typography.labelLarge, color = labelColor)
    }
}
