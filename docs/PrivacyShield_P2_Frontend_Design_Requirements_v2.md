# PrivacyShield — P2 Frontend Design Requirements

**Project:** SCSE3103 Cognitive Computing — PrivacyShield  
**Owner:** P2 (Frontend, Camera and Protection Studio)  
**Status:** Revised v2 (5 December 2026) — proposed implementation and visual design specification; not lecturer approval.
**Revision:** Preserves v1 technical requirements; adds Part B with researched application references, linked screenshots, visual acceptance guidance, wireframes and coding-agent instructions.  
**Sources:** `P2.md`, `REQUIREMENTS.md`, `CONTRACTS.md`, `AGENTS.md`, `INTEGRATION_EVALUATION_TESTING.md` in `PrivacyShield_Agent_Pack.zip`.

# Part A — Functional & Technical Requirements

## 1. Scope and design principles

Build a responsive local-first React + TypeScript + Vite web app for students and campus content creators. Users can upload short videos, review AI-suggested sensitive regions, correct masks, explicitly complete review, render/export and inspect a report; alternatively, users can use their browser camera for advisory live privacy alerts. Detect only Malaysian phone numbers and personal addresses, with English/Malay contextual cues. `UNCERTAIN` and `NON_SENSITIVE` are decision states, not extra mask categories. No automatic live masking, native mobile app, audio/face/ID detection, cloud AI, browser-side second detection algorithm, or account-management feature is required.

Priority: **P0** compulsory baseline; **P1** enhancements after P0; **P2** future work. These labels are distinct from member roles. Recommended UI additions below are not new mandatory project scope. Ratings are subjective difficulty estimates out of 10.

## 2. Navigation and user flow

Required main navigation: **Upload | Review Studio | Live Camera | Report**. Optional home/dashboard offers two primary actions, Upload Video and Start Live Camera. Disable or explain unavailable job-specific navigation rather than displaying empty fabricated results. Processing and export can be subviews of the upload/review flow.

```text
Home (optional)
├── Upload → validate → analyze → Review Studio → render → export/report
└── Live Camera → preview → advisory alerts → stop
    └── Optional P1 recording → upload → full analysis → Review Studio
```

| ID | Interface | Priority | Difficulty |
|---|---|---|---:|
| UI-01 | Home/dashboard | Recommended | 2 |
| UI-02 | Upload | P0 | 3 |
| UI-03 | Processing/status | P0 | 4 |
| UI-04 | Review Studio | P0 | 9 |
| UI-05 | Live Camera | P0 | 7 |
| UI-06 | Render/export | P0 | 4 |
| UI-07 | Report | P0 display, P1 verification enhancement | 4 |
| UI-08 | Phone browser camera | P1 | 7 |

## 3. Page and interaction requirements

### UI-01 — Home / Dashboard (recommended)

- Show product name, a short explanation, Upload Video and Start Live Camera actions, and local processing/connection status if available from `/health`.
- Explain that camera alerts are advisory and that users must review before publication.
- Show the current job if one exists; do not build a full project library or permanent history as a core feature. Avoid unrelated marketing sections, login and signup.
- Suggested: concise guidance for supported input and detection categories.

### UI-02 — Video Upload (P0; F01, F09)

- Provide a file picker and optionally drag-and-drop; make the picker keyboard accessible. Show filename, file size, duration and dimensions when available. Provide change/remove file and Start Analysis controls.
- Display defaults: MP4/WebM, at most 60 s, 200 MiB, 1920×1080 (subject to server configuration); do not imply all codecs are supported merely by extension. Perform quick client-side checks but P3's content/decoder validation is authoritative.
- Upload multipart `file` via `POST /api/v1/jobs`; optional `capture_alerts` for P1 recording only. Show real transfer progress if measurable, otherwise indeterminate progress. Keep duplicate starts disabled; handle `JOB_BUSY` with an actionable message.
- Show explicit rejection of unsupported, oversized, corrupt, too-long or zero-frame input, and other network/model errors. Do not start or display a successful job on rejection.
- On accepted upload, retain the returned job ID for the active flow and open processing view. Do not persist raw footage or PII in browser storage.

### UI-03 — AI Processing (P0; F02–F04, N03)

- Show actual backend status, progress 0–1 as percentage, filename if available, and cancellation. Suggested phase labels: validating input, detecting sensitive text, preparing masks. Do not invent OCR/track percentages or ETA when unavailable.
- Poll `GET /jobs/{id}` at no more than 2 Hz while active. Stop polling on unmount, cancellation or terminal states. Handle `failed` and `cancelled` separately from completion. Retry transient failures appropriately; show message/request ID if useful, without PII.
- On `review_required`, open Review Studio. No claim that no detections means the video is safe.
- Cancel using `DELETE /jobs/{id}`; confirm destructive action if edits/media would be lost. P3 handles cancellation and cleanup; update UI from actual result.

### UI-04 — Review Studio (P0; F04–F06, F08; hardest page)

Suggested desktop layout:

```text
┌──────────────────────────────────────────────────────────────────────┐
│ PrivacyShield | Filename | Review status | Save | Render & Export   │
├────────────┬────────────────────────────────┬───────────────────────┤
│ Tools      │ Video preview + mask overlay   │ AI Detections / Review │
│ Select     │                                │ Phone / Address       │
│ Add mask   │   [PHONE box]  [ADDRESS box]    │ Uncertain / gaps      │
│            │                                │ Evidence / decisions  │
│            │ Play / seek / time / zoom       │ Mask properties       │
├────────────┴────────────────────────────────┴───────────────────────┤
│ Timeline: playhead, time ruler, mask intervals, keyframes, gaps      │
│ Video     ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━   │
│ Phone        ━━━━━━━◆━━━━━━━━                                      │
│ Address            ━━━━━━━━━━━━━◆━━━━                             │
│ Review gap                   ▒▒▒▒                                  │
└──────────────────────────────────────────────────────────────────────┘
```

| Requirement | Implementation and acceptance |
|---|---|
| UI-04.1 Video preview | Load authorized `/jobs/{id}/source`; play/pause, scrub, time display, seek with range requests. Optional playback speed/fullscreen. |
| UI-04.2 Overlay | Draw detections and masks over the displayed video; show category, confidence band, evidence and review status. Overlay follows current time and track keyframes. Distinguish selected, pending and reviewed states with text/icons as well as color. |
| UI-04.3 Coordinate conversion | Persist original oriented decoded-frame pixels, never CSS pixels. Account for displayed video bounds, letterboxing, resize, rotation metadata and high DPI. Clip to source bounds; test round-trip save/reload. |
| UI-04.4 Detection panel | Show category, masked text preview if supplied, confidence score/band (not calibrated probability), evidence code/detail, time range, review status. Click to seek and select overlay. Suggested filters: phone, address, uncertain, unresolved. Avoid displaying full PII. |
| UI-04.5 Review actions | Accept, edit or dismiss proposed detections/masks. Dismissal removes suggested mask but decision remains auditable. Uncertain and gap intervals require user action. Do not silently discard uncertainty. |
| UI-04.6 Manual mask | Draw a new rectangle, select phone/address category, adjust position/size and time span, remove mask. Manual mask uses `source_detection_id=null`. Provide keyboard-accessible numeric controls or equivalent alternative to dragging. |
| UI-04.7 Mask styles | Solid fill is safest default. Provide blur and pixelate as specified editor styles; their effectiveness is not guaranteed. Preview should correspond to the backend rendering contract; disclose preview limitations. |
| UI-04.8 Timeline | Synchronized playhead, active masks and intervals; select mask, seek, adjust start/end, create/edit/remove keyframes and navigate review intervals. One keyframe = stationary; linear interpolation between keyframes; do not hide known tracking gaps. Optional zoom/filmstrip only after essential editing works. |
| UI-04.9 Validation | Integer original pixels; positive dimensions, clipped within video; integer ms from first frame; valid `[start_ms,end_ms)`; sorted keyframes inside time range. For duration end boundary follow contract. Show inline errors; backend validates again. |
| UI-04.10 Save / revision | Send current `revision`, `masks`, `resolved_interval_ids`, `review_complete` to `PUT /jobs/{id}/review`. Show unsaved/saving/saved/failed states. On 409 `REVISION_CONFLICT`, reload current server state and offer clear retry; never silently overwrite. |
| UI-04.11 Review queue | Show all low-confidence, uncertain, tracking-gap and (if enabled) verification-candidate intervals with reason/time/status and action to seek/resolve. Explicit confirmation required for mandatory intervals. |
| UI-04.12 Render gate | Require explicit user review completion and no unresolved mandatory intervals; save first, use returned revision. Enable render only after server-approved completion. Handle `REVIEW_REQUIRED` by returning to unresolved items. |

Suggested components: `VideoPlayer`, `VideoOverlay`, `MaskEditor`, `DetectionPanel`, `ReviewQueue`, `MaskProperties`, `Timeline`, `TimelineTrack`, `KeyframeEditor`, `ReviewCompletionDialog`. SVG or Canvas overlay is an implementation choice; choose one consistent coordinate transform.

**Coordinate example:** original 1920×1080 shown at 960×540 without letterboxing, scale=0.5. Display box (100,50,80,20) becomes original box (200,100,160,40). For letterboxed display subtract video content offsets before dividing by scale. Use actual oriented video bounds and metadata, not element container size alone. Display seconds but send milliseconds.

**Review decision contract gap:** v1 declares `Detection.review_status` and dismiss auditing, but the review request has only masks, resolved interval IDs and review completion; it has no explicit per-detection decision list. P2 and P3 must agree how accept/dismiss decisions are represented/audited, especially uncertain detections without a mask, through a reviewed contract clarification before integration. Do not unilaterally invent a request field. Also agree with P3 on mask preview strength/render consistency and evidence label mapping with P1.

### UI-05 — Live Camera (P0; F07, N02)

- Show live browser video, camera selection (front/rear where available), start/stop, connection/permission state, scan cadence and actual latency, latest alerts and deduplicated warning history for the current session. No automatic live masking.
- Use `getUserMedia`; browser captures, backend performs inference. Draw category and bounding box on preview, show short evidence, masked text only if needed. Keep preview responsive independently of OCR.
- Establish authenticated WebSocket `/api/v1/live`. Send hello with protocol=1, client ID and frame dimensions, then sampled JPEG frame messages with seq and capture timestamp. Frames at most 1280×720 and 1 MiB; at most one outstanding frame. Start around 1–2 samples/s and adjust based on measured latency; skip stale samples, show dropped/delayed status, discard stale results. Do not claim 30 FPS inference.
- Handle camera denial, missing camera, insecure origin, unsupported browser, network/socket disconnect and slow inference. Provide retry and visible Upload Video fallback. Stop all media tracks, timers and socket when exiting or cancelling; handle camera switch safely.
- No storing raw live frames, OCR text or camera footage unless explicit optional recording; never send to external analytics.

### UI-06 — Render & Export (P0; F06; P1 F14)

- After successful review save, POST `/jobs/{id}/render` with latest revision. Distinguish rendering, verifying, ready, failed, cancelled and returned review-required states. Prevent duplicate render requests.
- Show actual progress/status; optional output playback preview only when authorized. Enable download only when permitted by `/export` and server release gate.
- Display actual `verification_status`: `not_run` = not automatically checked; `passed` = no residual candidate found by this check; `needs_review` = review flagged intervals; `failed` = check failed. Never call output safe or guarantee privacy.
- P0 may reach ready with `not_run` after human review. P1 verification issues may return to review, correction and re-render. Optional unverified export after acknowledgement only if product decision is recorded and tested by team; never mark as verified.
- Provide report link, export failure guidance and reminder to inspect output before publishing.

### UI-07 — Privacy Report (P0 display; P1 verification; F08, F14, N07)

- Load authoritative `/jobs/{id}/report`. Show job/video duration, phone/address counts, reviewed mask count, unresolved interval count, human-review status, verification status/residual candidates/method/limitations, OCR/rules/classifier/tracking versions and reported timings.
- Distinguish counts from accuracy; do not present proposal precision/recall targets as measured job results. Missing/not-run values must be explicit.
- No raw PII, source text, private paths or fabricated metrics. Optional report download only if agreed; API currently returns JSON.
- If verification enabled, show issue actions (`re_edit` or acknowledgement of limitation) only under server/product policy via `/verification-resolve`; acknowledgement is not pass.

### UI-08 — Phone browser & Capture-to-Publish (P1; F15–F16)

- Responsive phone UI: use rear camera by default where available, touch-friendly controls, scrollable panels, trusted HTTPS local-network origin; phone uses laptop engine. Test real demo phone, not only browser emulation.
- If denied/insecure/unavailable, offer upload fallback. Document limitation if phone demo cannot run.
- Optional recording after P0: record browser-supported video with explicit controls; keep live-risk category/time hints and submit `capture_alerts` with video. Full offline video analysis still mandatory. Recording timestamps must align to uploaded recording timeline. PWA install metadata only after stable camera workflow.
- Native APK, ESP32 vibration and further privacy types are future work (P2), not release prerequisites.

## 4. Visual and interaction design system (recommended, not prescribed by Agent Pack)

Style: clean, modern, privacy-oriented workspace rather than complex forensic editor. Suggested light general pages and dark review canvas, with consistent design tokens. A single light or dark theme is acceptable; no theme-switcher requirement.

| Element | Recommendation |
|---|---|
| Primary accent | Teal/indigo; one primary action per screen |
| Phone / address | Distinct blue/teal identifiers with text labels |
| Uncertain / gap | Amber warning plus icon/text |
| Failure | Red plus explicit error message/action |
| Reviewed | Check icon and status text, not safety guarantee |
| Typography | Readable sans-serif, clear hierarchy, tabular time values |
| Components | Consistent buttons, inputs, dialogs, alerts, panels and empty states |
| Responsive | Desktop three-panel editor; narrower layouts stack/collapse panels without losing review actions; mobile controls usable without hover |
| Accessibility | Keyboard reachability, visible focus, labeled controls, useful screen reader status, sufficient contrast, no color-only status |

See **Part B — UI/UX Design & Visual References** for reference screenshots, verified guide links, page mappings, design tokens, wireframes and coding-agent handoff. Use ideas, not copied proprietary assets or code without checking license.

## 5. Frontend architecture (suggested)

```text
frontend/src/
  pages/         UploadPage, ReviewStudioPage, LiveCameraPage, ReportPage
  components/    common navigation, status, dialog, error and forms
  features/
    upload/      file picker, progress, validation UI
    review/      player, overlay, detections, masks, timeline, queue
    live/        capture, socket, alert display
    report/      export/report status and presentation
  api/           typed HTTP clients and live WebSocket adapter
  types/         v1 contract DTOs (snake_case on wire)
  hooks/         polling, camera lifecycle, media playback
  utils/         coordinate conversion, time conversion, validation
  fixtures/      staged/mock contract examples (align with shared/fixtures)
  tests/         frontend unit and Playwright coverage
```

Use React, TypeScript, Vite; native HTML video and browser camera APIs; SVG or Canvas; Playwright. Router, state library, UI component library and timeline library choices are optional implementation decisions. Keep server job state distinct from unsaved local editor changes. Avoid hidden global state and retain only necessary temporary UI state. Pin dependencies after clean setup.

## 6. Integration requirements

P1 supplies detections/evidence vocabulary to P3; P3 exposes authoritative Job data, tracks, masks, metadata and reports; P2 presents data and sends human corrections. P2 does not implement OCR/classification, video tracking, FFmpeg rendering, backend storage or inference.

All routes under `/api/v1`; exact DTOs in `CONTRACTS.md`, session via HttpOnly Secure SameSite=Strict cookie; no token in JS/URL; same trusted origin in production, Vite proxy in development. Use authorized video endpoints, no raw paths or raw PII in analytics/localStorage. Mock exact v1 contract before backend ready, then switch to real adapter.

| Endpoint | P2 purpose |
|---|---|
| GET /health | Readiness (optional UI indicator) |
| GET /session | Establish browser session |
| POST /jobs | Upload |
| GET /jobs/{id} | Job/status polling |
| GET /jobs/{id}/source | Authorized seekable source |
| PUT /jobs/{id}/review | Save reviewed masks, intervals, revision |
| POST /jobs/{id}/render | Start render with revision |
| GET /jobs/{id}/export | Authorized export |
| GET /jobs/{id}/report | Report |
| POST /jobs/{id}/verification-resolve | Verification issues if enabled |
| DELETE /jobs/{id} | Cancel/delete |
| WS /live | Camera sampled frames/results |

Consume `Job`, `VideoMeta`, `Detection`, `Mask`, `MaskKeyframe`, `ReviewInterval`, `ApiError` types exactly; do not rename wire fields. Coordinate and time requirements above apply across all modules. Surface server codes such as INVALID_VIDEO, UNSUPPORTED_FORMAT, FILE_TOO_LARGE, DURATION_TOO_LONG, JOB_BUSY, JOB_NOT_FOUND, REVISION_CONFLICT, REVIEW_REQUIRED, MODEL_UNAVAILABLE, RENDER_FAILED, VERIFICATION_FAILED, CAMERA_FRAME_INVALID with actionable errors. No unilateral contract modifications.

## 7. Acceptance test checklist

| Test | Expected result |
|---|---|
| T01 Valid/invalid upload | Correct progress and status; specific reject message; no false job start |
| T02 Poll/cancel/failure | No duplicate polling or false completion; cancellation stops work and updates UI |
| T03 Detection review | Show masked previews, category/evidence and uncertainty; click seeks correctly |
| T04 Overlay transformation | Letterboxed 720p original-pixel mask survives resize, seeking and save/reload; test mobile and high-DPI desktop |
| T05 Mask edit | Add/move/resize/delete mask, adjust start/end and keyframes, switch styles; server saves and output reflects changes |
| T06 Review gate | Uncertain/gap fixtures require action and server-approved review before render |
| T07 Stale revision | 409 reload/retry; no silent overwrite |
| T08 Render/export | Real decodable masked video after review, authorized download only, explicit verification status |
| T09 Camera | Preview and alert boxes; latency/cadence; repeated alerts suppressed; at most one outstanding frame |
| T10 Camera/network error | Denial, disconnect, slow inference, stale drops show useful next action; tracks/socket stopped |
| T11 Accessibility | Keyboard upload, decisions, mask controls, export; no color-only status |
| T12 Report/privacy | Correct counts/methods/status/limitations, no raw PII in storage/logs/reports, no false safety claims |
| T13 Phone (P1) | Trusted HTTPS real phone rear camera, touch layout, fallback |
| T14 Verification/capture (P1) | Flagged interval returns to review; acknowledgement not passed; recorded video fully analyzed |

Run Playwright upload → detection review → manual correction → render → export against mocked v1 first, then real local backend smoke test. Use staged/fictitious data, not real personal footage. Tests assert status/code rather than exact English message. Provide screenshots, test commands/results, browser/device details, known limitations and contribution log. P0 only counts as done once real end-to-end tests pass, not merely screenshots/mock UI.

## 8. Recommended development order

1. Set up React/TypeScript/Vite, route shell, reusable UI tokens, typed contracts and fixtures; coordinate with P3/P1.
2. Implement upload and processing states using mock API; create real video player.
3. Build Review Studio layout, detection panel and original-pixel overlays; prove one staged phone detection can be displayed.
4. Implement manual mask drawing/editing, interval timeline, keyframes, review queue, save/revision and completion gate.
5. Integrate real P3 upload/review/render/export/report endpoints; test full path before enhancements.
6. Build desktop camera, sampled WebSocket, warning overlay, errors and cleanup; complete P0 tests.
7. Add P1 phone HTTPS, optional recording, and verification interactions only as available; optional visual polish afterward.
8. Freeze, run tests on demo laptop and real phone if supported, gather usability and release evidence. Use branch `p2/ui-*`, small reviewed PRs, and hand off changed files, API/types, commands/results and decisions.

## 9. Open decisions and limitations

- Agent Pack identifies a different P2 owner; this specification uses the current P2 assignment stated by the user. Team should update ownership records if necessary.
- Main navigation, priority and data contracts are sourced from the Agent Pack. Layout, page IDs, colors, architecture suggestions and difficulty estimates are author recommendations, not source mandates.
- Resolve per-detection accept/dismiss audit semantics with P3 before integration; clarify mask style/preview details, confidence bands and evidence labels. No API schema change without reviewed agreement.
- Phone support, verification and recording are P1, not blockers for desktop P0. The P0 report must still truthfully display actual verification status. Do not claim untested phone, verification or accuracy.
- React/FastAPI revision requires documented lecturer acceptance; the original proposal/course instruction are not in this ZIP and their approval has not been independently verified.

---

# Part B — UI/UX Design & Visual References

This part is a proposed visual brief for P2 and coding agents. Part A remains the authoritative implementation specification derived from the Agent Pack. The external applications below are references for layout and interaction, not additional project requirements. Reference pages were checked on 5 December 2026; the applications were not installed or functionally tested. Screenshots are publisher-hosted reference images, not PrivacyShield designs or assets to include in the shipped application. If a remote image fails to load, use the linked guide and the text wireframes below.

## B1. Reference library — what to study and adapt

### REF-01 — Clipchamp: beginner-friendly video editor layout

**Study:** [Official editor guide (annotated screenshots)](https://support.microsoft.com/en-us/clipchamp/how-to-edit-a-video-in-clipchamp) · [Timeline guide](https://support.microsoft.com/en-au/clipchamp/how-to-work-with-the-timeline-in-clipchamp) · [Web editor](https://app.clipchamp.com/)

![Official Clipchamp screenshot identifying toolbar, video preview, properties and timeline](https://support.microsoft.com/en-us/clipchamp/media/clipchamp-cheat-sheet.png)

*Source: Microsoft Support, editor overview. Existing application screenshot.*

Adapt the left tools, central player, right properties and bottom timeline arrangement to UI-04. Keep controls discoverable for non-technical students. Use one visible Export action. Do not implement music, stickers, transitions, clip composition or subscription features.

### REF-02 — Veritone Redact: privacy-specific tracks and preview

**Study:** [Official File Manager overview with screenshots](https://support.veritone.com/articles/en_US/Knowledge/000001731).

![Veritone Redact editor showing player, detection list, category timelines and preview options](https://support.veritone.com/servlet/rtaImage?eid=ka0KZ000000Zg5z&feoid=00N4U000005qN50&refid=0EM4U000008E4tt)

*Source: Veritone Support, File Manager Page Overview. Existing application screenshot.*

Adapt the split between editor and rendered-output states, detection rows, category-labelled time lanes and preview modes. Replace the demonstrated categories with PHONE and ADDRESS, plus distinct review-gap/uncertainty indicators. Keep preview and final rendered output clearly labelled. Do not copy the enterprise case management or audio tools.

### REF-03 — VIDIZMO: AI detection list and manual selection

**Study:** [Official redaction workflow with screenshots](https://help.vidizmo.ai/docs/Studio%20Space/Redaction/Step-by-Step%20Guide%20to%20Using%20Redaction%20Tool%20in%20VIDIZMO/).

![VIDIZMO redaction workspace with detected objects and selection list](https://help.vidizmo.ai/assets/images/Step-by-Step%20Guide%20to%20Using%20Redaction%20Tool%20in%20VIDIZMO.014-d0e4197c98da3f8a0440b83551fc40b5.png)

*Source: VIDIZMO Knowledge Base, automatic detection section.*

![VIDIZMO manual bounding-box workspace](https://help.vidizmo.ai/assets/images/Step-by-Step%20Guide%20to%20Using%20Redaction%20Tool%20in%20VIDIZMO.015-c2a2a4127d586f975f422d827ccf0927.png)

*Source: VIDIZMO Knowledge Base, manual object redaction section.*

Adapt the scrollable detection list, category selection, focused overlay and manual rectangle correction. PrivacyShield places the list on the right to suit the proposed layout; the reference uses a left list. Add P1's masked text, evidence, score/band, interval and review status. Never silently hide low-confidence mandatory review items. Do not implement unrelated categories, audio transcription or browser inference.

### REF-04 — SecureRedact / Pimloc: track editing

**Study:** [Current official user guide](https://www.secureredact.ai/sr-user-guide), especially the video timeline, editor, tracking and deleting tracks entries. [Original timeline help link](https://www.secureredact.ai/timelineview) now redirects to the guide; the individual timeline article could not be opened during this revision.

Adapt labelled tracks, temporal intervals, selection linkage between boxes and timeline, and the principle of editing a track without editing the source video itself. Use REF-02 and REF-01 screenshots as visual fallbacks. P3 owns tracking; P2 only displays and edits the agreed track/mask/keyframe data.

### REF-05 — ScreenSafe: similar technology and workflow

**Study:** [GitHub repository / README](https://github.com/xersbtt/ScreenSafe) · [Releases](https://github.com/xersbtt/ScreenSafe/releases).

The repository documents file loading, text detection setup, scanning, review in a sidebar, adjustable time spans, responsive video, resize handles and export. This is a useful code-reading reference for UI-02 and UI-04. It is a Tauri desktop application; do not port its desktop shell, backend or watchlist/anchor-specific workflow to PrivacyShield. Inspect dependencies and license before reuse; do not assume its data model matches CONTRACTS.md.

### REF-06 — OpenScrub: local review-to-render workflow

**Study:** [GitHub README, Web interface section](https://github.com/austinmabry/OpenScrub#web-interface-lan--one-page-editor-to-review).

Study the workflow of loading video, configuring scan, watching job status, reviewing detected items, correcting boxes and downloading rendered output plus a report. Adapt the separation between analysis, review and actual render. Its larger scope, GPU options, security setup and OCR stack are not PrivacyShield requirements. Use only fictitious fixtures for prototypes. Do not expose the laptop service publicly.

### REF-07 — CaseGuard Studio: automatic text redaction and manual correction

**Study:** [Automatic text redaction guide](https://caseguard.com/help-center/manual/auto-redact-text-in-video/) · [Manual video redaction guide](https://caseguard.com/help-center/manual/manual-video-redaction-guide/).

Study how a user reviews the results of automatic text redaction and manually corrects regions. Adapt a clearly visible Add Mask tool, selected region settings, and ability to return to a flagged time. Do not copy commercial settings or add extra detection categories. PrivacyShield's uncertainty and mandatory review rules take precedence.

### REF-08 — CapCut and Descript: overall visual language

**Study:** [CapCut desktop guide with workspace images](https://www.capcut.com/resource/capcut-desktop-download) · [Descript editor layout guide](https://help.descript.com/hc/en-us/articles/10164575118989-Auto-scrolling).

Use CapCut's familiar editor arrangement and Descript's workspace hierarchy as inspiration for a focused creative tool. Keep the actual PrivacyShield UI considerably simpler: no asset library, stock media, generative video, account management or publishing integrations. Use a consistent PrivacyShield identity rather than copying logos, brand palettes, text or proprietary imagery.

### REF-09 — Roboflow: bounding-box interactions

**Study:** [Roboflow annotation interface guide](https://roboflow.com/blog/getting-started-with-roboflow), section 'Annotate Images in Roboflow'; [annotation correction guide](https://roboflow.com/blog/distill-a-vlm-into-object-detection-model).

Adapt selection tool, click-drag rectangle, resize handles, visible category labels and correction interaction. Unlike image annotation, our selected region is time-dependent and must be represented using original video pixels and the MaskKeyframe contract. No dataset training UI or Roboflow service integration is required.

### REF-10 — React timeline component and webcam interaction demos

**Study:** [React Video Timeline Editor source](https://github.com/Ektie/react-video-timeline-editor) · [published live demo](https://react-video-timeline-editor-nextjs.vercel.app/) · [live webcam detection example](https://ai.jussirantsi.com/) · [Google smart webcam tutorial](https://codelabs.developers.google.com/codelabs/tensorflowjs-object-detection/).

Study timeline playhead, track rows, draggable intervals and responsive preview. The timeline library is a candidate, not an approved dependency; prototype whether it supports arbitrary mask intervals, keyframes and accessible edits before adoption. Study camera start/stop and overlay UX in the webcam example, not its model: PrivacyShield must send sampled frames to P3 instead of running COCO-SSD or a second detector in the browser. Live demos were identified from their documentation; their interactive functionality was not tested.

## B2. Page-by-page reference map and visual acceptance

| Interface | Reference IDs | Visual target | Interaction acceptance |
|---|---|---|---|
| UI-01 Home (optional) | REF-01, REF-08 | Calm workspace entry with two prominent mode cards and succinct privacy note | User immediately distinguishes upload from advisory live scan; no fake history |
| UI-02 Upload | REF-01, REF-05, REF-06 | Large upload surface, selected-file metadata, constraints beside primary action | File selected/invalid/uploading states are distinct; no duplicate request |
| UI-03 Processing | REF-06 | Focused status screen, progress and cancel | Show actual server status; failure and cancellation have actionable recovery |
| UI-04 Review Studio | REF-01–REF-09 | Large preview, compact tools, right review panel, full-width timeline | Selection, time and coordinates stay synchronized; mandatory review always visible |
| UI-05 Live Camera | REF-10 | Large live preview and smaller alert/status panel | Camera permission, live, stale, reconnecting and stopped states are clear |
| UI-06 Export | REF-02, REF-06, REF-08 | Clearly separated render progress and output/download view | Backend gate controls export; review and verification status are explicit |
| UI-07 Report | REF-02, REF-06 | Readable summary counts, methods, limitations, review/verification status | Actual data only, no raw PII or unmeasured accuracy |
| UI-08 Mobile Camera (P1) | REF-10 | Portrait-first preview, alert below, reachable camera controls | Touch-friendly and usable on a real phone over trusted HTTPS; fallback upload |

## B3. Proposed design tokens and responsive layout

These are author recommendations, not fixed by the Agent Pack. Use one coherent system; revise after user/team review.

| Token | Suggested value | Usage |
|---|---|---|
| App background | #F7F9FB | General pages |
| Surface | #FFFFFF | Cards, panels and dialogs |
| Primary / focus | #146C60 | Primary actions, selection emphasis |
| Main text | #17232C | Headings and body |
| Muted text | #586575 | Secondary labels; check contrast |
| Workspace background | #151B24 | Video stage and timeline editor |
| Workspace panel | #242E3B | Tools and editor sidebars |
| Phone accent | #159C87 | PHONE track and label |
| Address accent | #668DCC | ADDRESS track and label |
| Warning accent | #D8A247 | Uncertainty/gaps; use darker text on light surface |
| Error accent | #C84C4C | Errors; pair with descriptive text/icon |
| Typography | Inter or system sans-serif | 14–16 px body, clear heading hierarchy, tabular time values |
| Spacing | 4/8/12/16/24/32 px | Consistent spacing |
| Radius | 8–12 px | Panels and cards; compact editor controls |
| Interaction | Visible focus, hover, selected, disabled, loading, error | Accessible labels and adequate contrast; no color-only state |

Suggested desktop layout at 1440×900: compact header around 56 px; tools around 160 px; right inspector around 320 px; player fills remaining width; bottom timeline around 220–260 px. These are targets, not rigid pixels. At narrower widths collapse tools to a labelled icon strip and make inspector a drawer or stacked panel. Preserve video aspect ratio, seek controls and access to all review actions. On phone, prioritize live camera and upload; do not promise full touch editing unless tested. The compulsory editor remains keyboard-accessible. Use local/system fonts and assets; do not introduce external telemetry or remote asset requests to the product.

## B4. Original PrivacyShield page wireframes (not screenshots)

All names, counts and times in the following wireframes are mock data. They define component hierarchy, not final pixel-perfect designs.

### B4.1 Entry and upload

```text
+-------------------------------------------------------------------+
| PrivacyShield      Upload  Review Studio  Live Camera  Report     |
|                                                    Engine: Ready  |
+-------------------------------------------------------------------+
|                Protect personal details in your videos           |
|         Review detected phone numbers and addresses before share  |
|                                                                   |
|  +---------------------------+  +-------------------------------+ |
|  | UPLOAD VIDEO              |  | LIVE CAMERA                   | |
|  | Detect and review masks   |  | Get advisory privacy alerts   | |
|  | [Choose a video]          |  | [Start camera]                | |
|  +---------------------------+  +-------------------------------+ |
|                  Local processing • Human review required         |
+-------------------------------------------------------------------+
```

Upload mode replaces the mode cards with a drop zone, selected video metadata, MP4/WebM limits and Start Analysis. Show the privacy scope explicitly. On processing, replace the form with progress/status, cancellation and error recovery. Do not depict detection category switches unless the backend actually supports configuration; the two supported categories are informational by default.

### B4.2 Review Studio — selected mask state

```text
+-------------------------------------------------------------------------+
| PrivacyShield | campus_vlog.mp4 | 1 mandatory review left | Save | Export*|
+----------+-----------------------------------+--------------------------+
| TOOLS    | VIDEO PREVIEW    Outline / Masked | DETECTIONS / REVIEW      |
| Select   |                                   | Phone #001   02–10s      |
| Add mask |   +--------------------------+    | Address #001 04–17s      |
| Move     |   |  Sample parcel label     |    | ! Uncertain  19–24s      |
| Resize   |   |  Tel: [ SOLID MASK ]     |    | ! Tracking gap 12–16s    |
| Delete   |   |  Address: [MASK]         |    | -----------------------  |
|          |   +--------------------------+    | SELECTED: Phone #001     |
|          |  [Play]  00:06 / 00:30  [Seek]    | Evidence: nearby Tel     |
|          |                                   | Score: 0.92 (illustrative)|
|          |                                   | Mask style [Solid v]     |
|          |                                   | Start [2s] End [10s]     |
|          |                                   | [Accept] [Edit] [Dismiss]|
+----------+-----------------------------------+--------------------------+
| TIMELINE      0s      5s     10s     15s     20s     25s     30s         |
| Video         |=================|=====================================  |
| Phone #001      [=======◆=======]                                       |
| Address #001         [===============◆===========]                      |
| Review gap                         [! ! ! !]                            |
| Uncertain                                          [! ! !]              |
|                   Playhead follows current video timestamp              |
+-------------------------------------------------------------------------+
* Export disabled until server-approved review completion and render readiness.
```

Interaction rules:
- Selecting any detection or timeline interval seeks to its relevant time and highlights the corresponding region, row and properties. Selection state and playback time are shared across components.
- Selecting an interval for review opens its reason and an explicit resolution action. Filters cannot make required review obligations disappear. Do not mark an item resolved merely because the user clicked Edit.
- Drawing or editing a mask updates the local draft only. Save against the current server revision. Provide an obvious dirty state and prevent render when changes are unsaved.
- The timeline must represent separate mask instances even when two masks share a category. Grouping by category is optional; do not merge independent tracks into a single editable rectangle.
- Use explicit inspection mode for the original frame/outline, and label the masked preview as a preview. Always distinguish output from source. Solid is the safest default. Render remains a server action.

### B4.3 Live camera (desktop and phone)

```text
DESKTOP                                  PHONE (P1)
+-------------------------------------+  +--------------------+
| Live Camera        Connected        |  | Live Camera     ●  |
+----------------------+--------------+  | +----------------+ |
|                      | PRIVACY ALERT|  | | Live preview   | |
| LIVE CAMERA PREVIEW  | ! PHONE      |  | |  [PHONE]       | |
| [PHONE region]       | Nearby Tel   |  | |  [ADDRESS]     | |
| [ADDRESS region]     | ! ADDRESS    |  | +----------------+ |
|                      | Scan / delay |  | ! Privacy alert    |
| [Camera v] [Stop]    | Advisory only|  | Scan / delay       |
+----------------------+--------------+  | [Switch] [Stop]    |
| Upload instead if camera unavailable|  | Upload instead     |
+-------------------------------------+  +--------------------+
```

Show permission prompt/denied, connecting, scanning, alert, stale result, disconnect/reconnect and stopped states. Avoid persistent stale boxes or green "safe" claims. No permanent masking or recording in P0. When P1 recording is available, show distinct recording controls and elapsed time; stopping recording leads to full analysis rather than directly exporting.

### B4.4 Export and report

```text
+------------------------------------------------------------------+
| Render & Export                                                   |
| Human review: Complete             Verification: Not run          |
| Rendering: actual server progress / state                         |
|                                                                  |
| [Rendered video preview, only after available]                    |
| [Download protected video]  [View report]                          |
| Automatic detection is limited; inspect the output before share.  |
+------------------------------------------------------------------+
| Privacy report                                                    |
| Phone detections | Address detections | Reviewed masks | Gaps      |
| Method versions  | Actual processing times                         |
| Verification outcome / residual issues / known limitations        |
+------------------------------------------------------------------+
```

## B5. Interaction state inventory for design handoff

| Component | States to design before implementation |
|---|---|
| Upload | Empty, valid selected, invalid file, uploading, busy, failure |
| Analysis | Queued, validating, detecting, review ready, failed, cancelled |
| Player | Loading, playing, paused, seeking, playback error, no source |
| Detection row | Pending, selected, accepted, edited, dismissed (semantics agreed with P3), uncertain |
| Mask editor | No selection, selected, drawing, dragging, invalid bounds, unsaved, saved, save failed |
| Review queue | Pending mandatory, selected, explicitly resolved, unresolved gap, no flagged intervals |
| Timeline | Empty, selected track, playhead moving, drag/resize, keyframe edit, invalid time range |
| Live camera | Permission requested/denied, connected, scanning, alert, stale, reconnecting, stopped |
| Export | Review blocked, saving, rendering, verifying when enabled, ready, failed, withheld by release policy |
| Report | Loading, data available, not run/unavailable, residual candidate, error |

## B6. Coding-agent design instructions and deliverables

1. Read Part A, P2.md, REQUIREMENTS.md and CONTRACTS.md first. If a reference conflicts with project scope or a contract, Part A and the agreed contract take precedence. Do not alter an API field without P3 agreement.
2. Use REF-01/02 for editor layout; REF-03 for detections; REF-04 for intervals; REF-07/09 for manual correction; REF-10 for live interaction. Use the original wireframes as the default hierarchy. Do not recreate the external products pixel-for-pixel or copy their assets.
3. Create the shared tokens, navigation shell and reusable UI components. First deliver desktop mock screens for upload, processing, Review Studio, Live Camera and export/report. Include mobile camera P1 mock only if useful for planned scope.
4. Design the difficult editor states (uncertain, track gap, invalid edit, save conflict, render blocked) alongside the happy path. Supply a component inventory and a clickable mock flow using staged data. Do not treat mock interactions as a completed backend integration.
5. Implement core editor interactions before decorative polish. Use exact typed mock fixtures from the contract, then connect the P3 adapter. Add screenshots of real UI states and Playwright evidence from Part A acceptance tests.
6. Do not add logins, subscriptions, permanent history, cloud storage, video composition, audio editing, face recognition or browser inference simply because references contain them. Do not invent performance or verification outcomes.
7. Deliver one coherent UI, not a collection of copied templates. Check keyboard control, contrast, responsive video geometry, readable error messages, and PII-safe displays. Review external library licensing before code reuse.

Design review deliverables: page wireframes; responsive desktop and phone concept; color/typography/spacing tokens; component and state inventory; interaction flow for upload-to-export and live alerts; reference links; mock fixtures; and later screenshots of the implemented frontend plus actual test evidence. No external screenshots should be bundled into production UI. References are linked here for research only.
