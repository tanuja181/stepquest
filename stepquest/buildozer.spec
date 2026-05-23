# ─────────────────────────────────────────────────────────────────────────────
# buildozer.spec — StepQuest Android Build Configuration
#
# Build commands:
#   buildozer android debug            # Debug APK (fast, unsigned)
#   buildozer android release          # Release APK (needs keystore)
#   buildozer android debug deploy run # Build, push to connected device, run
#   buildozer android logcat           # Stream device logs
#
# First run downloads the NDK/SDK (~1 GB). Subsequent builds are cached.
# ─────────────────────────────────────────────────────────────────────────────

[app]

# ── Identity ──────────────────────────────────────────────────────────────────
title        = StepQuest
package.name = stepquest
package.domain = com.stepquest

# ── Source ────────────────────────────────────────────────────────────────────
source.dir  = .
source.include_exts = py,kv,png,jpg,ttf,json,atlas

# Include subdirectories explicitly so Buildozer doesn't skip them
source.include_patterns = core/*.py,screens/*.py,widgets/*.py,platform/*.py,services/*.py,ui/*.kv,assets/*

version = 0.1.0

# ── Python dependencies ───────────────────────────────────────────────────────
# All packages must be pip-installable AND compatible with python-for-android.
# For packages not in p4a's recipe list, add to requirements and they will be
# cross-compiled. Check: https://github.com/kivy/python-for-android/tree/develop/pythonforandroid/recipes
requirements =
    python3,
    kivy==2.3.0,
    kivymd==1.1.1,
    plyer,
    requests,
    python-osc,
    pyjnius

# ── Assets ────────────────────────────────────────────────────────────────────
presplash.filename = %(source.dir)s/assets/presplash.png
icon.filename      = %(source.dir)s/assets/icon.png

# ── Orientation ───────────────────────────────────────────────────────────────
orientation = portrait

# ── Screen ────────────────────────────────────────────────────────────────────
fullscreen = 0

# ── Android-specific ──────────────────────────────────────────────────────────
[app:android]

# Minimum and target API levels.
# API 29 (Android 10) is required for ACTIVITY_RECOGNITION runtime permission.
# API 34 is current target for Play Store compliance (2024+).
android.minapi    = 29
android.api       = 34
android.ndk       = 25b
android.sdk       = 34

# Architecture: include both arm64-v8a (modern devices) and armeabi-v7a
# (older/budget devices). x86_64 is only needed for emulators.
android.archs = arm64-v8a, armeabi-v7a

# ── Permissions ───────────────────────────────────────────────────────────────
# ACTIVITY_RECOGNITION  — TYPE_STEP_COUNTER sensor (Android 10+, API 29+)
# BODY_SENSORS          — Fallback for older sensor access paths
# FOREGROUND_SERVICE    — Keep step counter running with screen off
# FOREGROUND_SERVICE_HEALTH — Required category for fitness foreground services (API 34)
# INTERNET              — Firebase Auth REST API calls
# ACCESS_NETWORK_STATE  — Check connectivity before making network calls
android.permissions =
    ACTIVITY_RECOGNITION,
    BODY_SENSORS,
    FOREGROUND_SERVICE,
    FOREGROUND_SERVICE_HEALTH,
    INTERNET,
    ACCESS_NETWORK_STATE

# ── Hardware feature declarations ─────────────────────────────────────────────
# android:required="false" means the app is still listed in Play Store on
# devices without a hardware step counter (we fall back gracefully in code).
android.add_uses_feature = android.hardware.sensor.stepcounter;required=false

# ── Background / Foreground Service ───────────────────────────────────────────
# Format: <ServiceClassName>:<relative_path_to_python_file>:<type>
# "foreground" wraps the service in a sticky notification.
android.services = StepCounterService:services/step_service.py:foreground

# ── Deep link intent filter for OAuth redirect ────────────────────────────────
# Intercepts com.stepquest.app://oauth2redirect?code=... from the system browser
# after Google OAuth completes. Buildozer injects this into AndroidManifest.xml.
android.manifest.intent_filters =
    <intent-filter>
        <action android:name="android.intent.action.VIEW"/>
        <category android:name="android.intent.category.DEFAULT"/>
        <category android:name="android.intent.category.BROWSABLE"/>
        <data android:scheme="com.stepquest.app" android:host="oauth2redirect"/>
    </intent-filter>

# ── Gradle extras (Firebase dependencies) ────────────────────────────────────
# Uncomment to pull in the Firebase BOM for native Android SDK integration.
# Not required for the REST-API-based auth approach used by default.
#
# android.gradle_dependencies =
#     com.google.firebase:firebase-auth:22.3.0,
#     com.google.android.gms:play-services-auth:20.7.0

# ── Release signing (fill in before Play Store upload) ────────────────────────
# android.keystore          = /path/to/stepquest.keystore
# android.keystore_alias    = stepquest
# android.keystore_password = YOUR_KEYSTORE_PASSWORD
# android.keyalias_password = YOUR_KEY_PASSWORD

# ── Logcat filter (speeds up debugging) ───────────────────────────────────────
android.logcat_filters = *:S python:D

android.copy_libs = 1

# ── iOS-specific ──────────────────────────────────────────────────────────────
# iOS builds use kivy-ios (https://github.com/kivy/kivy-ios), not buildozer.
# The settings below are for reference and are ignored by buildozer itself.
#
# Info.plist keys required for iOS:
# ─────────────────────────────────
#   NSMotionUsageDescription
#     → "StepQuest uses motion data to count your steps and award Quest Points."
#
#   CFBundleURLTypes (array entry for OAuth deep link):
#     CFBundleURLSchemes → [com.stepquest.app]
#
# CoreMotion.framework must be added to:
#   Xcode target → Build Phases → Link Binary With Libraries
#
# Build steps (macOS only):
#   pip install kivy-ios
#   toolchain build kivy
#   toolchain create StepQuest /path/to/stepquest
#   open StepQuest-ios/StepQuest.xcodeproj

[buildozer]

# 0=error 1=info 2=debug
log_level = 2

# Cache compiled artifacts — dramatically speeds up subsequent builds
build_dir = ./.buildozer
bin_dir   = ./bin

# Set to 1 to disable file-change detection (useful in CI)
# warn_on_root_element = 1
