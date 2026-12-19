# P1 acceptance status
| Requirement | Status | Evidence boundary |
|---|---|---|
| R04/R05 CPU OCR comparison | NOT VERIFIED | Existing adapters ran; no repeated paired recorded benchmark. |
| R06 ROI preprocessing | NOT VERIFIED | Local source tests and existing backend regression; recorded robustness missing. |
| R07/R08 multilingual rules and geometry | NOT VERIFIED | See exact per-field OPEN results and remaining misses. |
| R09 partition and recorded provenance | BLOCKED | No independently reconciled recorded sessions. |
| R10 model calibration | NOT VERIFIED | Existing frozen model used; recorded calibration absent. |
| R11 unified fusion | NOT VERIFIED | Experimental only; v10 remains selected. |
| R23/R24 final evaluation | BLOCKED | Untouched recorded validation/held-out test and cross-module evidence missing. |
| 40 AI clips / 20 controlled clips | PASS (synthetic diagnostics) | Measured per-clip receipts; not accuracy assurance. |
| Studio manual protection | NOT VERIFIED | No complete browser review and masked-pixel audit. |
| Saved Studio box edits through the local API | PASS (synthetic API only) | Two corrections and two additions persisted on reload. |
| Opaque black verified export | BLOCKED | Render/export returned HTTP 409. |
| Final >90% precision and recall, all eight cells | NOT VERIFIED | No independent recorded evaluation. |
