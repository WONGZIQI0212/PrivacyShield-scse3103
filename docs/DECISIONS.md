# Design decisions · 13 December 2026

These records describe the team proposal and implementation choices. Lecturer approval and independent team review have not been recorded here.

## ADR-01 · Browser editor and separate Python service

The proposal used Streamlit and streamlit-webrtc. P2 now uses React, Vite, TypeScript, CSS and SVG to preserve playback, mask editing and unsaved corrections. A FastAPI service manages ownership, CPU work and saved revisions. This permits asynchronous analysis and a shared camera engine at the cost of session handling and contract maintenance. See R01–R03, R12–R13 and R17–R18. Verify shared responses with the [provider test](../frontend/tests/provider.test.mjs).

## ADR-02 · One inference engine and two comparisons

P3 invokes P1's adapter for video and camera. A format-only comparator and contextual rules use identical OCR tokens. The application requests the hybrid classifier, reports rules fallback explicitly and preserves unclassified uncertainty. Keeping the OCR outputs identical isolates the value of context. A model trained on synthetic text still needs validation on separate recordings. See R04–R11 and R23–R24.

## ADR-03 · Timestamp-based fixed scans first

The first working path decodes every frame and scans a one-second grid plus recording hints. FFmpeg libraries are accessed through PyAV to read timestamps, frame rotation and codecs without requiring a separate system installation. The cost is a second decode after validation. Standalone FFprobe cross-checks and the FFmpeg export path remain open. Fixed masks cannot follow movement. R14–R16 require measured adaptive scanning and tracking before final delivery.

## ADR-04 · Private state, optimistic locking and blocked export

An opaque session controls each job. SQLite stores an atomic review snapshot and a minimal decision history. A stale save returns 409. Redaction changes must invalidate derived media, verification and user confirmation in the full application. The Design provider only exposes the source and saved review. It refuses rendering and download. See R17–R22.

## ADR-05 · Local deployment and hardware boundaries

A browser connects through the Vite proxy to one local process. This avoids transmitting recordings to a third-party inference service. The trusted HTTPS phone deployment, two-engine comparison and end-to-end leakage inspection remain separate acceptance items. ESP32 vibration and automatic live masking remain optional. See N01–N08, R90 and R91.
