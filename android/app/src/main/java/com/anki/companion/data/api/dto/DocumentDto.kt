package com.anki.companion.data.api.dto

import com.squareup.moshi.Json
import com.squareup.moshi.JsonClass

/** Mirrors backend/app/schemas/document.py's DocumentResponse exactly. */
@JsonClass(generateAdapter = true)
data class DocumentDto(
    val id: String,
    val filename: String,
    val status: String, // uploaded -> processing -> processed | error
    @Json(name = "uploaded_at") val uploadedAt: String,
)
