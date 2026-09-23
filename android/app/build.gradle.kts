plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.google.dagger.hilt.android")
    id("com.google.devtools.ksp")
}

android {
    namespace = "com.anki.companion"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.anki.companion"
        minSdk = 26
        targetSdk = 34
        versionCode = 1
        versionName = "0.1.0"

        // Where the backend lives, as a build-time setting rather than a constant in Kotlin.
        // The default is the Android emulator's alias for the host running `docker compose up`;
        // a real phone cannot reach that and needs the backend machine's LAN address:
        //
        //   ./gradlew :app:assembleDebug -PankiBaseUrl=http://192.168.1.20:8000/
        //
        // A runtime Settings screen is the better answer for anyone who isn't the developer, and
        // is a documented gap rather than something this pass invented.
        val ankiBaseUrl = (project.findProperty("ankiBaseUrl") as String?) ?: "http://10.0.2.2:8000/"
        buildConfigField("String", "ANKI_BASE_URL", "\"$ankiBaseUrl\"")
    }

    buildTypes {
        release {
            isMinifyEnabled = false
        }
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }
    composeOptions {
        kotlinCompilerExtensionVersion = "1.5.14"
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.4")
    implementation("androidx.activity:activity-compose:1.9.1")

    implementation(platform("androidx.compose:compose-bom:2024.06.00"))
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.navigation:navigation-compose:2.7.7")

    // Networking — same backend contract as the watch app; the phone additionally uploads
    // multipart files (documents/images), which the watch never does.
    implementation("com.squareup.retrofit2:retrofit:2.11.0")
    implementation("com.squareup.retrofit2:converter-moshi:2.11.0")
    implementation("com.squareup.moshi:moshi-kotlin:1.15.1")
    implementation("com.squareup.okhttp3:logging-interceptor:4.12.0")

    // DI + Repository pattern (MVVM), matching FINAL_STEP Part 3's explicit architecture ask.
    implementation("com.google.dagger:hilt-android:2.51.1")
    ksp("com.google.dagger:hilt-android-compiler:2.51.1")
    implementation("androidx.hilt:hilt-navigation-compose:1.2.0")

    // CameraX for the "camera scan" upload path.
    implementation("androidx.camera:camera-camera2:1.3.4")
    implementation("androidx.camera:camera-lifecycle:1.3.4")
    implementation("androidx.camera:camera-view:1.3.4")

    testImplementation("junit:junit:4.13.2")
    androidTestImplementation("androidx.compose.ui:ui-test-junit4")
}
