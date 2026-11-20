plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.google.dagger.hilt.android")
    id("com.google.devtools.ksp")
    id("org.jetbrains.kotlin.plugin.compose")
}

// Release signing and the production server come from ~/.gradle/gradle.properties (or -P flags),
// never from this repo — the same property names as the phone app. See README "Releasing".
fun prop(name: String): String? = (project.findProperty(name) as String?)?.takeIf { it.isNotBlank() }

val buildingRelease = gradle.startParameter.taskNames.any { it.contains("Release", ignoreCase = true) }

android {
    namespace = "com.anki.wearos"
    compileSdk = 36

    defaultConfig {
        // Permanent once uploaded to Google Play, and shared by the phone and watch apps so both
        // ship in one store listing (they need different versionCodes per release). The Kotlin
        // package (`namespace`) stays as it was: users never see it.
        applicationId = "com.palmful.app"
        minSdk = 30 // Wear OS 3+
        // Google Play: Wear OS apps must target Android 15 (API 35) from Aug 31, 2026.
        targetSdk = 35
        // The same -PankiVersionCode as the phone, offset so the two builds in one Play listing never
        // share a version code (Play refuses duplicates across a listing's phone and watch builds).
        versionCode = 1_000_000 + (prop("ankiVersionCode")?.toInt() ?: 1)
        versionName = prop("ankiVersionName") ?: "1.0.0"

        // The backend address, as a build-time setting — the same flag the companion app takes, so
        // one value configures both clients:
        //
        //   ./gradlew :app:assembleDebug -PankiBaseUrl=http://<mac-lan-ip>:8000/
        //
        // It was a constant in NetworkModule.kt, which meant every DHCP change was a source edit
        // in two different repos' worth of Kotlin. Default stays the emulator's host alias.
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
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            if (prop("ankiKeystore") != null) signingConfig = signingConfigs.getByName("release")
            val releaseUrl = prop("ankiReleaseBaseUrl") ?: "https://invalid.example/"
            if (buildingRelease && (prop("ankiReleaseBaseUrl") == null || !releaseUrl.startsWith("https://"))) {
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
    kotlinOptions {
        jvmTarget = "17"
    }
    // Robolectric renders screens on the JVM, so screen work can be seen without a watch or an
    // emulator (see LessonRenderTest). It needs the merged resources to inflate the theme.
    testOptions {
        unitTests {
            isIncludeAndroidResources = true
            all { test ->
                // Optional extra lessons to render, as API JSON: -PlessonFixtures=/path/to/dir
                test.systemProperty("lessonFixtures", project.findProperty("lessonFixtures") ?: "")
            }
        }
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.4")
    implementation("androidx.activity:activity-compose:1.9.1")

    // Jetpack Compose for Wear OS — NOT the phone/tablet Compose Material library.
    implementation(platform("androidx.compose:compose-bom:2024.06.00"))
    implementation("androidx.wear.compose:compose-material:1.3.1")
    implementation("androidx.wear.compose:compose-foundation:1.3.1")
    implementation("androidx.wear.compose:compose-navigation:1.3.1")
    implementation("androidx.compose.ui:ui-tooling-preview")

    // Networking — thin client only talks REST, never reasons locally.
    implementation("com.squareup.retrofit2:retrofit:2.11.0")
    implementation("com.squareup.retrofit2:converter-moshi:2.11.0")
    implementation("com.squareup.moshi:moshi:1.15.2")
    ksp("com.squareup.moshi:moshi-kotlin-codegen:1.15.2")
    implementation("com.squareup.okhttp3:logging-interceptor:4.12.0")

    // DI — repository pattern, injected into ViewModels, never a static singleton.
    implementation("com.google.dagger:hilt-android:2.57.2")
    ksp("com.google.dagger:hilt-android-compiler:2.57.2")
    implementation("androidx.hilt:hilt-navigation-compose:1.2.0")

    // NOTE: androidx.datastore was declared here for a future Settings-persisted base URL
    // (see SettingsScreen.kt/NetworkModule.kt comments) but was never actually wired to any
    // code, and version 1.1.1 has a known Gradle variant-resolution issue. Removed rather than
    // fixed-in-place since nothing depends on it yet — re-add when Settings is actually wired.

    testImplementation("junit:junit:4.13.2")
    // Rendering screens to PNG on the JVM — the only way to see this app's UI on a machine with no
    // watch attached and no Wear emulator image.
    testImplementation("org.robolectric:robolectric:4.14.1")
    testImplementation(platform("androidx.compose:compose-bom:2024.06.00"))
    testImplementation("androidx.compose.ui:ui-test-junit4")
    debugImplementation("androidx.compose.ui:ui-test-manifest")
    androidTestImplementation("androidx.compose.ui:ui-test-junit4")
}
