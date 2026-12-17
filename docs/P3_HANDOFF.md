# P3 integration handoff · Design milestone

> Historical Design checkpoint. See the [15 December video pipeline](P3_VIDEO_PIPELINE.md) for current features, test results and open release checks.

**Owner:** Wong Zi Qi, backend and video intelligence. **Integrated checkpoint:** 2bb16fa on `p3/design-dec21`. **Review date:** 13 December 2026.

Run the [demonstration](PROOF_OF_CONCEPT.md) from the repository root. The Design profile connects real inference and the browser editor. It cannot export a protected video. P1 and P2 handoffs describe earlier work on main.

## What to connect

Use `http://127.0.0.1:5173` for Vite with the default `http://127.0.0.1:8000` provider. HTTP and WebSocket use the same browser origin. The API accepts development origins on localhost or 127.0.0.1 at these ports. Changing the port also requires updating the allowlist. A single Uvicorn worker owns the CPU queue. A cookie must never be copied into a URL or JavaScript storage.

| Contract surface | Design behaviour | Follow-up |
|---|---|---|
| GET /health and /session | Cached startup readiness and an opaque per-browser cookie | Check full two-engine install and phone HTTPS. |
| POST /jobs and GET /jobs/{id} | Multipart upload, optional capture hints and polling | P1 to validate recorded quality and timing. |
| GET /jobs/{id}/source | Session-scoped original video with Range support | Test phone codecs and interrupted transfers. |
| PUT /jobs/{id}/review | Validated full snapshot, atomic revision increment, 409 on conflict | P2 to exercise touch, resize and multi-window editing. |
| DELETE /jobs/{id} | Cancel active or waiting work and remove access to source and state | Test locked-file cleanup and OS crash recovery. |
| WS /live | Hello, bounded JPEG, sequence, shared CPU, explicit busy status | Test real desktop and phone orientation, reconnects and latency. |
| GET /evaluation/manifest | Nine current entries mapped to pending status | P1 to supply signed-off measurements and hash manifest. R27 publication remains open. |
| Render and export | HTTP 409 and disabled render control in Design mode | Implement R19–R21, recheck, preview, confirmation and verified download. |

All routes use prefix `/api/v1`. The [OpenAPI snapshot](../shared/contracts/openapi.json) describes the implemented subset. See [hello](../shared/contracts/hello.schema.json), [frame](../shared/contracts/frame.schema.json) and [review fixture](../shared/fixtures/design.json). Run `python scripts/export_contracts.py` in the prepared environment to update after a coordinated change. The test command uses `--check`. P2's existing Zod validators consume the provider fixture. Generated final client types, full verification schemas and artifact fixtures remain open.

## Integration evidence and next owners

| Check | Evidence | Boundary |
|---|---|---|
| T12/T13 | Actual generated MP4, VP8 WebM, empty and corrupt inputs, supplemental hint, queued cancellation, fallback and failed scan tests | Add variable frame rate, metadata rotation and long recordings to the device matrix. |
| T17/T18/T22 | Edge saved an added mask, reloaded a newer revision and deleted the job. Automated cases cover simultaneous writes, owner mismatch, range handling, interrupted state and expiry. | Check keyframes in an actual rendered output after R19. |
| T26 | Real RapidOCR and trained classifier on a generated JPEG through the WebSocket. Replay rejection uses injected OCR. | No physical camera or live throughput acceptance. |
| N01–N08 | See [evidence](CHECKS.md), [privacy review](SECURITY_ETHICS.md) and [planned tests](../INTEGRATION_EVALUATION_TESTING.md). | No recorded final-test measurements or release sign-off. |

**P1 review.** Check the split-label grouping fix, the paired comparison and confidence handling. Keep recorded validation separate from held-out sessions.

**P2 review.** Run the provider walkthrough and confirm that a null category, unsaved changes and conflict recovery survive the real API. Keep mock-only browser tests for regression isolation.

**P3 next.** Prioritise scheduled coverage, stable tracking and rendered output. Reconcile encoder support and desktop and phone playback on actual hardware. Append issue, commit, method versions, measured result and limitation to the [evidence log](CONTRIBUTIONS.md).
