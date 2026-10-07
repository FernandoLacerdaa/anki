package com.anki.wearos.data.api.dto

import com.squareup.moshi.Json
import com.squareup.moshi.JsonClass

/** One day of activity. `state`: studied | rested | repaired | missed | today | before. */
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

/** Mirrors backend StreakResponse — the same data the phone's Progress tab shows. */
@JsonClass(generateAdapter = true)
data class StreakDto(
    val current: Int,
    val longest: Int,
    @Json(name = "studied_today") val studiedToday: Boolean,
    /** out | ember | blaze | gold | legend — decided server-side so every device agrees. */
    val flame: String,
    @Json(name = "rest_days") val restDays: Int,
    @Json(name = "max_rest_days") val maxRestDays: Int,
    @Json(name = "next_rest_day_in") val nextRestDayIn: Int,
    @Json(name = "next_milestone") val nextMilestone: Int?,
    @Json(name = "last_milestone") val lastMilestone: Int? = null,
    @Json(name = "daily_goal") val dailyGoal: Int,
    @Json(name = "today_lessons") val todayLessons: Int,
    @Json(name = "goal_met_today") val goalMetToday: Boolean,
    val repair: RepairOfferDto?,
    val level: LevelDto,
    val days: List<StreakDayDto>,
)

/** Only what the watch shows: whether something new was earned. The phone owns the full gallery. */
@JsonClass(generateAdapter = true)
data class AchievementDto(
    val key: String,
    val title: String,
    val tier: String,
    val new: Boolean,
)

@JsonClass(generateAdapter = true)
data class AchievementsDto(
    @Json(name = "new_count") val newCount: Int,
    val achievements: List<AchievementDto>,
)
