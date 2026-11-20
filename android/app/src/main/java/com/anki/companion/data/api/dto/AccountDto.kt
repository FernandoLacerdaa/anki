package com.anki.companion.data.api.dto

import com.squareup.moshi.JsonClass
import com.squareup.moshi.Json

@JsonClass(generateAdapter = true)
data class SignUpRequest(
    val email: String,
    val password: String,
    @Json(name = "display_name") val displayName: String?,
    val device: String = "phone",
)

@JsonClass(generateAdapter = true)
data class SignInRequest(val email: String, val password: String, val device: String = "phone")

@JsonClass(generateAdapter = true)
data class UserDto(
    val id: String,
    val email: String,
    @Json(name = "display_name") val displayName: String?,
    @Json(name = "email_verified") val emailVerified: Boolean = false,
)

@JsonClass(generateAdapter = true)
data class SessionDto(val token: String, val user: UserDto)

@JsonClass(generateAdapter = true)
data class UsageDto(
    val used: Int,
    /** 0 means unlimited. */
    val limit: Int,
    @Json(name = "window_days") val windowDays: Int,
    @Json(name = "next_free_at") val nextFreeAt: String?,
)

@JsonClass(generateAdapter = true)
data class LimitsDto(val uploads: UsageDto, val lessons: UsageDto, @Json(name = "max_upload_mb") val maxUploadMb: Int)

@JsonClass(generateAdapter = true)
data class AccountDto(
    val id: String,
    val email: String,
    @Json(name = "display_name") val displayName: String?,
    @Json(name = "email_verified") val emailVerified: Boolean = false,
    val limits: LimitsDto,
    @Json(name = "support_email") val supportEmail: String? = null,
)

@JsonClass(generateAdapter = true)
data class DeviceDto(
    val id: String,
    val device: String,
    @Json(name = "last_used_at") val lastUsedAt: String,
    val current: Boolean,
)

@JsonClass(generateAdapter = true)
data class WatchCodeRequest(val code: String)

@JsonClass(generateAdapter = true)
data class PasswordChangeRequest(
    @Json(name = "current_password") val currentPassword: String,
    @Json(name = "new_password") val newPassword: String,
)

@JsonClass(generateAdapter = true)
data class AccountDeleteRequest(val password: String)

@JsonClass(generateAdapter = true)
data class PasswordForgotRequest(val email: String)

@JsonClass(generateAdapter = true)
data class PasswordResetRequest(
    val email: String,
    val code: String,
    @Json(name = "new_password") val newPassword: String,
    val device: String = "phone",
)

@JsonClass(generateAdapter = true)
data class EmailChangeRequest(@Json(name = "new_email") val newEmail: String, val password: String)

@JsonClass(generateAdapter = true)
data class EmailCodeRequest(val code: String)

/** `status` is "verified" (the current address is confirmed) or "changed" (moved to `email`). */
@JsonClass(generateAdapter = true)
data class EmailCodeResult(val status: String, val email: String)

@JsonClass(generateAdapter = true)
data class ProfileUpdateRequest(@Json(name = "display_name") val displayName: String?)
