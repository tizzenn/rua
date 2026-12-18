plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
}

android {
    namespace = "es.rua.app"
    compileSdk = 35

    defaultConfig {
        applicationId = "es.rua.app"
        minSdk = 26
        targetSdk = 35
        versionCode = 4
        versionName = "0.4.0"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    // Evita metadatos de dependencias generados con claves del entorno de Google:
    // no son necesarios para la app y dificultan las compilaciones reproducibles.
    dependenciesInfo {
        includeInApk = false
        includeInBundle = false
    }

    // La clave de publicación se inyecta desde GitHub Actions; nunca se guarda en Git.
    signingConfigs {
        create("release") {
            val keystorePath = System.getenv("RUA_KEYSTORE")
            if (keystorePath != null) {
                storeFile = file(keystorePath)
                storeType = "PKCS12"
                val password = System.getenv("RUA_KEYSTORE_PASS")
                storePassword = password
                keyPassword = System.getenv("RUA_KEY_PASS")?.takeIf { it.isNotBlank() } ?: password
                keyAlias = System.getenv("RUA_KEY_ALIAS")?.takeIf { it.isNotBlank() } ?: "rua"
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            if (System.getenv("RUA_KEYSTORE") != null) {
                signingConfig = signingConfigs.getByName("release")
            }
        }
    }

    buildFeatures { compose = true }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    packaging { resources.excludes += "/META-INF/{AL2.0,LGPL2.1}" }
}

dependencies {
    implementation(platform("androidx.compose:compose-bom:2024.12.01"))
    implementation("androidx.activity:activity-compose:1.10.0")
    implementation("androidx.core:core-ktx:1.15.0")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.foundation:foundation")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.7")
    implementation("androidx.work:work-runtime-ktx:2.10.0")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")
    debugImplementation("androidx.compose.ui:ui-tooling")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303") // org.json real para las pruebas JVM (el de android.jar es un stub)
}
