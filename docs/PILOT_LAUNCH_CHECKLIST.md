# Pilot launch and data collection checklist

**Pilot status: Awaiting Real Participant Responses**

Use this checklist before inviting participants. Do not treat automated test submissions as pilot responses.

## 1. Prepare the evaluation environment

- [ ] Choose the campaign start/end dates and an initial target of approximately 10–20 participants.
- [ ] Use a dedicated production deployment and a dedicated MySQL database for this pilot. The summary API has no campaign/date filter, and the database permits one response per account for the lifetime of that database. Do not reuse a database containing test or prior-campaign responses for a new campaign.
- [ ] Keep test and staging databases separate from the participant database. Never test submissions against the participant database.
- [ ] Have the database administrator take and verify a backup before applying schema changes to any existing database.
- [ ] Review `database/schema.sql` in staging before use. It contains `CREATE DATABASE` and `USE emosense_db`; if `DB_NAME` differs, make sure the reviewed schema/setup targets the intended database. The backend also runs schema initialization at startup and requires the database/table privileges that operation needs.
- [ ] Use a dedicated database account and protected deployment environment variables/secret manager for `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, and `MOODMENTOR_SECRET_KEY`. Do not put credentials in frontend `VITE_*` variables, source control, or this guide.
- [ ] Set `CORS_ORIGINS` to the exact HTTPS frontend origin. Keep development origins out of production unless explicitly required.
- [ ] Configure the intended emotion model/checkpoint using `EMOSENSE_MODEL_DIR`. In staging, perform a representative analysis and verify the actual response's `analysis_metadata.transformer.available` value if BERT inference is a pilot requirement. A successful database health check alone does not verify model availability.
- [ ] After deployment, call `GET /health` and confirm `status` is `healthy` and `database_details` names `MYSQL`. Do not proceed if the service has silently fallen back to SQLite.
- [ ] In staging only, verify registration, login, analysis, recommendation display, protected survey access, and authorized/unauthorized summary access.

## 2. Configure evaluator access

Set the backend `ADMIN_EMAILS` environment variable to a comma-separated list of registered administrator account emails, for example:

```text
ADMIN_EMAILS=pilot-admin@example.com,backup-admin@example.com
```

Replace these placeholders with controlled evaluator accounts. The backend trims whitespace and compares emails case-insensitively. An empty value authorizes no summary access. Each evaluator must register/log in with an account whose email is on the allowlist. Apply the environment value to the backend service and restart/redeploy it before testing.

The pilot summary route is `GET /pilot-evaluation/summary`; dashboard aggregates are under `/admin`. Both require a valid Bearer token **and** an allowlisted email. The verified tests return `401` without authentication and `403` for an authenticated non-allowlisted account. Keep the allowlist minimal and do not distribute low-count aggregates: with one response, the aggregate averages equal that participant's ratings.

## 3. Deploy safely

Use the production procedure in the [deployment guide](DEPLOYMENT.md), with these pilot-specific checks:

1. Provision/backup the intended MySQL database and review the schema in staging before production initialization.
2. Configure the backend environment securely, including the DB settings, strong JWT secret, exact CORS origin, model path if needed, and evaluator allowlist.
3. Run the backend without development reload, behind HTTPS and a trusted reverse proxy. From `backend/`, the project's production-style command is:

   ```powershell
   python -m uvicorn main:app --host 0.0.0.0 --port 8000 --workers 1
   ```

4. Build the frontend with the public API origin. From `frontend/`:

   ```powershell
   npm ci
   $env:VITE_API_BASE_URL = "https://<your-api-origin>"
   npm run build
   ```

5. Host `frontend/dist/` with SPA route fallback to `index.html`; allow only the production frontend origin in backend CORS.
6. Confirm the deployed frontend can register/log in, run an analysis, show recommendations, and open the protected pilot form. Do not submit a survey during this preflight; use staging for any submission tests.

The hosting platform and deployment URL are project-owner choices and are not specified here.

## 4. Invite and support participants

- [ ] Send participants the approved HTTPS application URL and the [participant guide](PILOT_EVALUATION_GUIDE.md).
- [ ] Explain that each participant must use their own account and may submit one response per account.
- [ ] Explain the stored-text and survey privacy notices before participation; do not promise anonymity.
- [ ] Ask participants to complete an actual analysis, review its result and recommendations, and then submit the survey.
- [ ] Do not request private details in reflections or optional comments.
- [ ] Track the evaluation period and participant outreach separately from survey answers. Count participants and valid responses separately in the final report.

## 5. Retrieve numeric aggregate results

The existing summary API returns `participant_count`, `valid_response_count`, average ratings, the number of overall ratings of 4 or 5, satisfaction percentage/target status, and counts of non-empty optional comments/suggestions. It does **not** return raw comments, qualitative themes, or a date-filtered/campaign-specific result.

PowerShell example: it prompts for the evaluator email and a masked password, obtains a token from `POST /login`, then calls the summary endpoint. Set the API base URL to the deployed origin without a trailing slash. The script prints only the summary response; do not log or share the token.

```powershell
$ApiBaseUrl = "https://<your-api-origin>"
$EvaluatorEmail = Read-Host "Evaluator account email"
$SecurePassword = Read-Host "Evaluator password" -AsSecureString
$PasswordPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($SecurePassword)
try {
    $Password = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($PasswordPointer)
    $LoginBody = @{ email = $EvaluatorEmail; password = $Password } | ConvertTo-Json
    $Login = Invoke-RestMethod `
        -Method Post `
        -Uri "$ApiBaseUrl/login" `
        -ContentType "application/json" `
        -Body $LoginBody
    $Headers = @{ Authorization = "Bearer $($Login.access_token)" }
    $Summary = Invoke-RestMethod `
        -Method Get `
        -Uri "$ApiBaseUrl/pilot-evaluation/summary" `
        -Headers $Headers
    $Summary | ConvertTo-Json -Depth 6
}
finally {
    if ($PasswordPointer -ne [IntPtr]::Zero) {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($PasswordPointer)
    }
    $Password = $null
    $LoginBody = $null
    $Login = $null
    $Headers = $null
    $SecurePassword = $null
    $EvaluatorEmail = $null
}
```

An empty evaluation returns zero participants/responses, `null` averages, `null` satisfaction percentage, and `null` target status. Do not interpret that as 0% satisfaction.

## 6. Satisfaction definition

The implementation matches the requested definition:

```text
satisfaction percentage =
  (valid overall_satisfaction ratings of 4 or 5
   / total valid overall_satisfaction ratings) * 100
```

The API uses `high_satisfaction_count / valid_response_count`, rounds the percentage to two decimal places, and sets `satisfaction_target_met` to true when the result is at least 80. The denominator includes only rows with consent and all eight ratings in the 1–5 range. If there are no valid responses, percentage and target status are `null` (not achieved or missed). The summary also reports distinct participant count separately from valid response count.

## 7. Qualitative feedback and report

The API intentionally omits free-text comments. It reports only counts for responses with written feedback and suggestions. To report positive themes and improvement areas, an authorized evaluator must use an approved, access-controlled qualitative review process, summarize themes without publishing quotes or identifying details, and avoid sharing raw comments. There is no pilot-comment export endpoint.

Complete the empty fields in the [pilot evaluation report](../reports/milestone6_pilot_evaluation_report.md) from the actual campaign period and numeric summary. Do not include automated test records, individual responses, or unsupported conclusions. Keep the status **Awaiting Real Participant Responses** until real participant submissions have been collected and reviewed.
