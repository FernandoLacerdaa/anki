package com.anki.wearos.data.api

import com.anki.wearos.data.api.dto.DashboardSummaryDto
import com.anki.wearos.data.api.dto.InteractionRequestDto
import com.anki.wearos.data.api.dto.InteractionResponseDto
import com.anki.wearos.data.api.dto.NotificationDto
import com.anki.wearos.data.api.dto.SkipResponseDto
import retrofit2.http.Body
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Path

/** Every method here maps 1:1 onto an existing backend endpoint (Steps 1-4 + FINAL_STEP Parts
 * 4-6) — the watch adds no new server-side capability, it only calls what already exists. */
interface AnkiApiService {

    @POST("api/v1/notifications/generate")
    suspend fun generateNotification(): NotificationDto

    @GET("api/v1/notifications/queued")
    suspend fun getQueuedNotifications(): List<NotificationDto>

    @GET("api/v1/notifications/{id}")
    suspend fun getNotification(@Path("id") id: String): NotificationDto

    @POST("api/v1/notifications/{id}/interact")
    suspend fun interact(@Path("id") id: String, @Body request: InteractionRequestDto): InteractionResponseDto

    /** "Not this — teach me the same material a different way." The backend guarantees the next
     * explanation uses a different teaching strategy; the watch just asks. */
    @POST("api/v1/notifications/{id}/skip")
    suspend fun skip(@Path("id") id: String): SkipResponseDto

    @GET("api/v1/dashboard/summary")
    suspend fun getDashboardSummary(): DashboardSummaryDto
}
