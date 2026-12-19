# Synthetic Malaysian text data sheet

Generator version `synthetic_my_v2`, seed 3103, template version `my_templates_v1`. V2 excludes the invalid `010` mobile prefix while retaining the longer valid `011` form.
The default run creates 4,000 rows from 20 generic template families to exercise
phone, address and hard-negative context. Strings use invented `Contoh`, `Demo`,
`Sampel` and `Ilustrasi` locations; numeric strings are randomly staged, never
collected from people. No contact list, real address, private recording or paid
dataset is used. Examples and rule text are original project material.

Family-disjoint synthetic train/validation/test assignments are deterministic.
The seven cue columns come from the same `make_observation` function as live
inference. OCR scores and spatial distances are absent from training rows.
Recorded validation and final recorded test remain empty until consented sessions
are supplied and labelled. Synthetic scores must never be reported as video scores.
