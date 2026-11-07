package com.anki.wearos.data.api.dto

import com.squareup.moshi.Json

data class PairingStartDto(
    val code: String,
    @Json(name = "poll_secret") val pollSecret: String,
    @Json(name = "interval_seconds") val intervalSeconds: Int,
)

data class PairingPollRequest(@Json(name = "poll_secret") val pollSecret: String)

data class PairingPollDto(
    /** "pending" | "paired" | "expired" */
    val status: String,
    val token: String? = null,
)
