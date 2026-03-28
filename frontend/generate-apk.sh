# 1. costruisci il progetto
yarn build

# 2. sincronizza la build con la cartella android
npx cap sync android

# 3. Genera apk

# Vai nella cartella android del progetto
cd ~/workspace/Bgg.Test.Ai/frontend/android

# APK di debug
./gradlew assembleDebug

# APK di release (non firmato)
#./gradlew assembleRelease