# P2 handoff — previous increment superseded

**5 December 2026:** The user requested replacing the frontend below with the
`Group Project/ps` prototype. The active frontend is now that replacement. See
[P2_FRONTEND_ASSESSMENT.md](P2_FRONTEND_ASSESSMENT.md) and `frontend/README.md`
for its current commands, contract-v1 gaps and verification evidence. The
following content records the **previous implementation only**; its components,
9 unit / 12 browser results and capabilities do not describe the replacement.

Owner: Tang Yu Shan. Scope: frontend setup and the upload-to-review flow from
`P2.md`. The previous proposal is reference only. All implementation here is in
`frontend/`; P1's AI and P3's provider responsibilities are unchanged.

## Component and route map

`AppShell` provides responsive workspace navigation and backend readiness.
`UploadPage` handles file selection, transfer and job creation. `ReviewPage`
coordinates polling, server revision, draft/history and saves; its children are
`JobStatusBanner`, `VideoViewport`, `MaskInspector`, and the review/interval lists.
Camera, lab, verification and report routes currently identify unfinished work.

`HttpApi` uses `/api/v1`, a same-origin session and the existing contract-v3
payloads. Runtime Zod schemas reject unknown enum/version values and invalid
source box/time data. Types are temporary until P3 generates OpenAPI output.
Development fixture mode is explicit, memory-only and excluded from production.
Sample counts, scores and regions are artificial, not P1 evaluation results.

## Integration dependencies

- P3 must supply the session, health, jobs, source media, review and cancellation
  endpoints listed in `frontend/README.md`, with canonical errors and revisions.
- Shared OpenAPI/JSON schemas and provider fixtures remain absent. Frontend tests
  do not establish provider/consumer parity until those are supplied.
- Source video must be normalized consistently with oriented source-pixel boxes
  and millisecond presentation timestamps. Media routes require Range/no-store.
- Evaluation's internal `experiments` manifest versus API `artifacts` mapping
  remains a future P1/P3 handoff; no dashboard producer changes were made here.

## Acceptance limits

Automated tests exercise the real frontend HTTP client against intercepted
responses, not a running P3 server. They cover upload navigation, explicit
uncertainty review, source-media failure, conflict recovery, concurrent edits
during saving, navigation warnings, invalid files, expiry, version mismatch and
mobile numeric editing. Unit tests cover contract and review invariants.
No real OCR/video analysis, protected export, phone-camera run, PWA installation,
measured latency or final accessibility acceptance is claimed.

Local verification on 2026-12-04 (Windows, Node 25.9.0, isolated installed-Chrome
test profile): `npm test` passed 9 unit checks; `npm run test:e2e` passed 12 browser
checks; `npm run build` passed TypeScript and production bundling. The production
output excludes the fixture adapter and sample-job marker. The fixture preview
returned HTTP 200, and its upload/review screens were inspected in the in-app
browser with no captured console errors. The automated 390px mobile review
screenshot was also inspected; no horizontal overflow was detected. These checks
do not establish full keyboard/accessibility or real-media acceptance.

Run and extend the checks in `frontend/README.md` when P3's provider is ready.
R17/R18 and the final release remain incomplete; advanced editor interactions,
backend rendering/verification, camera/recording/PWA and the lab are subsequent work.
