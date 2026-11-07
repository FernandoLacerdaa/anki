package com.anki.wearos.presentation.components

import retrofit2.HttpException
import java.io.IOException
import java.net.SocketTimeoutException
import java.net.UnknownHostException

/** Technical failures translated into something a person on a wrist can act on.
 *
 * The watch used to render `e.message` straight onto the screen, which produced things like
 * "Couldn't load this — Failed to connect to /10.0.2.2:8000" or "HTTP 503 Service Unavailable".
 * That is a backend error wearing a UI, and it fails the product on both counts: it means nothing
 * to the student, and it exposes the shape of the system (hosts, ports, status codes) to whoever
 * glances at the screen.
 *
 * Every failure resolves to the same three things: what happened, in plain words; one short line
 * on what to do; and whether retrying is worth offering. Nothing here is specific to an endpoint —
 * the student does not care which call failed, only whether their next tap can succeed.
 */
data class UserFacingError(
    val title: String,
    val detail: String,
    /** False for failures a retry cannot fix, so the UI doesn't offer a button that will fail
     * identically — an action that can't work is worse than no action. */
    val retryable: Boolean = true,
)

/** Maps a throwable to user-facing copy. Deliberately total: an unrecognised failure still
 * produces calm, non-technical text rather than falling through to the exception's own message. */
fun Throwable.toUserFacing(): UserFacingError = when (this) {
    is UnknownHostException, is SocketTimeoutException -> UserFacingError(
        title = "Can't reach your library",
        detail = "Check your watch's connection.",
    )

    is HttpException -> when (code()) {
        // A per-user limit: the server's own sentence says which, and when it resets. Retrying
        // now would only be refused again.
        429 -> UserFacingError(
            title = "That's enough for today",
            detail = serverDetail() ?: "You've reached your lesson limit. Come back later.",
            retryable = false,
        )
        // The backend is busy (a document is being processed) — genuinely worth retrying.
        503 -> UserFacingError(
            title = "Busy for a moment",
            detail = "Your library is still thinking. Try again shortly.",
        )
        404 -> UserFacingError(
            title = "This lesson is gone",
            detail = "Go back and pick a space again.",
            retryable = false,
        )
        in 500..599 -> UserFacingError(
            title = "Something went wrong",
            detail = "Try again in a moment.",
        )
        else -> UserFacingError(
            title = "Something went wrong",
            detail = "Go back and try again.",
            retryable = false,
        )
    }

    // Any other I/O problem: dropped Wi-Fi, Bluetooth handoff, a half-open socket.
    is IOException -> UserFacingError(
        title = "Connection lost",
        detail = "Check your watch's connection.",
    )

    else -> UserFacingError(
        title = "Something went wrong",
        detail = "Try again in a moment.",
    )
}

/** The backend's `detail` — written to be shown to a person, as with the limits. */
private fun HttpException.serverDetail(): String? = runCatching {
    val body = response()?.errorBody()?.string() ?: return null
    org.json.JSONObject(body).opt("detail") as? String
}.getOrNull()?.takeIf { it.isNotBlank() }
