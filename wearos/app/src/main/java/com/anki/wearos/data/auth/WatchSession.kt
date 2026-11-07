package com.anki.wearos.data.auth

import android.content.Context
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import javax.inject.Inject
import javax.inject.Singleton

/**
 * The watch's own session token — never typed, only received: the phone confirms the code the
 * watch shows, and the watch collects a token of its own (see PairingViewModel).
 *
 * Stored in the app's private SharedPreferences. [AuthInterceptor] clears it on a 401 (signed out
 * from the phone, a password change, expiry), which flips [signedIn] and puts the pairing screen
 * back up by itself.
 */
@Singleton
class WatchSession @Inject constructor(@ApplicationContext context: Context) {

    private val prefs = context.getSharedPreferences("anki.session", Context.MODE_PRIVATE)

    @Volatile
    var token: String? = prefs.getString(KEY_TOKEN, null)
        private set

    private val _signedIn = MutableStateFlow(token != null)
    val signedIn: StateFlow<Boolean> = _signedIn.asStateFlow()

    fun save(token: String) {
        prefs.edit().putString(KEY_TOKEN, token).apply()
        this.token = token
        _signedIn.value = true
    }

    fun clear() {
        prefs.edit().remove(KEY_TOKEN).apply()
        token = null
        _signedIn.value = false
    }

    private companion object {
        const val KEY_TOKEN = "token"
    }
}
