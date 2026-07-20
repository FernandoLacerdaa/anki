package com.anki.wearos.presentation.settings

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.dp
import androidx.wear.compose.foundation.lazy.ScalingLazyColumn
import androidx.wear.compose.foundation.lazy.rememberScalingLazyListState
import androidx.wear.compose.material.MaterialTheme
import androidx.wear.compose.material.Text
import com.anki.wearos.presentation.theme.AnkiPalette
import com.anki.wearos.presentation.theme.AnkiShapes
import com.anki.wearos.presentation.theme.AnkiSpacing

/** Settings, deliberately almost empty (DESIGN.md: "The application should work well with almost
 * no configuration"). These are facts about how the app is wired, not knobs — everything that
 * could be a preference is decided server-side by the orchestrator, which is the whole point of a
 * thin client. Shown as read-only rows rather than fake toggles that don't do anything. */
@Composable
fun SettingsScreen() {
    val listState = rememberScalingLazyListState()
    ScalingLazyColumn(
        state = listState,
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(horizontal = 16.dp, vertical = AnkiSpacing.screenVertical),
        verticalArrangement = Arrangement.spacedBy(AnkiSpacing.between),
    ) {
        item {
            Text(
                "Settings",
                style = MaterialTheme.typography.caption2,
                color = MaterialTheme.colors.onSurfaceVariant,
                modifier = Modifier.padding(top = AnkiSpacing.inner, bottom = AnkiSpacing.tight),
            )
        }
        item { InfoRow("Backend", "10.0.2.2:8000") }
        item { InfoRow("Lessons", "Chosen for you, automatically") }
    }
}

@Composable
private fun InfoRow(label: String, value: String) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clip(AnkiShapes.card)
            .background(AnkiPalette.surface)
            .padding(horizontal = AnkiSpacing.cardHorizontal, vertical = AnkiSpacing.cardVertical),
        verticalArrangement = Arrangement.spacedBy(AnkiSpacing.tight),
    ) {
        Text(value, style = MaterialTheme.typography.body2, color = MaterialTheme.colors.onSurface)
        Text(label, style = MaterialTheme.typography.caption3, color = MaterialTheme.colors.onSurfaceVariant)
    }
}
