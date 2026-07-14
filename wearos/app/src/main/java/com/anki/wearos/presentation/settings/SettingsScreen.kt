package com.anki.wearos.presentation.settings

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.wear.compose.foundation.lazy.ScalingLazyColumn
import androidx.wear.compose.material.Text

/** Local device settings only (no business logic, per the thin-client contract). Backend base
 * URL / notification frequency preferences are read-only display here in the scaffold — wiring
 * them to a persisted DataStore + reactive Retrofit rebuild is a documented follow-up (see
 * wearos/README.md), not something faked as "done." */
@Composable
fun SettingsScreen() {
    ScalingLazyColumn(modifier = Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        item { Text("Settings") }
        item { Text("Backend: 10.0.2.2:8000 (default)") }
        item { Text("Notification frequency: server-controlled") }
    }
}
