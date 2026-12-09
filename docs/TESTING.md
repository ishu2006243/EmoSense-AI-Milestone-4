# Testing and verification

This page separates the latest Stage 6 checks from the historical Stage 3 and Stage 4 records. Follow the [installation guide](INSTALLATION.md) to prepare the Python environment.

## Run automated tests

From `backend/` in PowerShell:

```powershell
python -m pytest .\tests -q
```

For environments where import-time database initialization must not touch the configured database, run the suite from an isolated project copy with `DB_USER` unset and a temporary SQLite database.

From `frontend/`:

```powershell
npm test
npm run build
```

Vitest runs the frontend tests; the production build writes to `frontend/dist/`.

## Stage 6 verification

| Check | Result | Notes |
|---|---|---|
| Backend pytest suite | **79 passed** | Full suite, including pilot request validation, authentication, duplicate prevention, per-account status, allowlist authorization, empty aggregates, satisfaction calculation, and de-identification. Executed from a temporary project copy with isolated SQLite. |
| Frontend Vitest suite | **17 passed** | Includes pilot form helper validation, authenticated API routes, duplicate handling, and readable FastAPI validation errors. |
| Production frontend build | **Succeeded** | Vite emitted a 664.79 kB main JavaScript chunk, above its 500 kB advisory threshold. |
| Live pilot form/API check | **Passed** | Registration, protected route, required-rating validation, actual authenticated submission, post-submit status, duplicate-state handling, logout, and protected-route redirect were exercised with a temporary SQLite-backed backend and no mocked API responses. The synthetic test submission was isolated and excluded from participant results. |
| Pilot-page viewport check | **Passed** | No horizontal overflow observed at 320, 390, 768, or 1,280 CSS pixels. |

This verifies the feedback feature, not the collection of real pilot feedback. No participant responses from the live check are included in the Stage 6 report.

## Historical Stage 3 integration

Stage 3 was previously recorded as a live frontend/backend check using an isolated SQLite database, two test users, and the available local BERT checkpoint; API responses were not mocked. Its recorded coverage included:

- Registration, login, logout, protected-route redirects, and invalid-token session clearing.
- Authenticated emotion analysis, transformer-backed response, and recommendation display.
- Saving/retrieving analyses and history search, emotion/date filters.
- Authenticated CSV/PDF downloads and user-level export isolation.

The Stage 3 record listed 93 backend tests and 12 frontend tests at that time. The current Stage 6 suite reports 79 backend and 17 frontend tests; these are stage-specific recorded counts and should not be combined. See the [Stage 3 integration report](../reports/milestone4_stage3_integration_report.md).

## Stage 6 pilot evaluation status

- No real participant feedback has been collected for the [Stage 6 report](../reports/milestone6_pilot_evaluation_report.md).
- The 80% overall satisfaction target has **not been evaluated**.
- Automated test responses and the isolated browser submission are test data, not participant evidence.
- The Stage 6 live form check did not run emotion analysis/BERT inference; the earlier Stage 3 report covers the separate live analysis flow.

## Limitations

- Browser verification was interactive rather than a committed reusable E2E suite; frontend unit tests use Vitest without a DOM test environment.
- Pilot endpoints and form were exercised with isolated SQLite, not against a production MySQL deployment.
- The production build's large-chunk advisory remains.
- No production deployment, real participant evaluation, qualitative feedback themes, or satisfaction-target result is claimed.
