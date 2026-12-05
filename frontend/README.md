# PrivacyShield frontend (P2)

Imported from the user-provided `Group Project/ps` folder on 5 December 2026.
This is a contract-v1 prototype. The repository currently requires contract v3;
it is **not yet compatible or release-complete**. See
[`../docs/P2_FRONTEND_ASSESSMENT.md`](../docs/P2_FRONTEND_ASSESSMENT.md) for the
requirements comparison and observed limitations. The design reference was
copied unchanged into `docs/PrivacyShield_P2_Frontend_Design_Requirements_v2.md`.

Mock mode is visibly labelled and restricted to development. Mock progress,
detections, report counts and ready states are artificial; they are not project
evaluation or a protected video. `public/sample.mp4` is absent. Do not commit
private footage. No real backend or OCR integration has been established.

- `npm install`, then `npm run dev:mock` (fixtures, no backend) or `npm run dev` (proxies /api/v1 to FastAPI :8000).
- Mock mode plays `public/sample.mp4` (put a staged 1280x720 clip there). Use fictitious data only.
- The imported wire types target the older v1 design; migrate them to current `CONTRACTS.md` v3 before real integration.

## Checks

Use `npm ci` to install the locked dependencies. `npm run build` checks TypeScript
and bundles the app. `npm test` runs six pure coordinate/keyframe checks using
Node's TypeScript stripping (use Node 22.18+; verified here with Node 25.9.0).
`npm run test:browser` uses installed Google Chrome with isolated profiles, starts
mock/API-mode Vite on ports 5175/5176, and intercepts test backend responses.
Stop any other servers using those ports first. To use a managed Chromium:

```powershell
npx playwright install chromium
$env:PW_CHANNEL = 'chromium'
npm run test:browser
```

Browser observation tests reproduce known shortcomings as well as checking UI
behaviour. A green observation run is not project acceptance. Screenshots and
reports stay under ignored test-output directories. The six-coordinate/seven-
browser results belong to this import, not to the superseded frontend's tests.
