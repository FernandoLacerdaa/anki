package com.anki.companion.data.auth

import okhttp3.Interceptor
import okhttp3.Response
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Signs every request in, and signs the app out when the server says the session is over.
 *
 * A 401 on a request that carried a token means it was signed out elsewhere, expired, or the
 * password changed — in every case the right response is the sign-in screen, which clearing the
 * store produces. A 401 from the sign-in call itself is just a wrong password and is left to the
 * sign-in screen to show.
 */
@Singleton
class AuthInterceptor @Inject constructor(private val session: SessionStore) : Interceptor {

    override fun intercept(chain: Interceptor.Chain): Response {
        val token = session.token
        val request = if (token != null) {
            chain.request().newBuilder().header("Authorization", "Bearer $token").build()
        } else {
            chain.request()
        }
        val response = chain.proceed(request)
        if (response.code == 401 && token != null && token == session.token) {
            session.clear(reason = "You were signed out — your password changed, this device was removed, or it wasn't used for a while. Sign in again.")
        }
        return response
    }
}
