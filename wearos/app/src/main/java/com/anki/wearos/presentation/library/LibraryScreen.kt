package com.anki.wearos.presentation.library

import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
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
import androidx.wear.compose.material.MaterialTheme
import androidx.wear.compose.material.Text
import com.anki.wearos.data.api.dto.StudySpaceCardDto
import com.anki.wearos.presentation.components.ErrorState
import com.anki.wearos.presentation.components.MessageState
import com.anki.wearos.presentation.components.ProgressTrack
import com.anki.wearos.presentation.components.StudySpaceCardSkeleton
import com.anki.wearos.presentation.theme.AnkiPalette
import com.anki.wearos.presentation.theme.AnkiShapes
import com.anki.wearos.presentation.theme.AnkiSpacing

/** The Study Library — the heart of the app (DESIGN.md). Each space is a compact card carrying
 * everything a glance needs: title, subject, size, progress. No thumbnails, no previews, no
 * effects — hierarchy and spacing do the work, so the list stays cheap to scroll.
 * Tap to study; press and hold to remove. */
@Composable
fun LibraryScreen(
    onOpenSpace: (notificationId: String, spaceTitle: String, spaceId: String) -> Unit,
    viewModel: LibraryViewModel = hiltViewModel(),
) {
    val state by viewModel.uiState.collectAsState()

    when (val current = state) {
        // A skeleton of the real list, not a spinner: it shows the shape of what's coming and the
        // list doesn't jump when content lands (DESIGN.md prefers skeletons).
        is LibraryUiState.Loading -> LibrarySkeleton()
        is LibraryUiState.Error -> ErrorState(
            error = current.error,
            onRetry = { viewModel.refresh() },
        )
        is LibraryUiState.Empty -> MessageState(
            title = "Nothing to study yet",
            detail = "Upload a PDF and it becomes a study space here.",
        )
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
                    onOpen = { space -> viewModel.openSpace(space.id) { id -> onOpenSpace(id, space.title, space.id) } },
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
    val listState = rememberScalingLazyListState()
    ScalingLazyColumn(
        state = listState,
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(
            horizontal = AnkiSpacing.screenHorizontal,
            vertical = AnkiSpacing.screenVertical,
        ),
        verticalArrangement = Arrangement.spacedBy(AnkiSpacing.between),
    ) {
        item { ScreenLabel("Library") }
        items(current.spaces, key = { it.id }) { space ->
            StudySpaceCard(
                space = space,
                enabled = !current.opening,
                onClick = { onOpen(space) },
                onLongClick = { onRequestDelete(space) },
            )
        }
        current.openFailure?.let { failure ->
            item {
                Text(
                    failure.title,
                    style = MaterialTheme.typography.caption2,
                    color = MaterialTheme.colors.error,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.fillMaxWidth().padding(top = AnkiSpacing.tight),
                )
            }
        }
        item {
            Text(
                "Hold a space to remove it",
                style = MaterialTheme.typography.caption3,
                color = MaterialTheme.colors.onSurfaceVariant,
                textAlign = TextAlign.Center,
                modifier = Modifier.fillMaxWidth().padding(top = AnkiSpacing.tight),
            )
        }
        item { Spacer(Modifier.height(AnkiSpacing.between)) }
    }
}

@Composable
private fun LibrarySkeleton() {
    ScalingLazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(
            horizontal = AnkiSpacing.screenHorizontal,
            vertical = AnkiSpacing.screenVertical,
        ),
        verticalArrangement = Arrangement.spacedBy(AnkiSpacing.between),
    ) {
        item { ScreenLabel("Library") }
        items(3) { StudySpaceCardSkeleton() }
    }
}

/** The quiet screen label used across every screen — the app's name for where you are, pitched to
 * recede so the content is the loud thing. */
@Composable
private fun ScreenLabel(text: String) {
    Text(
        text,
        style = MaterialTheme.typography.caption2,
        color = MaterialTheme.colors.onSurfaceVariant,
        modifier = Modifier.padding(top = AnkiSpacing.inner, bottom = AnkiSpacing.tight),
    )
}

@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun StudySpaceCard(
    space: StudySpaceCardDto,
    enabled: Boolean,
    onClick: () -> Unit,
    onLongClick: () -> Unit,
) {
    // Pressed feedback via a colour wash rather than an animated elevation: one extra colour read,
    // no animation running, and it lands instantly under the finger (DESIGN.md: pressed state
    // feedback, "alive without feeling animated").
    val interactionSource = remember { MutableInteractionSource() }
    val pressed by interactionSource.collectIsPressedAsState()

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .clip(AnkiShapes.card)
            .background(if (pressed) AnkiPalette.surfaceRaised else AnkiPalette.surface)
            .combinedClickable(
                enabled = enabled,
                interactionSource = interactionSource,
                indication = null, // the background swap IS the indication; a ripple on top double-signals
                onClick = onClick,
                onLongClick = onLongClick,
            )
            .padding(horizontal = AnkiSpacing.cardHorizontal, vertical = AnkiSpacing.cardVertical),
        verticalArrangement = Arrangement.spacedBy(AnkiSpacing.tight),
    ) {
        Text(
            space.title,
            style = MaterialTheme.typography.title3,
            maxLines = 2,
            color = MaterialTheme.colors.onSurface,
        )

        // Subject and size on one quiet line. (A difficulty badge used to sit at the end of this
        // row; it was a guess the model made from concept names and told the student nothing
        // actionable, so it's gone — the row is a single Text again rather than a SpaceBetween
        // with an empty side.)
        Text(
            listOfNotNull(space.subject, "${space.conceptCount} concepts").joinToString("  ·  "),
            style = MaterialTheme.typography.caption2,
            color = MaterialTheme.colors.onSurfaceVariant,
            maxLines = 1,
        )

        Spacer(Modifier.height(AnkiSpacing.tight))
        ProgressTrack(progress = space.progress)

        Text(
            if (space.lastStudiedAt != null) "${(space.progress * 100).toInt()}% learned" else "Not started",
            style = MaterialTheme.typography.caption3,
            color = if (space.lastStudiedAt != null) AnkiPalette.violetSoft else MaterialTheme.colors.onSurfaceVariant,
        )
    }
}

@Composable
private fun DeleteConfirmation(space: StudySpaceCardDto, onConfirm: () -> Unit, onCancel: () -> Unit) {
    val listState = rememberScalingLazyListState()
    ScalingLazyColumn(
        state = listState,
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(horizontal = 16.dp, vertical = AnkiSpacing.sectionGap),
        verticalArrangement = Arrangement.spacedBy(AnkiSpacing.between),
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
                modifier = Modifier.padding(bottom = AnkiSpacing.tight),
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
                shape = AnkiShapes.card,
                modifier = Modifier.fillMaxWidth(),
            )
        }
        item {
            Chip(
                label = { Text("Cancel") },
                onClick = onCancel,
                colors = ChipDefaults.secondaryChipColors(),
                shape = AnkiShapes.card,
                modifier = Modifier.fillMaxWidth(),
            )
        }
    }
}
