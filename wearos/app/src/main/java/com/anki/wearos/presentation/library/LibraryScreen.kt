package com.anki.wearos.presentation.library

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.wear.compose.foundation.lazy.ScalingLazyColumn
import androidx.wear.compose.foundation.lazy.items
import androidx.wear.compose.material.CircularProgressIndicator
import androidx.wear.compose.material.MaterialTheme
import androidx.wear.compose.material.Text
import androidx.wear.compose.material.TitleCard
import com.anki.wearos.data.api.dto.StudySpaceCardDto

/** The Study Library — the watch's home screen (IMPROVEMENTS.md). Every Study Space is a compact
 * card: title, concept count, difficulty, last-studied. No thumbnails, no previews, no expensive
 * rendering — selecting a space should feel instantaneous, so the card carries only what the
 * backend already computed and stored. */
@Composable
fun LibraryScreen(
    onOpenSpace: (notificationId: String) -> Unit,
    viewModel: LibraryViewModel = hiltViewModel(),
) {
    val state by viewModel.uiState.collectAsState()

    when (val current = state) {
        is LibraryUiState.Loading -> Centered { CircularProgressIndicator() }
        is LibraryUiState.Error -> Centered { Text(current.message, textAlign = TextAlign.Center) }
        is LibraryUiState.Empty -> Centered {
            Text("No study spaces yet. Upload a PDF to begin.", textAlign = TextAlign.Center)
        }
        is LibraryUiState.Ready -> ScalingLazyColumn(
            modifier = Modifier.fillMaxWidth().padding(horizontal = 8.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            item { Text("Study Library", style = MaterialTheme.typography.title3) }
            items(current.spaces) { space ->
                StudySpaceCard(
                    space = space,
                    enabled = !current.opening,
                    onClick = { viewModel.openSpace(space.id, onOpenSpace) },
                )
            }
        }
    }
}

@Composable
private fun StudySpaceCard(space: StudySpaceCardDto, enabled: Boolean, onClick: () -> Unit) {
    TitleCard(
        title = { Text(space.title) },
        onClick = onClick,
        enabled = enabled,
        modifier = Modifier.fillMaxWidth(),
    ) {
        val detail = buildString {
            append("${space.conceptCount} concepts")
            space.difficulty?.let { append(" · ${it.replaceFirstChar { c -> c.uppercase() }}") }
        }
        Text(detail, style = MaterialTheme.typography.caption2)
        Text(
            space.lastStudiedAt?.let { "Last studied recently" } ?: "Never studied",
            style = MaterialTheme.typography.caption3,
            color = MaterialTheme.colors.primaryVariant,
        )
    }
}

@Composable
private fun Centered(content: @Composable () -> Unit) {
    Column(
        modifier = Modifier.fillMaxWidth().padding(16.dp),
        horizontalAlignment = androidx.compose.ui.Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) { content() }
}
