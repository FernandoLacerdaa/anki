package com.anki.wearos.data.repository

import com.anki.wearos.data.api.AnkiApiService
import com.anki.wearos.data.api.dto.DashboardSummaryDto
import com.anki.wearos.data.api.dto.InteractionRequestDto
import com.anki.wearos.data.api.dto.InteractionResponseDto
import com.anki.wearos.data.api.dto.NotificationDto
import com.anki.wearos.data.api.dto.SkipResponseDto
import com.anki.wearos.data.api.dto.StudySpaceCardDto
import javax.inject.Inject
import javax.inject.Singleton

/** Repository pattern: the ONLY thing between ViewModels and the network. Contains zero
 * decision logic — no scheduling, no scoring, no "which content is best." That intelligence
 * lives entirely in the backend (Learning Orchestrator + Teacher Agent); this is a pass-through
 * so ViewModels never talk to Retrofit directly. */
@Singleton
class LearningRepository @Inject constructor(
    private val api: AnkiApiService,
) {
    suspend fun generateNotification(): NotificationDto = api.generateNotification()

    suspend fun getQueuedNotifications(): List<NotificationDto> = api.getQueuedNotifications()

    suspend fun getNotification(id: String): NotificationDto = api.getNotification(id)

    suspend fun interact(notificationId: String, interactionType: String): InteractionResponseDto =
        api.interact(notificationId, InteractionRequestDto(interactionType))

    suspend fun skip(notificationId: String): SkipResponseDto = api.skip(notificationId)

    suspend fun listStudySpaces(): List<StudySpaceCardDto> = api.listStudySpaces()

    suspend fun nextInSpace(studySpaceId: String): NotificationDto = api.nextInSpace(studySpaceId)

    suspend fun deleteStudySpace(studySpaceId: String) {
        api.deleteStudySpace(studySpaceId)
    }

    suspend fun getDashboardSummary(): DashboardSummaryDto = api.getDashboardSummary()
}
