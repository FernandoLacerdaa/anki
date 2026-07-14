package com.anki.companion.data.repository

import com.anki.companion.data.api.AnkiApiService
import com.anki.companion.data.api.dto.DocumentDto
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.asRequestBody
import java.io.File
import javax.inject.Inject
import javax.inject.Singleton

/** Repository pattern: the only thing between ViewModels and the network. No conflict
 * resolution / offline queueing logic lives here yet (see android/README.md limitations) —
 * this is a direct pass-through, same discipline as the Wear OS app's repository. */
@Singleton
class DocumentRepository @Inject constructor(
    private val api: AnkiApiService,
) {
    suspend fun uploadDocument(file: File, mimeType: String): DocumentDto {
        val requestBody = file.asRequestBody(mimeType.toMediaTypeOrNull())
        val part = MultipartBody.Part.createFormData("file", file.name, requestBody)
        return api.uploadDocument(part)
    }

    suspend fun listDocuments(): List<DocumentDto> = api.listDocuments()

    suspend fun getDocument(id: String): DocumentDto = api.getDocument(id)
}
