package com.anki.wearos.data.api.dto

import com.squareup.moshi.Json
import com.squareup.moshi.JsonClass

/** Mirrors backend/app/schemas/notification.py exactly — the watch never reshapes or
 * reinterprets this, it only renders it. */
@JsonClass(generateAdapter = true)
data class NotificationDto(
    val id: String,
    val status: String,
    @Json(name = "concept_id") val conceptId: String,
    @Json(name = "content_type") val contentType: String,
    val headline: String,
    val blocks: List<TeachingBlockDto>,
    val grounding: String,
    val reason: Map<String, Any?>,
    @Json(name = "created_at") val createdAt: String,
)

@JsonClass(generateAdapter = true)
data class TeachingBlockDto(
    @Json(name = "block_type") val blockType: String,
    val content: String,
)

@JsonClass(generateAdapter = true)
data class InteractionRequestDto(
    @Json(name = "interaction_type") val interactionType: String,
)

@JsonClass(generateAdapter = true)
data class InteractionResponseDto(
    @Json(name = "notification_id") val notificationId: String,
    val status: String,
    @Json(name = "follow_up_notification_id") val followUpNotificationId: String?,
)
