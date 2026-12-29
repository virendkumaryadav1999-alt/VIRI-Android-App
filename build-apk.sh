#!/usr/bin/env bash
set -euo pipefail

if [ -d "/usr/lib/jvm/java-21-openjdk-amd64" ]; then
  export JAVA_HOME="/usr/lib/jvm/java-21-openjdk-amd64"
  export PATH="$JAVA_HOME/bin:$PATH"
fi
npm install
if [ ! -d "android" ]; then
  npx cap add android
fi
python3 patch-android.py
npx cap sync android
cd android
chmod +x gradlew
./gradlew assembleDebug
echo "APK ready at: android/app/build/outputs/apk/debug/app-debug.apk"
