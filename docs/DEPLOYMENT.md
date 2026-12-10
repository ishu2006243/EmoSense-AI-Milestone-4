# Deployment guide

This guide describes considerations for deploying the existing application. It is not evidence that the project has been deployed; deployment has not been verified. Review the unresolved model-validation and mobile-layout limitations in the [README](../README.md) before release.

## Production requirements

- Python 3.10+ runtime for the backend and Node.js 18+ for the frontend build.
- A production MySQL instance and a dedicated, least-privilege application account.
- A secret manager or protected environment configuration for JWT and database secrets.
- A compatible local model artifact if transformer inference is intended. Transformer inference can be unavailable and fall back to the lexical baseline when no usable checkpoint is configured.
- A reverse proxy or managed ingress providing HTTPS, request limits, and controlled routing to the API and frontend.
- Monitoring, database backups, log retention controls, and an explicit policy for retention/deletion of stored analysis text.

## Environment configuration

Configure backend variables using the deployment platform's secret/environment facility. Do not bake `.env` files, JWT secrets, database passwords, access tokens, or real user data into images, source control, build arguments, frontend bundles, or logs.

Required/important backend values:

- `MOODMENTOR_SECRET_KEY` (or its supported alias `JWT_SECRET_KEY`): unique, high-entropy signing secret.
- `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`: production MySQL connection.
- `CORS_ORIGINS`: comma-separated, exact trusted frontend origins using HTTPS in production.
- `JWT_ALGORITHM` and `ACCESS_TOKEN_EXPIRE_MINUTES`: configure in accordance with the deployment's security policy.
- `EMOSENSE_MODEL_DIR`: path to an approved local checkpoint, if transformer inference is enabled.
- `EMOSENSE_EMOTION_THRESHOLD`: optional 0–1 threshold override.
- `ADMIN_EMAILS`: optional comma-separated allowlist of registered account emails authorized for the admin dashboard and de-identified pilot aggregates. Configure only in the backend environment.

`VITE_API_BASE_URL` is a frontend build-time value pointing to the public API origin. It is not secret. Never put backend signing keys or database credentials in any `VITE_*` setting.

## Database deployment

1. Provision MySQL and create the application database/account using your organization's access-control process.
2. Review and apply [`../database/schema.sql`](../database/schema.sql), or use the existing initialization routine with the required database privileges.
3. Use a dedicated account rather than a database administrator account. Grant only the database/table privileges needed for application operation and schema initialization.
4. Configure backend DB variables, then verify the active connection with `GET /health` from a trusted network.
5. Configure encrypted backups, restore procedures, retention limits, and monitoring.

The backend has a persistent SQLite fallback for local resilience/development. Do not treat a successful API startup as proof that production MySQL is active; explicitly verify the database health result. Production systems should alert on degraded or fallback operation rather than silently relying on a local SQLite file.

Analysis text, metadata, recommendations, and feedback are stored in the database. Establish a lawful basis/consent process, access policy, retention/deletion schedule, and backup protection before storing real user data.

Pilot survey responses are associated with account IDs to enforce one response per account. Restrict dashboard and aggregate access through `ADMIN_EMAILS`; participant status is user-scoped and the summary APIs return aggregate ratings/counts only, never raw comments. Participants are reminded not to include identifying or sensitive details in free text.

## Backend deployment

Install the backend from `backend/pyproject.toml` in a clean virtual environment or container:

```powershell
Set-Location .\backend
python -m pip install --upgrade pip
python -m pip install .
```

For Linux/container shells, use the equivalent `python -m pip` commands. `backend/requirements.txt` also declares ReportLab and can be used to install the runtime dependencies; the pyproject path additionally installs the package and CLI entry point.

Run Uvicorn without development reload:

```powershell
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --workers 1
```

Run from the `backend/` directory, with environment variables supplied by the deployment platform. Put Uvicorn behind a TLS-terminating reverse proxy/load balancer; do not expose an unauthenticated development server directly to the Internet. Start with one worker and measure resource use before scaling: each process may load its own transformer checkpoint. Do not use `--reload` in production.

FastAPI exposes `/docs`, `/redoc`, and `/openapi.json` by default; if public API documentation is not desired, restrict those paths at the proxy or make an intentional application configuration change and test it.

## Frontend build and hosting

Build from `frontend/`:

```powershell
Set-Location .\frontend
npm ci
$env:VITE_API_BASE_URL = "https://<your-api-origin>"
npm run build
```

The generated static assets are in `frontend/dist/`. Publish them using the chosen static host/CDN and configure SPA route fallback to `index.html`. The `VITE_API_BASE_URL` value is embedded in the build, so rebuild when changing the API origin.

Allow only the deployed frontend origin in backend `CORS_ORIGINS`. The local Vite origin should not be included in a production allowlist unless it is intentionally needed. Verify HTTPS, static asset caching, and client-side routes at the hosting layer.

## CORS and authentication security

- Use exact trusted origins; avoid wildcard origins for authenticated production traffic.
- Serve both frontend and API through HTTPS.
- Keep JWT secrets private and rotate them through the platform's secret manager.
- The current browser client stores the bearer token using its existing frontend authentication mechanism (local storage). Protect against cross-site scripting, use a restrictive Content Security Policy where feasible, and assess whether an HttpOnly-cookie design is required by the deployment's threat model.
- Keep token lifetime appropriate for the application; implement revocation/refresh only through a separately designed and tested change.
- Rate-limit registration, login, and analysis endpoints at the edge; the project does not itself constitute a complete abuse-prevention layer.
- Do not log request authorization headers, raw passwords, full JWTs, or analysis text. Limit access to operational logs.
- Restrict database network access to the backend and use least-privilege credentials.
- Consider restricting Swagger/OpenAPI routes and health detail exposure at the edge.

## Model files and ML limitations

Model weight files are excluded by `.gitignore` and may not be present after a fresh clone or image build. If transformer inference is required:

1. Complete model training and independent evaluation.
2. Review/promote a specific checkpoint as a release artifact.
3. Include the model config, weights, tokenizer files, and compatible 28-label mapping in a controlled artifact store or mounted read-only volume.
4. Set `EMOSENSE_MODEL_DIR` to the artifact directory and test a representative inference request before release.
5. Monitor memory and latency for the actual deployment environment.

The current reports mark model selection smoke-only/not promotable and full-split training incomplete. A local checkpoint's presence does not establish that it is validated. Do not publish accuracy, clinical-suitability, or model-quality claims without a reproducible evaluation.

The safety trigger and emotion labels are not clinical or emergency services. Display the project's limitations/disclaimer and provide appropriate locally reviewed help resources if this application is offered to real users.

## Release verification checklist

- [ ] Verify `GET /health` reports the intended production database.
- [ ] Verify registration/login and expired/invalid token handling over HTTPS.
- [ ] Verify history, details, dashboard, feedback, and both exports are scoped to the authenticated user.
- [ ] Verify pilot submission is authenticated and unique per account, and the summary endpoint rejects non-allowlisted accounts.
- [ ] Verify CSV and PDF downloads and empty-history handling.
- [ ] Verify CORS permits the production frontend and rejects unintended origins.
- [ ] Verify no secrets or user text appear in build output or application logs.
- [ ] Restore a database backup in a non-production environment.
- [ ] Test responsive pages, including narrow 320/390 px viewports; earlier manual checks reported horizontal overflow on Landing, Dashboard, and Results at those widths. Stage 3 did not retest narrow viewports.
- [ ] Review model release status and documentation before enabling transformer predictions for users.

No hosted deployment or production security certification is claimed by this repository documentation.

For the latest test results and the scope of live frontend/backend integration checks, see [Testing and verification](TESTING.md).
For evaluator allowlisting, campaign isolation, participant invitations, and summary retrieval, follow the [pilot launch checklist](PILOT_LAUNCH_CHECKLIST.md).
