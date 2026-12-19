# Malaysian context classifier, lr_my_v1

Three classes: PHONE, ADDRESS, NON_SENSITIVE. Training uses generated,
fictitious text only. Candidate character 2–5 grams, context word 1–2 grams,
and seven versioned rule indicators enter multiclass Logistic Regression.
OCR confidence and spatial distance enter fusion only. Grouped CV by template
family and synthetic validation select C and class weighting. The resulting
Joblib file is executable serialization; load only the team-produced artifact
after SHA-256 verification. No model weights are shipped in this source tree.

The model is a decision aid for reviewed masking, not a privacy guarantee.
The existing weights remain fitted against the features_v1 representation,
which explicitly retains my_v1 feature normalization and rule flags in
both training and inference. Runtime my_v2 evidence is evaluated separately
by hybrid fusion; it does not silently alter the fitted input columns.
No new weights were fitted for the Design regression package. The optional
Mandarin/Mandarin–English field cues are a Malaysian-context rule extension,
not evidence of a Chinese-trained classifier.

Recorded calibration, domain drift, final held-out video scores and
reference CPU acceptance still require suitable annotated recordings.
Synthetic OCR and CPU diagnostic timings do not fill recorded acceptance.
