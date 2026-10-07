package com.anki.wearos.presentation.library

import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import com.anki.wearos.data.api.dto.FolderDto
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.clickable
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
import com.anki.wearos.presentation.components.rotaryScroll
import com.anki.wearos.presentation.components.AnkiScaffold
import androidx.wear.compose.foundation.lazy.ScalingLazyListState
import androidx.wear.compose.foundation.lazy.items
import androidx.wear.compose.foundation.lazy.rememberScalingLazyListState
import androidx.wear.compose.material.Chip
import androidx.wear.compose.material.ChipDefaults
import androidx.wear.compose.material.MaterialTheme
import androidx.wear.compose.material.Text
import com.anki.wearos.data.api.dto.StudySpaceCardDto
import com.anki.wearos.presentation.components.AnkiChips
import com.anki.wearos.presentation.components.ButtonLabel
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
    onOpenFolder: (folderId: String) -> Unit,
    /** False while this screen is the off-screen page of the home pager, so it doesn't take the
     * bezel's focus away from the page the student is actually looking at. */
    active: Boolean = true,
    viewModel: LibraryViewModel = hiltViewModel(),
) {
    val state by viewModel.uiState.collectAsState()

    // Hoisted out of the list so the frame can read them: the time scrolls away and the scroll
    // indicator tracks whichever list is on screen. The confirmation gets its own state so opening
    // it never inherits the library's scroll position.
    val listState = rememberScalingLazyListState()
    val confirmState = rememberScalingLazyListState()
    val confirming = (state as? LibraryUiState.Ready)?.pendingDelete != null

    AnkiScaffold(listState = if (confirming) confirmState else listState) {
    when (val current = state) {
        // A skeleton of the real list, not a spinner: it shows the shape of what's coming and the
        // list doesn't jump when content lands (DESIGN.md prefers skeletons).
        is LibraryUiState.Loading -> LibrarySkeleton()
        is LibraryUiState.Error -> ErrorState(
            error = current.error,
            onRetry = { viewModel.refresh() },
        )
        is LibraryUiState.Empty -> if (viewModel.folderId != null) {
            MessageState(
                title = "This folder is empty",
                detail = "Add documents to it from the phone app.",
            )
        } else {
            MessageState(
                title = "Nothing to study yet",
                detail = "Add a document in the phone app and it appears here.",
            )
        }
        is LibraryUiState.Ready -> {
            val pending = current.pendingDelete
            if (pending != null) {
                DeleteConfirmation(
                    space = pending,
                    listState = confirmState,
                    onConfirm = { viewModel.confirmDelete() },
                    onCancel = { viewModel.cancelDelete() },
                )
            } else {
                LibraryList(
                    current = current,
                    listState = listState,
                    active = active,
                    onOpen = { space -> viewModel.openSpace(space.id) { id -> onOpenSpace(id, space.title, space.id) } },
                    onOpenFolder = onOpenFolder,
                    onRequestDelete = { space -> viewModel.requestDelete(space) },
                )
            }
        }
    }
    }
}

@Composable
private fun LibraryList(
    current: LibraryUiState.Ready,
    listState: ScalingLazyListState,
    active: Boolean,
    onOpen: (StudySpaceCardDto) -> Unit,
    onOpenFolder: (String) -> Unit,
    onRequestDelete: (StudySpaceCardDto) -> Unit,
) {
    ScalingLazyColumn(
        state = listState,
        modifier = Modifier.fillMaxSize().rotaryScroll(listState, active),
        contentPadding = PaddingValues(
            horizontal = AnkiSpacing.screenHorizontal,
            vertical = AnkiSpacing.screenVertical,
        ),
        verticalArrangement = Arrangement.spacedBy(AnkiSpacing.between),
    ) {
        // Inside a folder its name is the label, so the student always knows which shelf they're
        // on — Wear OS has no back button to read, only the swipe, so the screen has to say where
        // it is.
        item { ScreenLabel(current.folder?.name ?: "Library") }

        // Shelves before documents, the same order as the phone — the two apps are one library.
        if (current.folders.isNotEmpty()) {
            items(current.folders, key = { "folder-${it.id}" }) { folder ->
                FolderChip(folder = folder, enabled = !current.opening, onClick = { onOpenFolder(folder.id) })
            }
            if (current.spaces.isNotEmpty()) {
                item(key = "unfiled-label") { ScreenLabel("Unfiled") }
            }
        }

        items(current.spaces, key = { it.id }) { space ->
            StudySpaceCard(
                space = space,
                enabled = !current.opening,
                opening = current.openingId == space.id,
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
    // Centred, not left-aligned: at the top of a round screen the left edge curves away, and a
    // left-aligned label gets clipped by the bezel. Centred is also the Wear OS convention for a
    // list header, so it reads as the screen's title rather than as a stray line of text.
    Text(
        text,
        style = MaterialTheme.typography.caption2,
        color = MaterialTheme.colors.onSurfaceVariant,
        textAlign = TextAlign.Center,
        maxLines = 1,
        overflow = TextOverflow.Ellipsis,
        modifier = Modifier
            .fillMaxWidth()
            .padding(top = AnkiSpacing.inner, bottom = AnkiSpacing.tight),
    )
}

/** A shelf. Same surface, shape and pressed feedback as a space card so the list reads as one
 * family, but it says how much is on it and ends in a chevron — the one cue that tapping it goes
 * *into* something rather than straight into a lesson. */
@Composable
private fun FolderChip(folder: FolderDto, enabled: Boolean, onClick: () -> Unit) {
    val interactionSource = remember { MutableInteractionSource() }
    val pressed by interactionSource.collectIsPressedAsState()
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clip(AnkiShapes.card)
            .background(if (pressed) AnkiPalette.surfaceRaised else AnkiPalette.surface)
            .clickable(enabled = enabled, interactionSource = interactionSource, indication = null, onClick = onClick)
            .padding(horizontal = AnkiSpacing.cardHorizontal, vertical = AnkiSpacing.cardVertical)
            .semantics { contentDescription = "Folder ${folder.name}, ${folder.studySpaceCount} documents" },
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(modifier = Modifier.weight(1f)) {
            Text(
                folder.name,
                style = MaterialTheme.typography.title3,
                color = MaterialTheme.colors.onSurface,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            Text(
                when (folder.studySpaceCount) {
                    0 -> "Empty"
                    1 -> "1 document"
                    else -> "${folder.studySpaceCount} documents"
                },
                style = MaterialTheme.typography.caption2,
                color = MaterialTheme.colors.onSurfaceVariant,
            )
        }
        Text("›", style = MaterialTheme.typography.title3, color = MaterialTheme.colors.onSurfaceVariant)
    }
}

@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun StudySpaceCard(
    space: StudySpaceCardDto,
    enabled: Boolean,
    /** This is the card that was just tapped and is loading its first lesson. */
    opening: Boolean = false,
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

        // A tap used to disable every card and show nothing until the lesson arrived. On a watch
        // radio that can be most of a second, which reads as "did it register?" — so the card that
        // was tapped says so at once, in the accent, where the student's eyes already are.
        Text(
            when {
                opening -> "Opening…"
                space.lastStudiedAt != null -> "${(space.progress * 100).toInt()}% learned"
                else -> "Not started"
            },
            style = MaterialTheme.typography.caption3,
            color = if (opening || space.lastStudiedAt != null) AnkiPalette.violetSoft else MaterialTheme.colors.onSurfaceVariant,
        )
    }
}

@Composable
private fun DeleteConfirmation(
    space: StudySpaceCardDto,
    listState: ScalingLazyListState,
    onConfirm: () -> Unit,
    onCancel: () -> Unit,
) {
    ScalingLazyColumn(
        state = listState,
        modifier = Modifier.fillMaxSize().rotaryScroll(listState),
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
                label = { ButtonLabel("Remove") },
                onClick = onConfirm,
                // Dark label on the red: 6.19:1. The theme's light `onError` measured 2.91:1 here,
                // which fails even the minimum — and this is the one button where misreading the
                // label has real consequences.
                colors = ChipDefaults.chipColors(
                    backgroundColor = MaterialTheme.colors.error,
                    contentColor = MaterialTheme.colors.background,
                ),
                shape = AnkiShapes.card,
                modifier = Modifier.fillMaxWidth(),
            )
        }
        item {
            Chip(
                label = { ButtonLabel("Cancel") },
                onClick = onCancel,
                colors = AnkiChips.secondary(),
                border = AnkiChips.secondaryBorder(),
                shape = AnkiShapes.card,
                modifier = Modifier.fillMaxWidth(),
            )
        }
    }
}
