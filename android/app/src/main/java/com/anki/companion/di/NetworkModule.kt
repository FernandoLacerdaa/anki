package com.anki.companion.di

import com.anki.companion.BuildConfig
import com.anki.companion.data.api.AnkiApiService
import com.anki.companion.data.auth.AuthInterceptor
import com.squareup.moshi.Moshi
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.moshi.MoshiConverterFactory
import java.util.concurrent.TimeUnit
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
object NetworkModule {

    // Set at build time via -PankiBaseUrl (see app/build.gradle.kts); defaults to the emulator's
    // alias for the host. Uploading a 20MB textbook over a phone connection can comfortably
    // outlast OkHttp's 10s default write timeout, so the timeouts below are sized for the job
    // this app actually does rather than left at the defaults.
    private val BASE_URL: String = BuildConfig.ANKI_BASE_URL

    @Provides
    @Singleton
    fun provideMoshi(): Moshi = Moshi.Builder().build() // adapters are generated (@JsonClass)

    @Provides
    @Singleton
    fun provideOkHttpClient(auth: AuthInterceptor): OkHttpClient = OkHttpClient.Builder()
        .addInterceptor(auth)
        .apply {
            // Request lines in Logcat help in development; a release build logs nothing.
            if (BuildConfig.DEBUG) addInterceptor(HttpLoggingInterceptor().apply { level = HttpLoggingInterceptor.Level.BASIC })
        }
        .connectTimeout(15, TimeUnit.SECONDS)
        .writeTimeout(5, TimeUnit.MINUTES)  // the upload itself: large PDFs on a weak connection
        .readTimeout(60, TimeUnit.SECONDS)
        .build()

    @Provides
    @Singleton
    fun provideRetrofit(client: OkHttpClient, moshi: Moshi): Retrofit = Retrofit.Builder()
        .baseUrl(BASE_URL)
        .client(client)
        .addConverterFactory(MoshiConverterFactory.create(moshi))
        .build()

    @Provides
    @Singleton
    fun provideAnkiApiService(retrofit: Retrofit): AnkiApiService = retrofit.create(AnkiApiService::class.java)
}
