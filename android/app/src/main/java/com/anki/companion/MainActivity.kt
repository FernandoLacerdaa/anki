package com.anki.companion

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.core.net.toUri
import com.anki.companion.presentation.navigation.AnkiNavHost
import com.anki.companion.presentation.theme.AnkiCompanionTheme
import com.anki.companion.presentation.upload.SharedDocuments
import dagger.hilt.android.AndroidEntryPoint

@AndroidEntryPoint
class MainActivity : ComponentActivity() {

    /** The documents this launch was asked to take, if it was started from the share sheet.
     * Compose state rather than a field, so `onNewIntent` (app already open, student shares
     * again) re-renders instead of being silently dropped. */
    private var sharedPayload by mutableStateOf<SharedPayload?>(null)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        sharedPayload = readShare(intent)

        setContent {
            AnkiCompanionTheme {
                AnkiNavHost(
                    sharedUris = sharedPayload?.uris.orEmpty(),
                    shareKey = sharedPayload?.key,
                )
            }
        }
    }

    /** A second share while the app is already open. Without this the intent would be delivered
     * to an Activity that only ever read `intent` in onCreate, and the document would vanish. */
    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        readShare(intent)?.let { sharedPayload = it }
    }

    private fun readShare(intent: Intent?): SharedPayload? {
        val uris = SharedDocuments.from(intent)
        if (uris.isEmpty()) return null
        // The key identifies THIS delivery, so a rotation that replays the same intent is
        // recognised as already handled while a genuine re-share of the same file is not.
        return SharedPayload(key = uris.joinToString("|") { it.toString() } + "@" + System.identityHashCode(intent), uris = uris)
    }

    data class SharedPayload(val key: String, val uris: List<android.net.Uri>)
}
