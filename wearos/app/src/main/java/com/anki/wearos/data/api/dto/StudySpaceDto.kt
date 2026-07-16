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
    val difficulty: String?,
    @Json(name = "concept_count") val conceptCount: Int,
    val status: String,
    @Json(name = "last_studied_at") val lastStudiedAt: String?,
)
