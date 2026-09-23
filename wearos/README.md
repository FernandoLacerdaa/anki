# Anki — Wear OS App

**Status: compiles and packages. Never run.**

This file previously said "unbuilt and unverified", on the basis that the environment had no
Android SDK, no `gradle` and no JDK. That is no longer true, and the claim has now been tested
rather than assumed: Android Studio ships a bundled JDK (21), the Android SDK is installed, and
the Gradle wrapper is in the repo. With those:

```bash
export JAVA_HOME="/Applications/Android Studio.app/Contents/jbr/Contents/Home"
export ANDROID_HOME="$HOME/Library/Android/sdk"
./gradlew :app:assembleDebug
```

`BUILD SUCCESSFUL` — 41 tasks from a clean build, producing
`app/build/outputs/apk/debug/app-debug.apk` (~23 MB). So the Kotlin compiles, Hilt's annotation
processing resolves, and the APK links.

What is still **not** verified, and should not be claimed: the app has never been executed. There
is no AVD on this machine and no device attached, so nothing here has been rendered on a screen,
and no runtime behaviour — layout on a real round display, navigation, Hilt graph construction at
startup, network calls against a live backend — has been observed. Compiling proves the code is
well-formed, not that the product works.

To close that gap you need a Wear OS AVD (Android Studio → Device Manager → Wear OS profile,
which downloads a system image), then `./gradlew :app:installDebug`. The backend must be reachable
at the emulator's host alias — `10.0.2.2:8000`, hardcoded in `di/NetworkModule.kt`.

## What's here vs. what FINAL_STEP_PRODUCT_EXPERIENCE.md Part 2 asked for

Implemented (a small, fully-wired vertical slice, not 9 half-stubbed screens):
- **Home** → asks the backend for the next thing to teach (`POST /notifications/generate`, or an
  already-queued one) and hands off to the content screen.
- **Content card** (stands in for *Today's Insight / Quick Question / Connection of the Day /
  Curiosity*) — these aren't 4 separate screens because the backend doesn't return 4 different
  shapes; it returns one `NotificationDto` with a `content_type` and a set of blocks, and the
  *server-side orchestrator* already decided which flavor to send. One adaptive renderer is the
  honest reflection of that API, not a cosmetic simplification.
- **Response actions** — all 7 interaction types from Part 4 (dismiss, save for later, teach me
  more, show another analogy, too easy, too difficult, not relevant), each a real call to
  `POST /notifications/{id}/interact`.
- **Progress** — a watch-sized slice of the dashboard summary (Part 6).
- **Settings** — present but read-only in this scaffold (see limitations).

Not implemented (documented gaps, not silent omissions):
- **History** screen — no backend "list my past reviews" endpoint exists yet to back it.
- Reactive Settings — the backend base URL is a hardcoded constant in `di/NetworkModule.kt`
  (`10.0.2.2:8000`, the Android emulator's alias for `docker compose up` on the host). Wiring a
  DataStore-backed URL into a rebuildable OkHttpClient is straightforward but not done here.
- Voice reply, rotating crown handling, haptics, always-on display, and a large-font
  accessibility variant are Wear Compose features layered onto existing composables — not added
  in this pass, to avoid guessing at APIs I can't compile-check.
- Offline-first / battery-aware sync: the repository does a plain network call per action; a real
  offline queue (WorkManager-backed retry) is a follow-up.

## Setup (once you have a real machine with Android Studio)

Per `docs/design-doc.md` §15:
1. Install Android Studio (current stable), verify bundled JDK 17+.
2. SDK Manager → Wear OS system images (API 33/34), platform-tools, emulator.
3. Open this `wearos/` directory as a project (or `File > New > Import`).
4. Boot a Wear OS emulator; `docker compose up` the backend on the same machine first.
5. Run — the emulator reaches the host backend via `10.0.2.2` automatically. For a physical
   Samsung Galaxy Watch: enable Developer Options + ADB over Wi-Fi, `adb connect <watch-ip>:5555`,
   and change `NetworkModule.BASE_URL` to the backend machine's real LAN IP.

## Architecture notes

- **Zero business logic on the watch** — every screen is a thin renderer over a backend
  response; every button press is a network call, never a local decision. This isn't a style
  choice, it's the whole point of the architecture established in Steps 1-4: the Learning
  Orchestrator and Teacher Agent are backend-only, and this scaffold doesn't reproduce any of
  their logic client-side.
- DTOs in `data/api/dto/` are hand-written to mirror the backend's Pydantic schemas field-for-
  field (see the comments pointing at the actual backend files) — if those schemas change, these
  need to change with them; there's no shared schema generation in place yet.
