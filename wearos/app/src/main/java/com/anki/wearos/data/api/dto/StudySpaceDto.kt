package com.anki.wearos.data.api.dto

import com.squareup.moshi.Json
import com.squareup.moshi.JsonClass

/** Mirrors backend/app/schemas/study_space.py StudySpaceCard — the lightweight library card
 * (IMPROVEMENTS.md). Deliberately tiny: no graph, no concepts, no previews, so the library opens
 * instantly and the payload stays small. */
@JsonClass(generateAdapter = true)
data class StudySpaceCardDto(
    val id: String,
    val title: String,
    val subject: String?,
    @Json(name = "concept_count") val conceptCount: Int,
    val status: String,
    @Json(name = "last_studied_at") val lastStudiedAt: String?,
    /** 0..1 — how much of this space the student has learned, for the card's progress track.
     * Defaulted so an older backend that doesn't send it still renders (as 0). */
    val progress: Float = 0f,
    /** Which folder this space sits on, or null for unfiled. Organizational only — it never
     * affects what is taught. Defaulted so an older backend without folders still renders. */
    @Json(name = "folder_id") val folderId: String? = null,
)

/** A shelf in the library, mirroring the phone app. Organizational only. */
@JsonClass(generateAdapter = true)
data class FolderDto(
    val id: String,
    val name: String,
    @Json(name = "study_space_count") val studySpaceCount: Int,
)
