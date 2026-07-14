# Anki — Android Companion App (scaffold)

**Status: unbuilt and unverified** — same standard as `wearos/README.md`: no Android SDK,
`gradle`, JDK, or `adb` in this sandbox. Real, intentionally-correct Kotlin/Compose source
(MVVM, Hilt DI, Retrofit, Repository pattern, CameraX/WebView integration), never compiled.

## What's here vs. FINAL_STEP_PRODUCT_EXPERIENCE.md Part 3

Implemented:
- **Upload** — PDF picker, image picker, and a camera-capture entry point, all converging on one
  `DocumentRepository.uploadDocument()` call to the existing `POST /api/v1/documents`.
- **History** — document list backed by a **new** `GET /api/v1/documents` backend endpoint
  (didn't exist before this pass; added because this screen genuinely needed it — see the
  backend changelog below).
- **Dashboard** — embeds the existing web dashboard (`GET /dashboard`, FINAL_STEP Part 6) in a
  WebView rather than re-implementing the same knowledge-graph visualization natively. This is a
  deliberate reuse decision, not a shortcut: the graph view is already real, tested, working
  code; duplicating it in Compose would be pure duplication for no product benefit.

Not implemented (documented gaps):
- **Camera scan → upload**: the CameraX permission/intent contract is wired, but capturing a
  bitmap and turning it into a shareable file is the missing last step (see the `TODO`-equivalent
  comment in `UploadScreen.kt`).
- **Course/semester organization, search, concept browser as a native screen**: the backend has
  no "course" or "semester" concept in its schema (Documents aren't grouped) — building this UI
  would mean inventing backend state that doesn't exist, which is out of this pass's scope.
  Concept browsing is *possible today* via the embedded Dashboard's graph view; a dedicated
  native concept-search screen is a real follow-up, not implemented here.
- **Notification preferences, provider configuration, offline sync, conflict resolution, account
  management, cloud sync**: none of these have backend support yet (single-user MVP, no auth, no
  multi-device sync state) — building native UI for them would be UI for features that don't
  exist server-side. Settings currently has no screen at all in this scaffold, rather than a
  screen that lies about what it controls.

## Backend change made to support this app

`GET /api/v1/documents` (list, newest-first) was added to `backend/app/api/v1/documents.py` —
an additive, tested endpoint (see `backend/app/tests/test_documents.py`), not a redesign of the
existing upload/get-by-id contract.

## Setup (once you have a real machine with Android Studio)

1. Install Android Studio, JDK 17+.
2. `docker compose up` the backend on the same machine.
3. Open `android/` as a project; run on an emulator (reaches the host via `10.0.2.2` by default,
   matching `di/NetworkModule.kt`) or a physical device on the same LAN (change `BASE_URL`).

## Architecture notes

Same MVVM + Hilt + Repository pattern as the Wear OS app, for the same reason: **zero business
logic on the client**. The companion app's only intelligence-adjacent decision is picking a
file to upload — everything after that (OCR, extraction, knowledge graph, connection discovery,
what to teach next) is entirely backend-side, matching every architectural decision made in
Steps 1-4.
