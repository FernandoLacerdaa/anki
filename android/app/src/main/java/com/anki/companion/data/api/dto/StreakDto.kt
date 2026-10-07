package com.anki.companion.data.api.dto

import com.squareup.moshi.Json
import com.squareup.moshi.JsonClass

/** One day in the activity strip. `state`: studied | rested | repaired | missed | today | before. */
@JsonClass(generateAdapter = true)
data class StreakDayDto(
    val date: String,
    val state: String,
    val count: Int,
)

/** Yesterday broke the streak; `needed` lessons today bring `atStake` days back. */
@JsonClass(generateAdapter = true)
data class RepairOfferDto(
    @Json(name = "at_stake") val atStake: Int,
    val needed: Int,
    val done: Int,
)

@JsonClass(generateAdapter = true)
data class LevelDto(
    val level: Int,
    val title: String,
    val xp: Int,
    val progress: Float,
    @Json(name = "xp_to_next") val xpToNext: Int,
)

/** The whole habit card in one response: streak, flame tier, daily goal ring, repair, level. */
@JsonClass(generateAdapter = true)
data class StreakDto(
    val current: Int,
    val longest: Int,
    @Json(name = "studied_today") val studiedToday: Boolean,
    /** out | ember | blaze | gold | legend — decided server-side so every client agrees. */
    val flame: String,
    @Json(name = "rest_days") val restDays: Int,
    @Json(name = "max_rest_days") val maxRestDays: Int,
    @Json(name = "next_rest_day_in") val nextRestDayIn: Int,
    @Json(name = "last_milestone") val lastMilestone: Int?,
    @Json(name = "next_milestone") val nextMilestone: Int?,
    @Json(name = "daily_goal") val dailyGoal: Int,
    @Json(name = "daily_goal_label") val dailyGoalLabel: String,
    @Json(name = "today_lessons") val todayLessons: Int,
    @Json(name = "goal_met_today") val goalMetToday: Boolean,
    val repair: RepairOfferDto?,
    val level: LevelDto,
    val days: List<StreakDayDto>,
)

@JsonClass(generateAdapter = true)
data class DailyGoalRequest(
    @Json(name = "daily_goal") val dailyGoal: Int,
)

@JsonClass(generateAdapter = true)
data class AchievementDto(
    val key: String,
    val title: String,
    val description: String,
    /** learning | streak | habit */
    val category: String,
    /** bronze | silver | gold */
    val tier: String,
    val unlocked: Boolean,
    /** Earned and not yet celebrated on any device. */
    val new: Boolean,
    val value: Int,
    val threshold: Int,
    val progress: Float,
)

@JsonClass(generateAdapter = true)
data class AchievementsDto(
    @Json(name = "unlocked_count") val unlockedCount: Int,
    val total: Int,
    @Json(name = "new_count") val newCount: Int,
    val achievements: List<AchievementDto>,
)
