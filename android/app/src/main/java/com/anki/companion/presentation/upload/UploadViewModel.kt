package com.anki.companion.presentation.upload

import android.content.ContentResolver
import android.net.Uri
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.anki.companion.data.repository.DocumentRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import java.io.File
import java.io.FileOutputStream
import javax.inject.Inject

sealed interface UploadUiState {
    data object Idle : UploadUiState
    data object Uploading : UploadUiState
    data class Success(val documentId: String, val filename: String) : UploadUiState
    data class Error(val message: String) : UploadUiState
}

/** Handles both "Upload PDFs/images" and "Camera scan" (Part 3) — both paths converge on the
 * same `Uri`, so there's one upload path, not two. All the intelligence (OCR, extraction,
 * knowledge graph, connections) happens entirely backend-side after this POST; the app's job
 * ends at handing the bytes over. */
@HiltViewModel
class UploadViewModel @Inject constructor(
    private val repository: DocumentRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow<UploadUiState>(UploadUiState.Idle)
    val uiState: StateFlow<UploadUiState> = _uiState.asStateFlow()

    fun upload(uri: Uri, contentResolver: ContentResolver, cacheDir: File) {
        _uiState.value = UploadUiState.Uploading
        viewModelScope.launch {
            try {
                val mimeType = contentResolver.getType(uri) ?: "application/octet-stream"
                val extension = if (mimeType == "application/pdf") "pdf" else "jpg"
                val tempFile = File(cacheDir, "upload_${System.currentTimeMillis()}.$extension")
                contentResolver.openInputStream(uri)?.use { input ->
                    FileOutputStream(tempFile).use { output -> input.copyTo(output) }
                }
                val document = repository.uploadDocument(tempFile, mimeType)
                tempFile.delete()
                _uiState.value = UploadUiState.Success(document.id, document.filename)
            } catch (e: Exception) {
                _uiState.value = UploadUiState.Error("Upload failed: ${e.message}")
            }
        }
    }

    fun reset() {
        _uiState.value = UploadUiState.Idle
    }
}
