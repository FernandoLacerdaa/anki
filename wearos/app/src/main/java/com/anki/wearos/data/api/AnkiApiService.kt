package com.anki.wearos.data.api

import com.anki.wearos.data.api.dto.AchievementsDto
import com.anki.wearos.data.api.dto.FolderDto
import com.anki.wearos.data.api.dto.InteractionRequestDto
import com.anki.wearos.data.api.dto.InteractionResponseDto
import com.anki.wearos.data.api.dto.NotificationDto
import com.anki.wearos.data.api.dto.SkipResponseDto
import com.anki.wearos.data.api.dto.StreakDto
import com.anki.wearos.data.api.dto.StudySpaceCardDto
import retrofit2.http.Body
import retrofit2.http.DELETE
import retrofit2.http.GET
import retrofit2.http.POST
import retrofit2.http.Path

/** Every method here maps 1:1 onto an existing backend endpoint — the watch adds no server-side
 * capability, it only calls what already exists.
 *
 * Every teaching call is addressed to ONE Study Space (NEW_STRUCTURE.MD §20). The account-wide
 * entry points are gone rather than unused: `POST /notifications/generate` (teach me anything from
 * anywhere), `GET /notifications/queued` (a global feed) and `GET /dashboard/summary` (aggregate
 * stats across every subject) all described a product where uploads share one knowledge base. The
 * watch now enters a subject and stays inside it. */
interface AnkiApiService {

    @GET("api/v1/notifications/{id}")
    suspend fun getNotification(@Path("id") id: String): NotificationDto

    @POST("api/v1/notifications/{id}/interact")
    suspend fun interact(@Path("id") id: String, @Body request: InteractionRequestDto): InteractionResponseDto

    /** "Not this — teach me the same material a different way." The backend guarantees the next
     * explanation uses a different teaching strategy; the watch just asks. */
    @POST("api/v1/notifications/{id}/skip")
    suspend fun skip(@Path("id") id: String): SkipResponseDto

    // --- Study Spaces (IMPROVEMENTS.md) ---

    /** The study streak. `tz` is the watch's IANA zone, so days end at the student's midnight. */
    @GET("api/v1/streak")
    suspend fun getStreak(@retrofit2.http.Query("tz") tz: String): StreakDto

    /** Achievements; the watch reads only whether any are new. Celebrating them is the phone's job. */
    @GET("api/v1/achievements")
    suspend fun getAchievements(@retrofit2.http.Query("tz") tz: String): AchievementsDto

    /** Shelves, so the watch library is organized exactly like the phone's. */
    @GET("api/v1/folders")
    suspend fun listFolders(): List<FolderDto>

    /** The Study Library — one lightweight card per space. The watch's home screen. */
    @GET("api/v1/study-spaces")
    suspend fun listStudySpaces(): List<StudySpaceCardDto>

    /** "Teach me next, inside THIS space." Serves a precomputed opportunity — instant, no LLM. */
    @POST("api/v1/study-spaces/{id}/next")
    suspend fun nextInSpace(@Path("id") id: String): NotificationDto

    /** Safe deletion — returns 202 immediately; the backend purges asynchronously. */
    @DELETE("api/v1/study-spaces/{id}")
    suspend fun deleteStudySpace(@Path("id") id: String): retrofit2.Response<Unit>
}
