package com.anki.wearos.di

import com.anki.wearos.data.api.AnkiApiService
import com.squareup.moshi.Moshi
import com.squareup.moshi.kotlin.reflect.KotlinJsonAdapterFactory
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

    // Set to the Mac's LAN IP (found via `ipconfig getifaddr en0`) so a physical watch on the
    // same Wi-Fi can reach `docker compose up`'s backend. 10.0.2.2 (the emulator-only alias)
    // won't work here — this should eventually move to the Settings screen's DataStore-backed
    // value (see wearos/README.md's limitations), but is hardcoded for this first real test.
    private const val BASE_URL = "http://192.168.1.15:8000/"

    @Provides
    @Singleton
    fun provideMoshi(): Moshi = Moshi.Builder().add(KotlinJsonAdapterFactory()).build()

    @Provides
    @Singleton
    fun provideOkHttpClient(): OkHttpClient = OkHttpClient.Builder()
        .addInterceptor(HttpLoggingInterceptor().apply { level = HttpLoggingInterceptor.Level.BASIC })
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
