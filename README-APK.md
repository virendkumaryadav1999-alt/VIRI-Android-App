# VIRI Voice Assistant — Android APK Kit (v2.2)

Created by **Virendra Kumar Yadav**.

Zero-icon glowing wheel app with:
- **52 saved PDF/GK Q&A pairs** and **0 saved documents** baked directly into the APK
- **Pure Hindi Voice (`hi-IN` only, no English-accented Hindi)** via native `AndroidTTS` + sentence-chunked PDF reading
- **One-Tap Start & Full Background Commands** via native Android Foreground Service (`ViriBackgroundService`) with persistent notification and wake lock so commands work even when minimized or using another app
- **High-Sensitivity Voice Recognition** (multi-alternative PDF/GK matching, soft-speech settle timer, rapid auto-restart)
- **Native Hardware Rear LED Torch (`AndroidTorch`)** + **System Bridge (`AndroidSystem`)** for calls, camera, apps, and settings
- **Hardened WebView** (`usesCleartextTraffic="false"`, `allowMixedContent: false`, disabled file/content access)

## Build APK Free on GitHub
1. Upload all extracted files from this ZIP to a GitHub repository (include `.github/workflows/build-apk.yml`).
2. Go to **Actions** → **Build VIRI Android APK** → **Run workflow**.
3. Download **VIRI-Android-APK**, unzip it, and install `app-debug.apk` on your Android phone.

## Build Locally
```bash
chmod +x build-apk.sh
./build-apk.sh
```
