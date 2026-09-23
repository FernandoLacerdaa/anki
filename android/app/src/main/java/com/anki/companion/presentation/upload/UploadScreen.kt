package com.anki.companion.presentation.upload

import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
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
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel

/**
 * Where documents become Study Spaces.
 *
 * Two ways in, one path through. The picker is for when the student opens the app deliberately;
 * the share sheet is for the far more common case where they are already looking at the PDF in
 * Gmail, Drive or a browser download and simply send it here. A share arrives with the documents
 * already chosen, so this screen starts uploading immediately rather than asking again — the
 * student's decision was the tap in the other app.
 */
@Composable
fun UploadScreen(
    onUploaded: (documentId: String) -> Unit,
    sharedUris: List<Uri> = emptyList(),
    shareKey: String? = null,
    viewModel: UploadViewModel = hiltViewModel(),
) {
    val state by viewModel.uiState.collectAsState()
    val context = LocalContext.current

    // Keyed on the share, not on the composition: a rotation must not re-upload, and a second
    // share while the app is open must. The ViewModel refuses a key it has already seen, so this
    // stays correct even if the effect re-runs.
    LaunchedEffect(shareKey) {
        if (shareKey != null && sharedUris.isNotEmpty()) {
            viewModel.uploadShared(shareKey, sharedUris, context.contentResolver, context.cacheDir)
        }
    }

    val pickDocuments = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenMultipleDocuments(),
    ) { uris ->
        if (uris.isNotEmpty()) {
            viewModel.uploadAll(uris, context.contentResolver, context.cacheDir)
        }
    }

    Column(
        modifier = Modifier.fillMaxSize().padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text("Add material", style = MaterialTheme.typography.headlineSmall)
        Text(
            "Each document becomes its own Study Space. You can also share a PDF here from any " +
                "app — Gmail, Drive, your browser.",
            style = MaterialTheme.typography.bodyMedium,
        )

        Spacer(Modifier.height(4.dp))

        Button(
            onClick = { pickDocuments.launch(arrayOf("application/pdf", "image/*")) },
            enabled = !state.isBusy,
            modifier = Modifier.fillMaxWidth(),
        ) {
            Text("Choose files")
        }

        if (state.items.isNotEmpty()) {
            Spacer(Modifier.height(8.dp))
            LazyColumn(
                modifier = Modifier.fillMaxWidth(),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                items(state.items, key = { it.id }) { item -> UploadRow(item, onUploaded) }
            }

            if (!state.isBusy) {
                TextButton(onClick = { viewModel.clearFinished() }) { Text("Clear finished") }
            }
        }
    }
}

@Composable
private fun UploadRow(item: UploadItem, onUploaded: (String) -> Unit) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Column(modifier = Modifier.weight(1f)) {
            Text(
                item.filename,
                style = MaterialTheme.typography.bodyLarge,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            Text(
                statusLine(item.status),
                style = MaterialTheme.typography.bodySmall,
                color = when (item.status) {
                    is UploadStatus.Failed -> MaterialTheme.colorScheme.error
                    else -> MaterialTheme.colorScheme.onSurfaceVariant
                },
            )
        }

        when (val status = item.status) {
            is UploadStatus.Uploading -> CircularProgressIndicator(modifier = Modifier.size(20.dp))
            is UploadStatus.Done -> OutlinedButton(onClick = { onUploaded(status.documentId) }) { Text("View") }
            else -> Unit
        }
    }
}

/** Says what is true, and — when the upload is done — what is still happening on the server, so
 * "Uploaded" isn't mistaken for "ready to study". */
private fun statusLine(status: UploadStatus): String = when (status) {
    is UploadStatus.Pending -> "Waiting"
    is UploadStatus.Uploading -> "Uploading…"
    is UploadStatus.Done -> "Uploaded — building your Study Space"
    is UploadStatus.Failed -> status.message
}
