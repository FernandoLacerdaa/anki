package com.anki.companion.data.api.dto

import com.squareup.moshi.Json
import com.squareup.moshi.JsonClass

/** Mirrors backend/app/schemas/folder.py. A shelf in the library — organizational only; it has no
 * bearing on what the watch teaches. */
@JsonClass(generateAdapter = true)
data class FolderDto(
    val id: String,
    val name: String,
    @Json(name = "study_space_count") val studySpaceCount: Int,
)

@JsonClass(generateAdapter = true)
data class CreateFolderRequest(val name: String)

/** `null` unfiles the space. It never deletes anything. */
@JsonClass(generateAdapter = true)
data class MoveToFolderRequest(@Json(name = "folder_id") val folderId: String?)

/** The library card the phone shows, mirroring StudySpaceCard. */
@JsonClass(generateAdapter = true)
data class StudySpaceCardDto(
    val id: String,
    val title: String,
    val subject: String?,
    @Json(name = "concept_count") val conceptCount: Int,
    val status: String,
    @Json(name = "folder_id") val folderId: String?,
    val progress: Float = 0f,
)
