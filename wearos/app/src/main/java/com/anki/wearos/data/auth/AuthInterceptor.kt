package com.anki.wearos.data.auth

import okhttp3.Interceptor
import okhttp3.Response
import javax.inject.Inject
import javax.inject.Singleton

/** Adds the watch's token to every request; a 401 on a signed request means the session is over,
 * so the token is dropped and the app goes back to showing a pairing code. */
@Singleton
class AuthInterceptor @Inject constructor(private val session: WatchSession) : Interceptor {

    override fun intercept(chain: Interceptor.Chain): Response {
        val token = session.token
        val request = if (token != null) {
            chain.request().newBuilder().header("Authorization", "Bearer $token").build()
        } else {
            chain.request()
        }
        val response = chain.proceed(request)
        if (response.code == 401 && token != null && token == session.token) session.clear()
        return response
    }
}
