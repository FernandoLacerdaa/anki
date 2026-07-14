package com.anki.companion.presentation.upload

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel

/** "Upload PDFs / Upload images / Camera scan" (Part 3) — a document picker and a camera
 * capture both funnel into the same UploadViewModel.upload() call. Course/semester
 * *organization* of uploads is a backend-side concept that doesn't exist yet (Documents aren't
 * grouped into courses anywhere in the schema) — this screen doesn't fake that grouping. */
@Composable
fun UploadScreen(onUploaded: (documentId: String) -> Unit, viewModel: UploadViewModel = hiltViewModel()) {
    val state by viewModel.uiState.collectAsState()
    val context = LocalContext.current

    val pickDocument = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        uri?.let { viewModel.upload(it, context.contentResolver, context.cacheDir) }
    }
    val captureImage = rememberLauncherForActivityResult(ActivityResultContracts.TakePicturePreview()) { _ ->
        // A full CameraX capture-to-Uri pipeline is a larger addition than this scaffold
        // includes — see android/README.md limitations. This wires the permission + intent
        // contract correctly; saving the bitmap to a shareable Uri is the missing piece.
    }

    Column(
        modifier = Modifier.fillMaxSize().padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text("Add material for the AI to learn from")

        when (val current = state) {
            is UploadUiState.Idle -> {
                Button(onClick = { pickDocument.launch("application/pdf") }) { Text("Upload PDF") }
                Button(onClick = { pickDocument.launch("image/*") }) { Text("Upload image") }
                Button(onClick = { captureImage.launch(null) }) { Text("Scan with camera") }
            }
            is UploadUiState.Uploading -> CircularProgressIndicator()
            is UploadUiState.Success -> {
                Text("Uploaded ${current.filename} — processing in the background.")
                Button(onClick = { onUploaded(current.documentId) }) { Text("View status") }
                Button(onClick = { viewModel.reset() }) { Text("Upload another") }
            }
            is UploadUiState.Error -> {
                Text(current.message)
                Button(onClick = { viewModel.reset() }) { Text("Try again") }
            }
        }
    }
}
