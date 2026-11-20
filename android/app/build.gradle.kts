plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.google.dagger.hilt.android")
    id("com.google.devtools.ksp")
    id("org.jetbrains.kotlin.plugin.compose")
}

// Release signing and the production server come from ~/.gradle/gradle.properties (or -P flags),
// never from this repo. See README "Releasing to Google Play".
fun prop(name: String): String? = (project.findProperty(name) as String?)?.takeIf { it.isNotBlank() }

val buildingRelease = gradle.startParameter.taskNames.any { it.contains("Release", ignoreCase = true) }

android {
    namespace = "com.anki.companion"
    compileSdk = 36

    defaultConfig {
        // Permanent once uploaded to Google Play, and shared by the phone and watch apps so both
        // ship in one store listing (they need different versionCodes per release). The Kotlin
        // package (`namespace`) stays as it was: users never see it.
        applicationId = "com.palmful.app"
        minSdk = 26
        // Google Play: new apps and updates must target Android 16 (API 36) from Aug 31, 2026.
        targetSdk = 36
        // Every upload to Play needs a higher versionCode: -PankiVersionCode=2 -PankiVersionName=1.0.1
        versionCode = prop("ankiVersionCode")?.toInt() ?: 1
        versionName = prop("ankiVersionName") ?: "1.0.0"

        // Where the backend lives, as a build-time setting rather than a constant in Kotlin.
        // The default is the Android emulator's alias for the host running `docker compose up`;
        // a real phone cannot reach that and needs the backend machine's LAN address:
        //
        //   ./gradlew :app:assembleDebug -PankiBaseUrl=http://192.168.1.20:8000/
        //
        // A runtime Settings screen is the better answer for anyone who isn't the developer, and
        // is a documented gap rather than something this pass invented.
        val ankiBaseUrl = prop("ankiBaseUrl") ?: "http://10.0.2.2:8000/"
        buildConfigField("String", "ANKI_BASE_URL", "\"$ankiBaseUrl\"")
    }

    signingConfigs {
        create("release") {
            prop("ankiKeystore")?.let { storeFile = file(it) }
            storePassword = prop("ankiKeystorePassword")
            keyAlias = prop("ankiKeyAlias")
            keyPassword = prop("ankiKeyPassword")
        }
    }

    buildTypes {
        release {
            // R8: strips unused code and resources — a smaller download and a faster cold start.
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            if (prop("ankiKeystore") != null) signingConfig = signingConfigs.getByName("release")

            // A release talks to the production server over HTTPS, and nothing else: the release
            // network config refuses cleartext, so an http:// address would only fail on users' phones.
            val releaseUrl = prop("ankiReleaseBaseUrl") ?: "https://invalid.example/"
            if (buildingRelease && !releaseUrl.startsWith("https://")) {
                throw GradleException("ankiReleaseBaseUrl must be an https:// address, got $releaseUrl")
            }
            if (buildingRelease && prop("ankiReleaseBaseUrl") == null) {
                throw GradleException("Set ankiReleaseBaseUrl=https://your-server/ to build a release")
            }
            buildConfigField("String", "ANKI_BASE_URL", "\"$releaseUrl\"")
        }
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

kotlin {
    compilerOptions { jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17) }
}

dependencies {
    implementation("androidx.core:core-ktx:1.16.0")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.9.2")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.9.2")
    implementation("androidx.activity:activity-compose:1.10.1")

    implementation(platform("androidx.compose:compose-bom:2025.08.00"))
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.navigation:navigation-compose:2.9.3")

    // Networking — same backend contract as the watch app; the phone additionally uploads
    // multipart files (documents/images), which the watch never does.
    implementation("com.squareup.retrofit2:retrofit:2.11.0")
    implementation("com.squareup.retrofit2:converter-moshi:2.11.0")
    // Adapters generated at compile time (@JsonClass) instead of Moshi's reflection adapter: no
    // kotlin-reflect in the APK, a faster first request, and nothing for R8 to strip by mistake.
    implementation("com.squareup.moshi:moshi:1.15.2")
    ksp("com.squareup.moshi:moshi-kotlin-codegen:1.15.2")
    implementation("com.squareup.okhttp3:logging-interceptor:4.12.0")

    // DI + Repository pattern (MVVM), matching FINAL_STEP Part 3's explicit architecture ask.
    implementation("com.google.dagger:hilt-android:2.57.2")
    ksp("com.google.dagger:hilt-android-compiler:2.57.2")
    implementation("androidx.hilt:hilt-navigation-compose:1.2.0")


    testImplementation("junit:junit:4.13.2")
    androidTestImplementation("androidx.compose.ui:ui-test-junit4")
    debugImplementation("androidx.compose.ui:ui-tooling")
}
