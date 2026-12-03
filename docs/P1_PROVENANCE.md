# P1 technical provenance and licences

The Malaysian examples in `evaluation/data/templates/my_v1.json` and
`backend/app/ai/rules/my_v1.json` are project-authored, deliberately fictitious
text. Generic numbering prefixes and address vocabulary are public conventions;
the generated details are not copied from a contact list or real household.
No recorded clip has been supplied or included in this repository.

EasyOCR package and code: [JaidedAI/EasyOCR](https://github.com/JaidedAI/EasyOCR),
Apache 2.0 as declared in its
[setup metadata](https://github.com/JaidedAI/EasyOCR/blob/master/setup.py).
The pinned package version is in `backend/requirements-ai.txt`. Its model cache
must be obtained once with `scripts/cache-ai-models.ps1`; the local manifest
records exact filenames and SHA-256. Redistribution of downloaded weights
requires a separate check of the exact model file's terms.

RapidOCR package and code: [RapidAI/RapidOCR](https://github.com/RapidAI/RapidOCR),
[Apache 2.0 licence](https://github.com/RapidAI/RapidOCR/blob/main/LICENSE).
The project publishes [model provenance and licence details](https://github.com/RapidAI/RapidOCR/blob/main/python/MODEL_LICENSES.md)
for registered OCR models. The cache script copies the exact bundled ONNX
detector, classifier and recognizer and records their hashes. Confirm the
installed pinned package's bundled model identity against its upstream model
record before redistribution. ONNX Runtime is constrained to the CPU provider.

The scikit-learn classifier is trained locally on the original generated text.
The model manifest records its training selection, feature version and SHA-256.
No third-party training dataset, cloud inference or real private detail is used.
