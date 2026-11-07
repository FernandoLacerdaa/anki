package com.anki.companion.data.api.dto

import com.squareup.moshi.Json

data class SignUpRequest(
    val email: String,
    val password: String,
    @Json(name = "display_name") val displayName: String?,
    val device: String = "phone",
)

data class SignInRequest(val email: String, val password: String, val device: String = "phone")

data class UserDto(val id: String, val email: String, @Json(name = "display_name") val displayName: String?)

data class SessionDto(val token: String, val user: UserDto)

data class UsageDto(
    val used: Int,
    /** 0 means unlimited. */
    val limit: Int,
    @Json(name = "window_days") val windowDays: Int,
    @Json(name = "next_free_at") val nextFreeAt: String?,
)

data class LimitsDto(val uploads: UsageDto, val lessons: UsageDto, @Json(name = "max_upload_mb") val maxUploadMb: Int)

data class AccountDto(
    val id: String,
    val email: String,
    @Json(name = "display_name") val displayName: String?,
    val limits: LimitsDto,
)

data class DeviceDto(
    val id: String,
    val device: String,
    @Json(name = "last_used_at") val lastUsedAt: String,
    val current: Boolean,
)

data class WatchCodeRequest(val code: String)

data class PasswordChangeRequest(
    @Json(name = "current_password") val currentPassword: String,
    @Json(name = "new_password") val newPassword: String,
)

data class AccountDeleteRequest(val password: String)

data class PasswordForgotRequest(val email: String)

data class PasswordResetRequest(
    val email: String,
    val code: String,
    @Json(name = "new_password") val newPassword: String,
    val device: String = "phone",
)
