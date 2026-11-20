package com.anki.companion.presentation.library

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import com.anki.companion.data.api.dto.FolderDto
import com.anki.companion.data.api.dto.StudySpaceCardDto
import com.anki.companion.data.upload.UploadItem
import com.anki.companion.data.upload.UploadStatus
import com.anki.companion.presentation.components.AnkiCard
import com.anki.companion.presentation.components.MessageState
import com.anki.companion.presentation.components.OutlinedSurface
import com.anki.companion.presentation.components.ProgressTrack
import com.anki.companion.presentation.components.ScreenHeader
import com.anki.companion.presentation.components.SectionLabel
import com.anki.companion.presentation.components.SkeletonBlock
import com.anki.companion.presentation.components.StatusDot
import com.anki.companion.presentation.theme.AnkiPalette
import com.anki.companion.presentation.theme.AnkiShapes
import com.anki.companion.presentation.theme.AnkiSpacing
import com.anki.companion.presentation.theme.Danger

/**
 * The library — the app's home, and the only place documents are added.
 *
 * There used to be a separate Add tab, which put uploading one tap away from where the documents
 * actually live and made "which folder does this go in?" a question asked after the fact. Now you
 * add from the place the document belongs: at the top level it lands unfiled, inside a folder it
 * lands in that folder, in the same request.
 *
 * The same screen renders both levels; `folderId` is the only difference (see LibraryViewModel).
 */
@Composable
fun LibraryScreen(
    onOpenFolder: (String) -> Unit,
    onBack: () -> Unit,
    viewModel: LibraryViewModel = hiltViewModel(),
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    val inFlight by viewModel.inFlight.collectAsStateWithLifecycle()
    val inFolder = viewModel.folderId != null

    val pick = rememberLauncherForActivityResult(ActivityResultContracts.OpenMultipleDocuments()) { uris ->
        if (uris.isNotEmpty()) viewModel.add(uris)
    }
    val openPicker = { pick.launch(arrayOf("application/pdf", "image/*")) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(horizontal = AnkiSpacing.screenHorizontal, vertical = AnkiSpacing.screenVertical),
        verticalArrangement = Arrangement.spacedBy(AnkiSpacing.sectionGap),
    ) {
        val ready = state as? LibraryUiState.Ready
        ScreenHeader(
            title = if (inFolder) ready?.folder?.name ?: "" else "Your library",
            eyebrow = if (inFolder) "‹  Library" else "Palmful",
            onEyebrowClick = if (inFolder) onBack else null,
            trailing = {
                if (!inFolder && ready != null) {
                    TextButton(onClick = { viewModel.startCreatingFolder() }) { Text("New folder") }
                }
            },
        )

        when (val current = state) {
            is LibraryUiState.Loading -> LibrarySkeleton()

            is LibraryUiState.Error -> MessageState(
                title = if (inFolder) "Couldn't open this folder" else "Can't reach your library",
                detail = current.message,
                action = {
                    Button(onClick = { if (inFolder) onBack() else viewModel.refresh() }, shape = AnkiShapes.button) {
                        Text(if (inFolder) "Back to library" else "Try again")
                    }
                },
            )

            is LibraryUiState.Ready -> {
                LazyColumn(verticalArrangement = Arrangement.spacedBy(AnkiSpacing.between)) {
                    item(key = "add") {
                        OutlinedSurface(onClick = openPicker, modifier = Modifier.height(88.dp)) {
                            Text(
                                "Add documents",
                                style = MaterialTheme.typography.titleMedium,
                                color = MaterialTheme.colorScheme.onSurface,
                            )
                            Text(
                                if (inFolder) "They'll go straight into ${current.folder?.name}" else "PDFs or images",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }

                    if (inFlight.isNotEmpty()) {
                        item(key = "uploading-label") { SectionGap { SectionLabel("Uploading") } }
                        items(inFlight, key = { "upload-${it.id}" }) { item ->
                            UploadRow(item, onDismiss = { viewModel.dismissUpload(item.id) })
                        }
                    }

                    if (!inFolder && current.folders.isNotEmpty()) {
                        item(key = "folders-label") { SectionGap { SectionLabel("Folders") } }
                        items(current.folders, key = { "folder-${it.id}" }) { folder ->
                            FolderRow(folder, onClick = { onOpenFolder(folder.id) })
                        }
                    }

                    if (current.spaces.isNotEmpty()) {
                        item(key = "docs-label") {
                            SectionGap {
                                SectionLabel(if (inFolder) "Documents · ${current.spaces.size}" else "Unfiled · ${current.spaces.size}")
                            }
                        }
                        items(current.spaces, key = { "space-${it.id}" }) { space ->
                            SpaceCard(space, onClick = { viewModel.openActions(space) })
                        }
                    }

                    if (current.spaces.isEmpty() && inFlight.isEmpty() && (inFolder || current.folders.isEmpty())) {
                        item(key = "empty") {
                            Text(
                                if (inFolder) {
                                    "Nothing here yet. Add documents above, or move one in from your library."
                                } else {
                                    "Nothing here yet. Add a document above, or share a PDF to Palmful from any app."
                                },
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                modifier = Modifier.padding(top = AnkiSpacing.inner),
                            )
                        }
                    }

                    if (inFolder) {
                        item(key = "remove-folder") {
                            // Quiet and last: removing a shelf is safe (its documents survive) but
                            // it is never the thing you came into a folder to do.
                            TextButton(
                                onClick = { viewModel.requestRemoveFolder() },
                                modifier = Modifier.padding(top = AnkiSpacing.sectionGap),
                            ) {
                                Text("Remove folder", color = MaterialTheme.colorScheme.onSurfaceVariant)
                            }
                        }
                    }
                }

                current.acting?.let { space ->
                    ActionsDialog(
                        space = space,
                        currentFolderId = viewModel.folderId,
                        loadFolders = { viewModel.allFolders() },
                        onMove = { viewModel.moveTo(it) },
                        onDelete = { viewModel.requestDelete(space) },
                        onDismiss = { viewModel.closeActions() },
                    )
                }
                current.pendingDelete?.let { space ->
                    ConfirmDialog(
                        title = "Remove this document?",
                        body = "“${space.title}” and everything learned from it — concepts, lessons " +
                            "and your progress — will be deleted. This can't be undone.",
                        confirmLabel = "Remove",
                        onConfirm = { viewModel.confirmDelete() },
                        onDismiss = { viewModel.cancelDelete() },
                    )
                }
                if (current.creatingFolder) {
                    NewFolderDialog(
                        onCreate = { viewModel.createFolder(it) },
                        onDismiss = { viewModel.cancelCreatingFolder() },
                    )
                }
                if (current.confirmingFolderRemoval) {
                    ConfirmDialog(
                        title = "Remove “${current.folder?.name}”?",
                        body = "The folder goes, but its documents stay — they'll move to Unfiled.",
                        confirmLabel = "Remove folder",
                        onConfirm = { viewModel.removeFolder(onRemoved = onBack) },
                        onDismiss = { viewModel.cancelRemoveFolder() },
                    )
                }
            }
        }
    }
}

/** A little extra air above a section label, so sections read as separate thoughts. */
@Composable
private fun SectionGap(content: @Composable () -> Unit) {
    Column(modifier = Modifier.padding(top = AnkiSpacing.inner)) { content() }
}

@Composable
private fun LibrarySkeleton() {
    Column(verticalArrangement = Arrangement.spacedBy(AnkiSpacing.between)) {
        repeat(3) {
            AnkiCard {
                SkeletonBlock(height = 16.dp, fraction = 0.8f)
                Spacer(Modifier.height(AnkiSpacing.tight))
                SkeletonBlock(height = 12.dp, fraction = 0.4f)
            }
        }
    }
}

@Composable
private fun FolderRow(folder: FolderDto, onClick: () -> Unit) {
    AnkiCard(modifier = Modifier.clickable(onClick = onClick)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    folder.name,
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.onSurface,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
                Text(
                    when (folder.studySpaceCount) {
                        0 -> "Empty"
                        1 -> "1 document"
                        else -> "${folder.studySpaceCount} documents"
                    },
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            Text("›", style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
private fun SpaceCard(space: StudySpaceCardDto, onClick: () -> Unit) {
    AnkiCard(modifier = Modifier.clickable(onClick = onClick)) {
        Text(
            space.title,
            style = MaterialTheme.typography.titleMedium,
            color = MaterialTheme.colorScheme.onSurface,
            maxLines = 2,
            overflow = TextOverflow.Ellipsis,
        )
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(AnkiSpacing.inner),
        ) {
            StatusDot(color = statusColor(space.status))
            Text(
                listOf(statusLabel(space.status), "${space.conceptCount} concepts").joinToString("  ·  "),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        if (space.progress > 0f) {
            Spacer(Modifier.height(AnkiSpacing.tight))
            ProgressTrack(progress = space.progress)
        }
    }
}

@Composable
private fun UploadRow(item: UploadItem, onDismiss: () -> Unit) {
    AnkiCard {
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(AnkiSpacing.between),
        ) {
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    item.filename,
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.onSurface,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
                Text(
                    when (val status = item.status) {
                        is UploadStatus.Pending -> "Waiting"
                        is UploadStatus.Uploading -> "Uploading…"
                        is UploadStatus.Done -> "Uploaded"
                        is UploadStatus.Failed -> status.message
                    },
                    style = MaterialTheme.typography.bodySmall,
                    color = if (item.status is UploadStatus.Failed) Danger else MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
            when (item.status) {
                is UploadStatus.Uploading -> CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp)
                is UploadStatus.Failed -> TextButton(onClick = onDismiss) { Text("Dismiss") }
                else -> Unit
            }
        }
    }
}

@Composable
private fun ActionsDialog(
    space: StudySpaceCardDto,
    currentFolderId: String?,
    loadFolders: suspend () -> List<FolderDto>,
    onMove: (String?) -> Unit,
    onDelete: () -> Unit,
    onDismiss: () -> Unit,
) {
    val folders by produceState(initialValue = emptyList<FolderDto>()) { value = loadFolders() }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(space.title, maxLines = 2, overflow = TextOverflow.Ellipsis) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(AnkiSpacing.tight)) {
                SectionLabel("Move to")
                if (currentFolderId != null) {
                    TextButton(onClick = { onMove(null) }) { Text("Unfiled") }
                }
                folders.filter { it.id != currentFolderId }.forEach { folder ->
                    TextButton(onClick = { onMove(folder.id) }) { Text(folder.name) }
                }
                if (folders.none { it.id != currentFolderId } && currentFolderId == null) {
                    Text(
                        "No folders yet — create one with New folder.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        },
        confirmButton = { TextButton(onClick = onDismiss) { Text("Done") } },
        dismissButton = { TextButton(onClick = onDelete) { Text("Remove document", color = Danger) } },
        containerColor = AnkiPalette.surfaceRaised,
        shape = AnkiShapes.card,
        titleContentColor = MaterialTheme.colorScheme.onSurface,
        textContentColor = MaterialTheme.colorScheme.onSurfaceVariant,
    )
}

@Composable
private fun ConfirmDialog(
    title: String,
    body: String,
    confirmLabel: String,
    onConfirm: () -> Unit,
    onDismiss: () -> Unit,
) {
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(title) },
        text = { Text(body) },
        confirmButton = { TextButton(onClick = onConfirm) { Text(confirmLabel, color = Danger) } },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Cancel") } },
        containerColor = AnkiPalette.surfaceRaised,
        shape = AnkiShapes.card,
        titleContentColor = MaterialTheme.colorScheme.onSurface,
        textContentColor = MaterialTheme.colorScheme.onSurfaceVariant,
    )
}

@Composable
private fun NewFolderDialog(onCreate: (String) -> Unit, onDismiss: () -> Unit) {
    var name by remember { mutableStateOf("") }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("New folder") },
        text = {
            OutlinedTextField(
                value = name,
                onValueChange = { name = it },
                singleLine = true,
                placeholder = { Text("Semester 1") },
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
                keyboardActions = KeyboardActions(onDone = { if (name.isNotBlank()) onCreate(name) }),
            )
        },
        confirmButton = { TextButton(onClick = { onCreate(name) }, enabled = name.isNotBlank()) { Text("Create") } },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Cancel") } },
        containerColor = AnkiPalette.surfaceRaised,
        shape = AnkiShapes.card,
        titleContentColor = MaterialTheme.colorScheme.onSurface,
        textContentColor = MaterialTheme.colorScheme.onSurfaceVariant,
    )
}

/** What the student needs to know, not what the backend's enum is called. */
private fun statusLabel(status: String): String = when (status) {
    "uploaded" -> "Waiting to start"
    "processing" -> "Building…"
    "processed" -> "Ready on your watch"
    "error" -> "Couldn't be processed"
    "deleting" -> "Removing…"
    else -> status
}

private fun statusColor(status: String): Color = when (status) {
    "processed" -> AnkiPalette.success
    "error" -> Danger
    "uploaded", "processing" -> AnkiPalette.violetSoft
    else -> AnkiPalette.track
}
