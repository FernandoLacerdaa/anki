package com.anki.wearos.presentation.settings

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.wear.compose.foundation.lazy.ScalingLazyColumn
import androidx.wear.compose.foundation.lazy.rememberScalingLazyListState
import androidx.wear.compose.material.MaterialTheme
import androidx.wear.compose.material.Text

/** Local device settings only (no business logic, per the thin-client contract). Backend base URL
 * / notification frequency are read-only in the scaffold — wiring them to a persisted DataStore is
 * a documented follow-up. Same label/value hierarchy as Progress, for visual consistency. */
@Composable
fun SettingsScreen() {
    val listState = rememberScalingLazyListState()
    ScalingLazyColumn(
        state = listState,
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(horizontal = 16.dp, vertical = 8.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        item {
            Text(
                "Settings",
                style = MaterialTheme.typography.caption2,
                color = MaterialTheme.colors.onSurfaceVariant,
                modifier = Modifier.padding(top = 6.dp),
            )
        }
        item { Row("Backend", "10.0.2.2:8000") }
        item { Row("Notifications", "Server-controlled") }
    }
}

@Composable
private fun Row(label: String, value: String) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(value, style = MaterialTheme.typography.body2, color = MaterialTheme.colors.onSurface)
        Text(label, style = MaterialTheme.typography.caption3, color = MaterialTheme.colors.onSurfaceVariant)
    }
}
