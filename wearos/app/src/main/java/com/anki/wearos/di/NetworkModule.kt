package com.anki.wearos.di

import com.anki.wearos.BuildConfig
import com.anki.wearos.data.api.AnkiApiService
import com.anki.wearos.data.auth.AuthInterceptor
import com.squareup.moshi.Moshi
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.moshi.MoshiConverterFactory
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
object NetworkModule {

    // Set at build time via -PankiBaseUrl (see app/build.gradle.kts) — the same flag the phone
    // companion takes, so both clients are pointed at the backend with one value. This was a
    // hardcoded LAN IP, which goes stale every time DHCP reassigns the developer's machine and
    // fails with no useful error on the watch. A runtime Settings screen is still the right answer
    // for a non-developer; see wearos/README.md.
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
