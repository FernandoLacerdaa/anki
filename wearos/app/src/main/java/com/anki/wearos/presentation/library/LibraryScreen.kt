package com.anki.wearos.presentation.library

import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.wear.compose.foundation.lazy.ScalingLazyColumn
import androidx.wear.compose.foundation.lazy.items
import androidx.wear.compose.foundation.lazy.rememberScalingLazyListState
import androidx.wear.compose.material.Chip
import androidx.wear.compose.material.ChipDefaults
import androidx.wear.compose.material.CircularProgressIndicator
import androidx.wear.compose.material.MaterialTheme
import androidx.wear.compose.material.Text
import com.anki.wearos.data.api.dto.StudySpaceCardDto

/** The Study Library — the watch's home screen. Every Study Space is a compact card: title,
 * concept count, difficulty, last-studied. No thumbnails, no previews, no effects — the design is
 * carried by typography, spacing and one restrained purple accent (WATCH_DESING.md). Tap a card to
 * study it; press and hold to remove it (a confirmation follows, since deletion is irreversible). */
@Composable
fun LibraryScreen(
    onOpenSpace: (notificationId: String) -> Unit,
    viewModel: LibraryViewModel = hiltViewModel(),
) {
    val state by viewModel.uiState.collectAsState()

    when (val current = state) {
        is LibraryUiState.Loading -> Centered { CircularProgressIndicator(indicatorColor = MaterialTheme.colors.primary) }
        is LibraryUiState.Error -> Centered { Quiet(current.message) }
        is LibraryUiState.Empty -> Centered { Quiet("No study spaces yet.\nUpload a PDF to begin.") }
        is LibraryUiState.Ready -> {
            val pending = current.pendingDelete
            if (pending != null) {
                DeleteConfirmation(
                    space = pending,
                    onConfirm = { viewModel.confirmDelete() },
                    onCancel = { viewModel.cancelDelete() },
                )
            } else {
                LibraryList(
                    current = current,
                    onOpen = { space -> viewModel.openSpace(space.id, onOpenSpace) },
                    onRequestDelete = { space -> viewModel.requestDelete(space) },
                )
            }
        }
    }
}

@Composable
private fun LibraryList(
    current: LibraryUiState.Ready,
    onOpen: (StudySpaceCardDto) -> Unit,
    onRequestDelete: (StudySpaceCardDto) -> Unit,
) {
    // Hoisted list state: keeps scroll position stable across recompositions and avoids
    // re-measuring the list when only `opening` toggles.
    val listState = rememberScalingLazyListState()
    ScalingLazyColumn(
        state = listState,
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(horizontal = 12.dp, vertical = 8.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        item {
            Text(
                "Library",
                style = MaterialTheme.typography.caption2,
                color = MaterialTheme.colors.onSurfaceVariant,
                modifier = Modifier.padding(top = 6.dp, bottom = 2.dp),
            )
        }
        items(current.spaces, key = { it.id }) { space ->
            StudySpaceCard(
                space = space,
                enabled = !current.opening,
                onClick = { onOpen(space) },
                onLongClick = { onRequestDelete(space) },
            )
        }
        item {
            // A one-line hint, quiet, so the long-press gesture is discoverable without a button.
            Text(
                "Hold a space to remove it",
                style = MaterialTheme.typography.caption3,
                color = MaterialTheme.colors.onSurfaceVariant,
                textAlign = TextAlign.Center,
                modifier = Modifier.fillMaxWidth().padding(top = 4.dp),
            )
        }
        item { Spacer(Modifier.height(8.dp)) }
    }
}

@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun StudySpaceCard(
    space: StudySpaceCardDto,
    enabled: Boolean,
    onClick: () -> Unit,
    onLongClick: () -> Unit,
) {
    val studied = space.lastStudiedAt != null
    // A custom card rather than TitleCard: combinedClickable gives tap AND long-press on one
    // surface, which the built-in card's single onClick can't. Styling is the theme's surface +
    // rounded corners — no shadow, no gradient.
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(18.dp))
            .background(MaterialTheme.colors.surface)
            .combinedClickable(enabled = enabled, onClick = onClick, onLongClick = onLongClick)
            .padding(horizontal = 14.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(3.dp),
    ) {
        Text(space.title, style = MaterialTheme.typography.title3, maxLines = 2, color = MaterialTheme.colors.onSurface)
        val detail = buildString {
            append("${space.conceptCount} concepts")
            space.difficulty?.let { append("  ·  ${it.replaceFirstChar { c -> c.uppercase() }}") }
        }
        Text(detail, style = MaterialTheme.typography.caption2, color = MaterialTheme.colors.onSurfaceVariant)
        Text(
            if (studied) "Studied recently" else "Never studied",
            style = MaterialTheme.typography.caption3,
            // Purple only marks a space in progress — the one place attention is earned.
            color = if (studied) MaterialTheme.colors.primary else MaterialTheme.colors.onSurfaceVariant,
        )
    }
}

@Composable
private fun DeleteConfirmation(space: StudySpaceCardDto, onConfirm: () -> Unit, onCancel: () -> Unit) {
    val listState = rememberScalingLazyListState()
    ScalingLazyColumn(
        state = listState,
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        item {
            Text(
                "Remove this space?",
                style = MaterialTheme.typography.title3,
                color = MaterialTheme.colors.onSurface,
                textAlign = TextAlign.Center,
            )
        }
        item {
            Text(
                space.title,
                style = MaterialTheme.typography.body2,
                color = MaterialTheme.colors.onSurfaceVariant,
                textAlign = TextAlign.Center,
                modifier = Modifier.padding(bottom = 2.dp),
            )
        }
        item {
            // Destructive action carries the error colour, not the purple accent — purple is for
            // positive primary actions, red signals "this deletes".
            Chip(
                label = { Text("Remove") },
                onClick = onConfirm,
                colors = ChipDefaults.chipColors(
                    backgroundColor = MaterialTheme.colors.error,
                    contentColor = MaterialTheme.colors.onError,
                ),
                modifier = Modifier.fillMaxWidth(),
            )
        }
        item {
            Chip(
                label = { Text("Cancel") },
                onClick = onCancel,
                colors = ChipDefaults.secondaryChipColors(),
                modifier = Modifier.fillMaxWidth(),
            )
        }
    }
}

@Composable
private fun Quiet(text: String) = Text(
    text,
    style = MaterialTheme.typography.body2,
    color = MaterialTheme.colors.onSurfaceVariant,
    textAlign = TextAlign.Center,
)

@Composable
private fun Centered(content: @Composable () -> Unit) {
    Column(
        modifier = Modifier.fillMaxSize().padding(20.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) { content() }
}
