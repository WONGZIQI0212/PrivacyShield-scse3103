# Instructions for all PrivacyShield coding agents

## Shared objective and ownership

Read `README.md`, `REQUIREMENTS.md`, `CONTRACTS.md`, `INTEGRATION_EVALUATION_TESTING.md`, then your assigned member file. `CONTRACTS.md` is authoritative for units, types, API and states; `REQUIREMENTS.md` is authoritative for scope. The single PrivacyShield Final Release requires every **Mandatory Requirement R01–R27 and N01–N08**. R90 ESP32 vibration and R91 automatic live camera masking are the only optional extensions. P1, P2 and P3 identify **team members only**.

**Member P1:** Bong Zi Shan, Scrum Master, owns M2/M6 AI and evaluation. **Member P2:** Tang Yu Shan, Developer Lead, owns M1/M4 camera and studio plus the M6 dashboard UI. **Member P3:** Wong Zi Qi, Product Owner, owns M3/M5 video/backend plus M1 WebSocket and M6 artifact API. Module ownership is implementation ownership, not permission to omit cross-module integration. P2 does not implement a second classifier; P1 does not create competing routes or video rendering; P3 invokes P1's sole AI adapter.

## Product boundary

Detect and protect only Malaysian phone numbers and personal addresses using English/Bahasa Melayu context. Uploaded and browser-recorded videos receive reviewed masks and verified export. Sampled live desktop/phone camera shows warnings and boxes. The laptop runs the CPU engine; the phone PWA must connect to it. Preserve source audio where technically supported, without analyzing it. Exclude faces, audio analysis, unrelated PII types, third-party camera apps, production streaming, native mobile apps, standalone phone AI, LLM/RAG/vector stores/runtime multi-agent systems, paid/cloud AI and custom YOLO training. Do not claim guaranteed privacy.

## Coding autonomy and technical obligations

1. Implement, debug, refactor, train models and execute tests within your assigned scope without seeking approval for routine technical choices. Coordinate any cross-module contract change with affected owners and update the version, schemas, fixtures and consumer/provider tests together. Do not create a second incompatible contract.
2. Implement both CPU OCR adapters, synthetic data, the trained Logistic Regression model, hybrid fusion, adaptive scan, temporal memory, PWA, browser recording, redaction editor, verification loop, report and actual evaluation dashboard. A runtime fallback protects users during failure but does not make its primary mandatory capability optional.
3. Use staged/fictitious Malaysian phone/address data. Keep private media, OCR text, model caches, SQLite data and exports out of source control. Do not log full recognized values or live frames. Record technical dataset/model provenance and licences.
4. Keep P1's engine importable without FastAPI and P3's video logic testable with injected fake OCR. P2 uses the shared API types and displays real server state. Mocks are allowed during development and tests, never as final runtime behavior or final evaluation data.
5. Validate content, codec, size, duration, dimensions, session scope, boxes, time ranges and state transitions. Keep sensitive job data in private directories; delete on cancel/expiry and recover safely after restart.
6. Store masks in oriented source-frame pixels and time in integer milliseconds. Render every output frame, including between OCR samples. An `UNCERTAIN` candidate may keep a null category and still receive a conservative mask and review interval; never coerce it to PHONE or ADDRESS for convenience.
7. Use `ScanResult` status and coverage faithfully. Successful empty inference differs from low-quality, skipped, failed and rules-fallback scans. Persist only sanitized `AnalysisSummary`; private association text stays in memory. Failed verification cannot become a pass without a valid recheck.
8. Use the **same feature-extraction path** in synthetic training and live inference. OCR confidence and spatial distance are fusion inputs, not Logistic Regression columns. Keep synthetic and recorded validation separate from final held-out recorded tests; do not tune on final results.
9. Run applicable unit, model, API, contract, integration, security, performance, regression and end-to-end tests. Record actual CPU/accuracy results with dataset versions and denominators. Never present proposal targets, hardcoded detections or simulated progress as measured results.
10. Do **not** automatically commit, push, merge or modify remote branches. The human team manages Git/Jira workflow, contribution records and academic submissions separately.

## Integration handoff and completion

Work incrementally against sanitized fixtures while dependencies are unfinished, then replace mocks and run the real integrated flow. Share changed interfaces, model/rule versions, commands, test results, measured resource use, known failures and unresolved dependencies with affected members. Ordinary internal algorithm decisions belong to the module owner; cross-module conflicts are resolved by a concrete contract change and corresponding tests.

No early checkpoint means an assigned module is complete. Mark a mandatory R-ID complete only after its source, error/fallback handling, unit/contract/integration coverage and applicable real end-to-end acceptance checks pass. The application is complete only when the **single PrivacyShield Final Release gate** in `INTEGRATION_EVALUATION_TESTING.md` passes. If a requirement fails or is blocked, state that explicitly.
