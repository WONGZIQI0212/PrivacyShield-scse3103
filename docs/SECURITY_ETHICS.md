# Security, ethics and human oversight

PrivacyShield assists a creator who may have filmed someone else's contact details. The people shown in footage may have no opportunity to review it. The creator remains accountable for checking the edited video before publication.

| Risk | Design response | Test and remaining work |
|---|---|---|
| A different browser opens a source | Random HttpOnly session, stored digest, origin policy and owner check. Media uses generated UUID keys and no-store responses. | T22 proves wrong-session rejection. Phone trust and deployment remain open. |
| Excessive media consumes local resources | Reject unbounded requests and cap admission, bytes, dimensions, timestamps, decoded frames and worker count. | T12/T13 reject invalid inputs and a third job. Run sustained CPU, memory and disk-pressure tests separately. |
| A missed or uncertain region appears safe | Distinguish completed empty, failed, low-quality, skipped and fallback scans. Keep uncertainty visible. Require an explicit review decision. | T13/T17 check failures and nullable masks. Human inspection across unseen intervals is still necessary. |
| A review is overwritten | Full snapshots, optimistic locking, one transaction and a 409 conflict. No raw note content in decision rows. | Test concurrent saves and restore. Final reports need a privacy-safe disposition record. |
| Private material reaches Git or logs | Staged inputs only, private storage outside the web root, ignored caches, no raw association values in DTOs and no access log in the run script. | Inspect generated exports and application logs again before release. A disk or OS backup can retain traces. |
| A model performs unevenly | Report errors by English and Malay cue, recording conditions, size, contrast and occlusion. Include denominators and missing groups. | Collect consented recordings and adjudicate labels. No demographic or general population claim is supported by synthetic data. |
| A viewer mistakes a mask overlay for protection | Show the original as a review preview. Rendering and export are blocked. Live video is unmasked. | Final acceptance requires human leak inspection, audio handling and re-verification after every edit. |

## Data handling

Use fictitious phone and address strings. Obtain permission for staged recordings and record the permitted use and retention separately. Only the team may access private annotations. Do not put names, numbers, raw OCR text, source paths or session tokens in public artifacts. Store only the minimum needed to reproduce measurements. Review model provenance and redistribution terms before including any third-party weights in a package.

The service targets a 24-hour job lifetime. Cancel removes the database record immediately. A pending decoder or open media handle can delay physical removal. Investigate locked files and confirm deletion before assuming cleanup. Run the service only in a controlled local environment. Authentication beyond the local session, remote deployment and production privacy guarantees are outside this milestone.
