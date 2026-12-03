# Malaysian context classifier, lr_my_v1

Three classes: PHONE, ADDRESS, NON_SENSITIVE. Training uses generated,
fictitious text only. Candidate character 2–5 grams, context word 1–2 grams,
and seven versioned rule indicators enter multiclass Logistic Regression.
OCR confidence and spatial distance enter fusion only. Grouped CV by template
family and synthetic validation select C and class weighting. The resulting
Joblib file is executable serialization; load only the team-produced artifact
after SHA-256 verification. No model weights are shipped in this source tree.

The model is a decision aid for reviewed masking, not a privacy guarantee.
Recorded validation calibration, domain drift, final held-out video scores and
CPU results remain unavailable until consented recordings and OCR weights exist.
