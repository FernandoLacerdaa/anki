package com.anki.companion.data.auth

import android.content.Context
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import javax.inject.Inject
import javax.inject.Singleton

sealed interface SessionState {
    data object SignedOut : SessionState
    data class SignedIn(val email: String) : SessionState
}

/**
 * The signed-in session: the token the backend handed out, and the email it belongs to.
 *
 * Kept in the app's private SharedPreferences, which no other app can read. The token is revocable
 * from the server (sign out, a password change, "sign out this device"), and the moment any request
 * comes back 401 [AuthInterceptor] calls [clear], so [state] flips to SignedOut and the app returns
 * to the sign-in screen by itself — no screen has to handle "your session ended".
 */
@Singleton
class SessionStore @Inject constructor(@ApplicationContext context: Context) {

    private val prefs = context.getSharedPreferences("anki.session", Context.MODE_PRIVATE)

    private val _state = MutableStateFlow(read())
    val state: StateFlow<SessionState> = _state.asStateFlow()

    /** Read on every request by the interceptor — a plain field, no I/O. */
    @Volatile
    var token: String? = prefs.getString(KEY_TOKEN, null)
        private set

    fun save(token: String, email: String) {
        prefs.edit().putString(KEY_TOKEN, token).putString(KEY_EMAIL, email).apply()
        this.token = token
        _endedBecause.value = null
        _state.value = SessionState.SignedIn(email)
    }

    /** Why the last session ended, when it wasn't the student's own choice — shown once on the
     * sign-in screen, so being bounced there isn't a mystery. Cleared when they sign in again. */
    private val _endedBecause = MutableStateFlow<String?>(null)
    val endedBecause: StateFlow<String?> = _endedBecause.asStateFlow()

    fun clear(reason: String? = null) {
        prefs.edit().clear().apply()
        token = null
        _endedBecause.value = reason
        _state.value = SessionState.SignedOut
    }

    /** The account moved to a new email; the token is unchanged. */
    fun updateEmail(email: String) {
        val current = token ?: return
        save(current, email)
    }

    private fun read(): SessionState {
        val email = prefs.getString(KEY_EMAIL, null)
        return if (prefs.getString(KEY_TOKEN, null) != null && email != null) SessionState.SignedIn(email) else SessionState.SignedOut
    }

    private companion object {
        const val KEY_TOKEN = "token"
        const val KEY_EMAIL = "email"
    }
}
