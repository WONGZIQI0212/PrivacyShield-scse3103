# PrivacyShield Design demonstration

> Historical Design checkpoint. See the [15 December video pipeline](P3_VIDEO_PIPELINE.md) for current features, test results and open release checks.

**SCSE3103, team 404SleepNotFound, 13 December 2026**

The experiment asks whether context can distinguish a Malaysian telephone number from a reference with identical digits. A second test follows an upload through real inference, mask editing, saving and deletion. Both use generated media. Neither relies on a working camera, real customer records or a cloud inference service.

## 1. Set up a clean Windows copy

Use 64-bit Python 3.11 or 3.12, Node 22.12 or newer and PowerShell. Run from a checkout of this revision. Dependencies download during initial setup. Leave room for Python packages, the frontend and temporary video files. A near-limit upload can require two temporary copies.

```powershell
git clone https://github.com/WONGZIQI0212/PrivacyShield-scse3103.git
Set-Location PrivacyShield-scse3103
git switch --detach f8a61c49b092ad35aef2f6cd0eb1dde4022e1bdc
.\scripts\setup.ps1
```

The checkout pins the [13 December demonstration](https://github.com/WONGZIQI0212/PrivacyShield-scse3103/tree/f8a61c49b092ad35aef2f6cd0eb1dde4022e1bdc) so the test inputs and dependencies stay reproducible as development continues. The application code matches the [tested Studio integration](CHECKS.md). For ongoing development, use `git switch main` before creating your own branch.

Setup defaults to the Python 3.11 launcher when creating a virtual environment. To select 3.12 on a new checkout use `.\scripts\setup.ps1 -Python (py -3.12 -c "import sys; print(sys.executable)")`. For an already provisioned environment, `-UseInstalled` skips dependency installation. Setup puts the project in `.venv`, caches packaged RapidOCR weights under `models/` and trains the shared classifier on fictitious rows. It does not overwrite the evaluation registry.

## 2. Run the paired comparison

```powershell
.\.venv\Scripts\python.exe scripts/design_clip.py
```

The [demo script](../scripts/design_clip.py) creates a four-second 960 × 240 MP4 at ten frames per second. It decodes all 40 frames, reads the first frame of each second and passes each token list to both P1 classifiers. It removes its temporary file after the run. An unexpected contextual decision or missing OCR tokens causes a non-zero exit.

| Second | Fictitious card | Format only | Contextual rules |
|---:|---|---|---|
| 0 | English telephone label | PHONE | PHONE |
| 1 | Malay address label | ADDRESS | ADDRESS |
| 2 | Reference with the same digits | PHONE | No candidate |
| 3 | Price | No candidate | No candidate |

These are [observations from the development clip](CHECKS.md), which was used to correct a grouping error. Do not calculate held-out precision or recall from these four scenes.

## 3. Verify the integrated service

```powershell
.\scripts\test.ps1 -Smoke
```

This runs the backend suite, checks the committed contracts for drift, exercises the frontend validators, builds the client, repeats the comparison and runs [real inference through the API](../scripts/smoke_design.py). Inspect the JSON for the actual method, candidate counts, scan failures, live status and saved revision. The API test uses a temporary workspace. Its last check sends a generated JPEG through the WebSocket.

## 4. Demonstrate review in a browser

With Edge installed and port 5173 free, run the following command **before starting any manual servers**.

```powershell
.\.venv\Scripts\python.exe scripts/smoke_design.py --browser
```

The test starts an isolated provider and Vite proxy, uploads a generated VP8 WebM, waits for analysis, opens the original source, adds a mask, saves, reloads and verifies persistence. It expects a 409 refusal on export. Finally it deletes the job and closes both servers. Set `PW_CHANNEL` to `chrome` for installed Chrome.

For a manual demonstration, use two PowerShell windows from the repository root. Run `.\scripts\run-backend.ps1` in the first and `.\scripts\run-frontend.ps1` in the second. Open http://127.0.0.1:5173. To create a disposable browser-compatible example in the ignored private evaluation folder, run

```powershell
.\.venv\Scripts\python.exe -B -c "from scripts.smoke_design import webm, Path; p=Path('evaluation/private/design/demo.webm'); p.parent.mkdir(parents=True,exist_ok=True); assert not p.exists(); webm(p)"
```

Upload that sample. Inspect proposed boxes, add a mask and save. Reload the same review URL. The original media remains visible and unprotected. Stop the servers with Ctrl+C. The manual sample belongs to the user and remains separate from the temporary job copy.

## Limits and access

- The Design profile uses RapidOCR and PyAV. A degraded readiness label is expected when EasyOCR or the standalone FFmpeg/FFprobe executables are absent. Check `/api/v1/health` on the provider. An unavailable OCR engine prevents upload. A missing classifier causes a visible rules fallback.
- The service is local. No trusted phone deployment, tracking, rendering, verified export or final evaluation is claimed. Review masks use sampled positions and can miss motion between samples.
- GitHub access depends on repository permissions. Before handing in the PDF, open the exact link from an account with the same access as the lecturer. Retain the independently executable OCR appendix. Do not make the repository public or upload private media to solve an access problem.
