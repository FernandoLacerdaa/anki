package com.anki.companion.data.api.dto

import com.squareup.moshi.Json
import com.squareup.moshi.JsonClass

@JsonClass(generateAdapter = true)
data class ConceptRefDto(
    @Json(name = "concept_id") val conceptId: String,
    val name: String,
)

/** Mirrors backend StudySpaceProgress: one subject, three counts, three short lists. */
@JsonClass(generateAdapter = true)
data class StudySpaceProgressDto(
    @Json(name = "study_space_id") val studySpaceId: String,
    val title: String,
    val progress: Float,
    @Json(name = "concept_count") val conceptCount: Int,
    val mastered: Int,
    val learning: Int,
    @Json(name = "not_started") val notStarted: Int,
    @Json(name = "up_next") val upNext: List<ConceptRefDto>,
    @Json(name = "needs_review") val needsReview: List<ConceptRefDto>,
    @Json(name = "recently_mastered") val recentlyMastered: List<ConceptRefDto>,
)
