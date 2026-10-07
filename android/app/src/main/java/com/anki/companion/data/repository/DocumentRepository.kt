package com.anki.companion.data.repository

import com.anki.companion.data.api.AnkiApiService
import com.anki.companion.data.api.dto.CreateFolderRequest
import com.anki.companion.data.api.dto.DocumentDto
import com.anki.companion.data.api.dto.FolderDto
import com.anki.companion.data.api.dto.MoveToFolderRequest
import com.anki.companion.data.api.dto.StudySpaceCardDto
import com.anki.companion.data.api.dto.AchievementsDto
import com.anki.companion.data.api.dto.DailyGoalRequest
import com.anki.companion.data.api.dto.StreakDto
import com.anki.companion.data.api.dto.StudySpaceProgressDto
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.asRequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.File
import javax.inject.Inject
import javax.inject.Singleton

/** Repository pattern: the only thing between ViewModels and the network. No conflict
 * resolution / offline queueing logic lives here yet (see android/README.md limitations) —
 * this is a direct pass-through, same discipline as the Wear OS app's repository. */
@Singleton
class DocumentRepository @Inject constructor(
    private val api: AnkiApiService,
) {
    suspend fun uploadDocument(file: File, mimeType: String, folderId: String? = null): DocumentDto {
        val requestBody = file.asRequestBody(mimeType.toMediaTypeOrNull())
        val part = MultipartBody.Part.createFormData("file", file.name, requestBody)
        val folder = folderId?.toRequestBody("text/plain".toMediaTypeOrNull())
        return api.uploadDocument(part, folder)
    }

    suspend fun listDocuments(): List<DocumentDto> = api.listDocuments()

    suspend fun getDocument(id: String): DocumentDto = api.getDocument(id)

    suspend fun listStudySpaces(): List<StudySpaceCardDto> = api.listStudySpaces()

    suspend fun getProgress(studySpaceId: String): StudySpaceProgressDto = api.getProgress(studySpaceId)

    /** Sends the device's own timezone: the server can't know where midnight is for this student,
     * and cutting days in UTC would break a streak for anyone studying late in the evening. */
    suspend fun getStreak(): StreakDto = api.getStreak(java.util.TimeZone.getDefault().id)

    suspend fun setDailyGoal(goal: Int) {
        api.setDailyGoal(DailyGoalRequest(goal))
    }

    /** Same zone as the streak: "early bird" and "night owl" are the student's local hours. */
    suspend fun getAchievements(): AchievementsDto = api.getAchievements(java.util.TimeZone.getDefault().id)

    suspend fun markAchievementsSeen() {
        api.markAchievementsSeen()
    }

    suspend fun deleteStudySpace(id: String) {
        api.deleteStudySpace(id)
    }

    suspend fun moveToFolder(spaceId: String, folderId: String?): StudySpaceCardDto =
        api.moveToFolder(spaceId, MoveToFolderRequest(folderId))

    suspend fun listFolders(): List<FolderDto> = api.listFolders()

    suspend fun createFolder(name: String): FolderDto = api.createFolder(CreateFolderRequest(name))

    suspend fun deleteFolder(id: String) {
        api.deleteFolder(id)
    }
}
