# Milestone 4 — Stage 3 Integration Test Report

**Status: COMPLETE**
**Run date:** 2026-12-04

## Test environment

- Exercised the Vite frontend against the running FastAPI backend using the existing frontend API client.
- Used an isolated temporary SQLite database and two test accounts; the configured application database was not used.
- The local selected BERT emotion checkpoint was available and ran for the live analysis requests. API responses were not mocked.

## Results

| Area | Result |
| --- | --- |
| Registration and login | Passed. Frontend registration and login reached the backend and established authenticated sessions. |
| Authentication and protected routes | Passed. Anonymous access redirected to login; valid login returned to the requested route. A second account received 404 for another user's analysis. |
| Emotion analysis | Passed. Live submissions returned HTTP 201 and used the available transformer model. |
| Recommendations | Passed. Recommendations appeared on the analysis results and history pages. Reloading a saved result retrieved its three recommendations from the backend and rendered them. |
| Save and retrieve history | Passed. New analyses were persisted, listed, and retrievable as individual records. |
| History search and filters | Passed. Search, emotion, today, and custom date range filters returned the expected record. |
| CSV export | Passed. The frontend created the expected CSV download blob from the authenticated backend response. The CSV content contained the signed-in user's record and excluded the other account's record. |
| PDF export | Passed. The frontend created a non-empty PDF download blob with the expected filename and PDF signature. The generated PDF content was decoded and confirmed to include only the signed-in user's record. |
| Export authentication and isolation | Passed. Both accounts' CSV and PDF exports contained only their own data. An unauthenticated export returned HTTP 401. |
| Logout and session handling | Passed. Logout blocked protected routes. An invalid stored token received a real HTTP 401, was cleared from browser storage, and redirected to login. |
| Backend tests | Passed: `93 passed` (`pytest -q`). |
| Frontend tests | Passed: `12 passed` (`npm test`). |
| Production build | Passed: `npm run build`. Vite reported that the 656.14 kB main JavaScript chunk exceeds its 500 kB advisory threshold. |

**Failed application checks:** None.

## Files changed

- Added this integration test report.
- The production build generated/updated `frontend/dist/index.html`, `frontend/dist/assets/index-BYx6nAvi.css`, and `frontend/dist/assets/index-D71psT9C.js`.
- No application source files, API contracts, database schema, or model files were changed; no confirmed product defect required a fix.

## Remaining limitations

- The browser-to-backend flow was executed live, but no reusable automated browser E2E suite was added to the repository.
- Integration used isolated SQLite rather than the configured MySQL deployment.
- The embedded browser did not expose a native download-event notification. The frontend export click was instead instrumented to confirm its download anchor and actual response blob; export contents were also checked against the live backend responses.
- The production build's large-chunk advisory remains.
