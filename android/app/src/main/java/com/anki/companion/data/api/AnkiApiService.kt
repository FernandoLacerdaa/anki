package com.anki.companion.data.api

import com.anki.companion.data.api.dto.DocumentDto
import okhttp3.MultipartBody
import retrofit2.http.GET
import retrofit2.http.Multipart
import retrofit2.http.Part
import retrofit2.http.Path

/** Every method maps 1:1 onto an existing backend endpoint (Steps 1-4 + FINAL_STEP) — the
 * companion app adds no server-side capability of its own. */
interface AnkiApiService {

    @Multipart
    @retrofit2.http.POST("api/v1/documents")
    suspend fun uploadDocument(@Part file: MultipartBody.Part): DocumentDto

    @GET("api/v1/documents")
    suspend fun listDocuments(): List<DocumentDto>

    @GET("api/v1/documents/{id}")
    suspend fun getDocument(@Path("id") id: String): DocumentDto
}
