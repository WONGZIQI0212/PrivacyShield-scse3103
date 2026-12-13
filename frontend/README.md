# PrivacyShield frontend (P2)

React/TypeScript/Vite frontend owned by Tang Yu Shan. The current implementation
keeps the imported light pages, dark three-panel studio, timeline and teal accents.
It consumes **contract v3** from [CONTRACTS.md](../CONTRACTS.md). Plain CSS and SVG
overlays are retained to preserve the user's UI; the required source-pixel
geometry and keyboard controls use the same editing model.

## Run locally

Use Node **22.12 or newer** and the locked dependencies:

```powershell
cd frontend
npm ci
npm run dev:mock
```

Open the loopback URL printed by Vite (normally http://127.0.0.1:5173).
Mock mode is explicitly labelled, development-only and memory-only. Select a
staged/fictitious clip to preview it. The fixture's 1280×720/10-second metadata,
detections and review regions are artificial; they do not describe the selected
clip. Mock mode cannot render, verify, confirm, export or produce measured lab
results. No sample/private footage is bundled. Refreshing loses fixture jobs.

For a real provider, use `npm run dev`. Vite proxies `/api/v1` (HTTP and WebSocket)
to `http://127.0.0.1:8000`. Override `VITE_API_TARGET` in an ignored
`.env.local` if needed. Start the [P3 Design API](../docs/PROOF_OF_CONCEPT.md) from the repository root before uploading. Keep port 5173 for the local origin check. Stop Vite with Ctrl+C.

## Production shell and phone

`npm run build` checks TypeScript and creates `dist/`, including the generated
static-shell service worker. `npm run preview` serves that output locally.
Mock builds are rejected and fixtures are excluded from the production bundle.

P3 must serve the production shell, history-route fallback, authenticated API,
media and WebSocket from **one trusted HTTPS origin** for phone use. A phone's
localhost is the phone, not the laptop. Plain laptop LAN HTTP does not establish
mobile camera/PWA acceptance. The preview command is only a local inspection
server, not the deployment/HTTPS solution.

The service worker caches an explicit list of static shell assets only. API,
evaluation responses, media, Range requests and camera data are never put in its
cache. Offline shell navigation explains that analysis needs the laptop backend.
An explicit update waits for every open app window to report idle; missing
responses are treated as busy. Actual Android installation/relaunch/update
evidence remains outstanding.

## Implemented client flow

- Upload preflight, real transfer progress, canonical job polling and cancellation.
- Nullable uncertain masks, explicit review decisions and dismissal reasons,
  required intervals, revision conflict recovery and guarded unsaved drafts.
- Source-pixel draw/move/resize/numeric edits, styles/strength, time ranges,
  keyframe add/time edit/remove, undo/redo and keyboard mask creation.
- Render/verification issues, correction and recheck actions, actual rendered
  preview inspection, explicit confirmation and a strictly gated export link.
- Canonical Privacy Safety Report, including counts, methods and actual timings.
- Sampled camera warnings with bounded reconnects, status/coverage explanations,
  stale overlays, front/rear selection and late-permission cleanup.
- Bounded in-memory recording, clip preview/discard/retry and recording-relative
  `capture_events` hints, including a timestamped risk list.
- Evaluation Lab consuming published artifacts; pending/failed/schema/network
  states and null-metric N/A are distinct. No scores are calculated in the UI.

The editor's solid coverage preview is an approximation, including when blur or
pixelation is selected. Inspect P3's actual rendered output before confirming.

## API and integration boundary

`src/contracts.ts` contains temporary runtime Zod schemas manually transcribed
from contract v3, with inferred TypeScript types. **These are not generated
OpenAPI types.** Replace/round-trip them when P3 publishes
`shared/contracts/openapi.json` and sanitized provider fixtures.

The client uses health/session, jobs/upload/poll/cancel, source, review, render,
verification/resolve, rendered-preview, confirm, export, report, live WebSocket
and evaluation manifest/artifact endpoints. Job identity, revision and response
shape are validated. Server content/codec/limits, authorization, rendering,
verification and full-video analysis remain authoritative.

## Verification

```powershell
npm test
npm run build
npm run test:browser
```

Browser tests use isolated installed Google Chrome profiles, synthetic camera
streams and intercepted provider responses on ports 5175/5176; production PWA
checks use 5177. No physical camera is accessed. To use Playwright's Chromium:

```powershell
npx playwright install chromium
$env:PW_CHANNEL = 'chromium'
npm run test:browser
```

`npm run format` formats source and tests. Screenshots/reports under
`test-results/` and `playwright-report/` are ignored.

On 5 December 2026: **32 unit tests, 25 browser tests and production build passed**.
Camera tests use fresh browser processes and await encoded data. The output-gate
test decodes a checked-in synthetic preview clip; its optional regeneration script
is `node scripts/generate-preview-fixture.mjs` (installed Chrome required).
Dependency audit reported zero known vulnerabilities with the locked packages.
See [P2_HANDOFF.md](../docs/P2_HANDOFF.md) for the evidence and remaining real
provider/device acceptance. Passing fixtures does not complete an R-ID or the
single final release.
