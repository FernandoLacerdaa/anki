package com.anki.companion.data.api

import com.anki.companion.data.api.dto.AchievementsDto
import com.anki.companion.data.api.dto.CreateFolderRequest
import com.anki.companion.data.api.dto.DailyGoalRequest
import com.anki.companion.data.api.dto.DocumentDto
import com.anki.companion.data.api.dto.FolderDto
import com.anki.companion.data.api.dto.MoveToFolderRequest
import com.anki.companion.data.api.dto.StudySpaceCardDto
import com.anki.companion.data.api.dto.StreakDto
import com.anki.companion.data.api.dto.StudySpaceProgressDto
import okhttp3.MultipartBody
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.DELETE
import retrofit2.http.GET
import retrofit2.http.PUT
import retrofit2.http.POST
import retrofit2.http.Multipart
import retrofit2.http.Part
import retrofit2.http.Path

/** Every method maps 1:1 onto an existing backend endpoint (Steps 1-4 + FINAL_STEP) — the
 * companion app adds no server-side capability of its own. */
interface AnkiApiService {

    /** `folderId` files the new Study Space as part of the same request; null leaves it unfiled.
     * A null @Part is omitted from the request entirely, which the backend reads as "no folder". */
    @Multipart
    @retrofit2.http.POST("api/v1/documents")
    suspend fun uploadDocument(
        @Part file: MultipartBody.Part,
        @Part("folder_id") folderId: okhttp3.RequestBody?,
    ): DocumentDto

    @GET("api/v1/documents")
    suspend fun listDocuments(): List<DocumentDto>

    @GET("api/v1/documents/{id}")
    suspend fun getDocument(@Path("id") id: String): DocumentDto

    // --- The library, as Study Spaces rather than raw documents ---

    @GET("api/v1/study-spaces")
    suspend fun listStudySpaces(): List<StudySpaceCardDto>

    /** Safe deletion: 202 immediately, the heavy purge runs server-side. */
    @DELETE("api/v1/study-spaces/{id}")
    suspend fun deleteStudySpace(@Path("id") id: String): Response<Unit>

    /** The study streak. `tz` is the device's IANA zone, so days end at the student's midnight. */
    @GET("api/v1/streak")
    suspend fun getStreak(@retrofit2.http.Query("tz") tz: String): StreakDto

    /** Lessons per day that close the goal ring — one of 1, 3, 5, 10. */
    @PUT("api/v1/streak/goal")
    suspend fun setDailyGoal(@Body request: DailyGoalRequest): DailyGoalRequest

    /** Every achievement, with progress toward the locked ones. Also records newly earned ones. */
    @GET("api/v1/achievements")
    suspend fun getAchievements(@retrofit2.http.Query("tz") tz: String): AchievementsDto

    /** The new achievements have been celebrated — on any device, so don't celebrate them again. */
    @POST("api/v1/achievements/seen")
    suspend fun markAchievementsSeen(): Response<Unit>

    /** One subject's progress — the data behind the Progress tab. */
    @GET("api/v1/study-spaces/{id}/progress")
    suspend fun getProgress(@Path("id") id: String): StudySpaceProgressDto

    @PUT("api/v1/study-spaces/{id}/folder")
    suspend fun moveToFolder(@Path("id") id: String, @Body request: MoveToFolderRequest): StudySpaceCardDto

    // --- Folders (organizational only) ---

    @GET("api/v1/folders")
    suspend fun listFolders(): List<FolderDto>

    @POST("api/v1/folders")
    suspend fun createFolder(@Body request: CreateFolderRequest): FolderDto

    /** Removes the shelf; its spaces survive, unfiled. */
    @DELETE("api/v1/folders/{id}")
    suspend fun deleteFolder(@Path("id") id: String): Response<Unit>
}
