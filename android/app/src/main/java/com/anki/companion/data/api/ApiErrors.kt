package com.anki.companion.data.api

import org.json.JSONObject
import retrofit2.HttpException

/**
 * What to tell the student when a call fails.
 *
 * The backend writes its refusals as sentences meant to be shown — "You've reached your limit of 10
 * uploads in any 30 days. You can upload again in 3 days.", "That file is too big." — in the JSON
 * `detail`. Those are used as-is; anything without one (a server error, a dropped connection) falls
 * back to [fallback] or to a connection hint.
 */
fun Throwable.userMessage(fallback: String): String = when (this) {
    is HttpException -> serverDetail() ?: fallback
    is java.net.UnknownHostException, is java.net.ConnectException ->
        "Can't reach the server. Check your connection."
    is java.net.SocketTimeoutException -> "The server took too long to answer. Try again."
    else -> fallback
}

private fun HttpException.serverDetail(): String? = runCatching {
    val body = response()?.errorBody()?.string() ?: return null
    JSONObject(body).opt("detail") as? String
}.getOrNull()?.takeIf { it.isNotBlank() }
