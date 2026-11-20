package com.anki.companion

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.enableEdgeToEdge
import androidx.activity.compose.setContent
import androidx.compose.animation.Crossfade
import androidx.compose.runtime.LaunchedEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.compose.runtime.getValue
import com.anki.companion.data.auth.SessionState
import com.anki.companion.data.auth.SessionStore
import com.anki.companion.data.upload.UploadCoordinator
import com.anki.companion.presentation.auth.SignInScreen
import com.anki.companion.presentation.navigation.AnkiNavHost
import com.anki.companion.presentation.theme.AnkiCompanionTheme
import com.anki.companion.presentation.upload.SharedDocuments
import dagger.hilt.android.AndroidEntryPoint
import javax.inject.Inject

@AndroidEntryPoint
class MainActivity : ComponentActivity() {

    @Inject lateinit var uploads: UploadCoordinator
    @Inject lateinit var session: SessionStore

    /** Documents shared to the app while signed out, held until there is an account to put them in.
     * Survives rotation; a share is rare enough that losing it to process death is acceptable. */
    private var heldShares: List<Uri> = emptyList()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Edge to edge is mandatory from Android 15 for apps targeting it; opting in explicitly
        // makes the system bars transparent with light icons on every version, so the near-black
        // ground runs to the screen edges and screens pad themselves with window insets.
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.dark(android.graphics.Color.TRANSPARENT),
            navigationBarStyle = SystemBarStyle.dark(android.graphics.Color.TRANSPARENT),
        )

        // Only on a genuine fresh launch. `savedInstanceState` is non-null whenever this Activity
        // is being *recreated* — a rotation, or Android restoring the app after killing it in the
        // background — and in every one of those cases the share it was launched with has already
        // been handled. This replaced a key built from the Intent's identity hash, which changes
        // after process death and so would have uploaded the same PDF a second time.
        if (savedInstanceState == null) handleShare(intent)

        setContent {
            AnkiCompanionTheme {
                val state by session.state.collectAsStateWithLifecycle()
                // Signed out is a whole-app state, not a screen in the graph: the library and the
                // tabs simply don't exist without an account. A 401 anywhere clears the session
                // (AuthInterceptor), which lands here.
                Crossfade(targetState = state is SessionState.SignedIn, label = "session") { signedIn ->
                    if (signedIn) {
                        LaunchedEffect(Unit) { flushHeldShares() }
                        AnkiNavHost()
                    } else {
                        SignInScreen()
                    }
                }
            }
        }
    }

    /** A share while the app is already open. Always a new request, never a replay. */
    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        handleShare(intent)
    }

    /**
     * Shared documents go straight to the coordinator, from here — not from a screen.
     *
     * Handling them inside the Library screen meant a share arriving while the student was inside a
     * folder went unprocessed: Compose only runs the destination on screen, so the top-level
     * library wasn't there to receive it until they navigated back. The Activity is always alive,
     * and the coordinator outlives every screen, so a share is acted on the moment it arrives
     * wherever the student happens to be. It lands unfiled and appears at the top of the library.
     */
    private fun handleShare(intent: Intent?) {
        val uris = SharedDocuments.from(intent)
        if (uris.isEmpty()) return
        if (session.state.value is SessionState.SignedIn) {
            uploads.upload(uris, folderId = null)
        } else {
            heldShares = heldShares + uris
        }
    }

    private fun flushHeldShares() {
        if (heldShares.isEmpty()) return
        uploads.upload(heldShares, folderId = null)
        heldShares = emptyList()
    }
}
