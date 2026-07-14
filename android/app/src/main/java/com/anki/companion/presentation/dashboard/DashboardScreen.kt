package com.anki.companion.presentation.dashboard

import android.annotation.SuppressLint
import android.webkit.WebView
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.viewinterop.AndroidView

/** Deliberate reuse, not a gap: FINAL_STEP Part 6's dashboard (knowledge graph, mastery,
 * connections, knowledge gaps) is already a complete, tested web page served by the backend
 * itself (`GET /dashboard`). Re-implementing the same graph visualization natively in Compose
 * would duplicate real, working logic for no product benefit — this screen embeds it. If a
 * genuinely native graph-exploration UX is wanted later (e.g. gesture-based pan/zoom beyond
 * what a WebView offers), that's a deliberate future upgrade, not something this scaffold is
 * missing by oversight. */
@SuppressLint("SetJavaScriptEnabled")
@Composable
fun DashboardScreen(baseUrl: String = "http://10.0.2.2:8000") {
    AndroidView(
        modifier = Modifier.fillMaxSize(),
        factory = { context ->
            WebView(context).apply {
                settings.javaScriptEnabled = true
                loadUrl("$baseUrl/dashboard")
            }
        },
    )
}
