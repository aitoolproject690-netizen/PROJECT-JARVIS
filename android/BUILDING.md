# Android build

The APK CI job downloads the small English keyword-spotting model and places it in the Android assets before Gradle builds. For a local build, run `bash scripts/prepare-wake-word-model.sh` from the repository root first, then build with Gradle from this folder.

Wake-word standby is user-controlled. Start it while JARVIS is open and grant microphone and notification permissions. Android shows an ongoing foreground-service notification while the local detector listens. Stop standby from the JARVIS screen to release the microphone.
