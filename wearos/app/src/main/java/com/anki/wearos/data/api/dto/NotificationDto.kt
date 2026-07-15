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
    /** The teaching strategy behind this explanation (intuition, derivation, hidden_assumption…).
     * Shown to the student so Skip's promise of a genuinely different angle is visible, not just
     * asserted. Null for content generated before strategies existed. */
    val strategy: String? = null,
    val reason: Map<String, Any?>,
    @Json(name = "created_at") val createdAt: String,
)

@JsonClass(generateAdapter = true)
data class TeachingBlockDto(
    @Json(name = "block_type") val blockType: String,
    val content: String,
    /** Display notation for mathematical blocks, as LaTeX. Null for prose blocks. The watch has
     * no typesetting engine, so this is rendered verbatim in a monospace style — which is still
     * strictly more than the student got before, when the notation never left the backend. */
    val latex: String? = null,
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

/** Mirrors backend SkipResponse. `exhausted` is a real outcome, not an error: the material has
 * no further unseen angle to offer, and the UI says so rather than pretending otherwise. */
@JsonClass(generateAdapter = true)
data class SkipResponseDto(
    @Json(name = "notification_id") val notificationId: String,
    val status: String,
    @Json(name = "next_notification_id") val nextNotificationId: String?,
    @Json(name = "next_strategy") val nextStrategy: String?,
    @Json(name = "previous_strategy") val previousStrategy: String?,
    val exhausted: Boolean = false,
)
