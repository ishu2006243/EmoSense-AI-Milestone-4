# Installation guide

This guide describes a local Windows/PowerShell setup for the existing project. Equivalent commands can be used on macOS/Linux by adjusting virtual-environment activation and path separators.

## Prerequisites

- Python 3.10 or newer.
- Node.js 18 or newer and npm.
- MySQL 8.x for the preferred database configuration. MySQL is optional for local development because the backend can fall back to SQLite.
- Git or a downloaded project copy.
- For transformer inference: a compatible local model checkpoint and sufficient memory for its model weights. A checkpoint is not guaranteed to be present in a fresh clone.

## Backend environment

Run these commands from the repository root:

```powershell
Set-Location .\backend
python --version
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

The editable install from `backend/pyproject.toml` is the recommended package installation path. It installs the backend package and its `moodmentor` CLI entry point. The alternative `backend/requirements.txt` also declares ReportLab, which is imported by the PDF export endpoint, along with the runtime, test, and ML dependencies. PyTorch/Transformers and the ML tooling can take significant disk space; use the official PyTorch installation selector if a specific CUDA build is required.

The existing `start_project.bat` creates a repository-root `.venv` and installs `backend/requirements.txt` only when that environment does not exist. For a predictable manual setup, use the backend-local virtual environment and commands in this guide.

## Environment configuration

Edit `backend/.env` after copying the example. Do not commit `.env` or paste real secrets into documentation, issue trackers, or logs.

| Variable | Purpose | Guidance |
|---|---|---|
| `MOODMENTOR_SECRET_KEY` | JWT signing secret; `JWT_SECRET_KEY` is accepted as an alternative | Required. Generate a unique high-entropy secret and keep it outside source control. |
| `JWT_ALGORITHM` | JWT algorithm | Defaults to `HS256`; use the project-supported algorithm consistently. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Token lifetime | Defaults to 1440 minutes. Consider a shorter production lifetime. |
| `DB_HOST`, `DB_PORT` | MySQL address | Usually `localhost` and `3306` for local MySQL. |
| `DB_USER`, `DB_PASSWORD`, `DB_NAME` | MySQL account and database | Configure a dedicated account with the privileges needed to initialize/use the schema. `DB_NAME` defaults to `emosense_db`. |
| `CORS_ORIGINS` | Comma-separated allowed browser origins | Include the exact frontend origin, such as `http://localhost:5173`, for local development. |
| `EMOSENSE_MODEL_DIR` | Local transformer checkpoint directory | Defaults to `backend/models/selected_emotion_model`; use an absolute path or a path relative to the project root. |
| `EMOSENSE_EMOTION_THRESHOLD` | Optional transformer threshold override | Numeric value between 0 and 1. When unset, inference uses the checkpoint's stored best threshold when available, otherwise the code default. |
| `PORT` | Port used by the `python main.py` entry point | Defaults to 8000. When using Uvicorn directly, specify its `--port` option. |
| `PILOT_EVALUATION_ADMIN_EMAILS` | Comma-separated evaluator account email allowlist | Optional. Only authenticated matching accounts can call `/pilot-evaluation/summary`. Leave empty when evaluator access is not configured. |

The example `.env` contains placeholder values only. Replace placeholders locally. The frontend's separate `frontend/.env` uses `VITE_API_BASE_URL`, normally `http://localhost:8000`; this value is public configuration, not a secret.

### Database setup

The schema is in [`../database/schema.sql`](../database/schema.sql). With MySQL configured in `backend/.env`, run the initialization/health-check script from the repository root:

```powershell
.\backend\.venv\Scripts\python.exe .\database\init_db.py
```

The script loads `backend/.env`, imports the existing database manager, and reports the active database health. The backend's MySQL setup initializes/ensures its schema when configured; the MySQL account therefore needs the required database/table creation and application privileges. Review `database/schema.sql` before applying it to an existing database.

If MySQL is not configured or cannot be reached, the backend can use persistent local SQLite at `database/emosense_local.db`. Do not treat this fallback as a production database failover strategy; verify the active database with `GET /health`.

### Model setup

Transformer inference is optional. The application uses a compatible checkpoint from `EMOSENSE_MODEL_DIR` when one is available; otherwise it continues with VADER and the lexical emotion baseline. A usable checkpoint needs its model config, model weights (`model.safetensors` or `pytorch_model.bin`), and required tokenizer files. Configuration must align with the 28-label GoEmotions output mapping used by `ml/config.py`; the inference code supports mapping metadata from the checkpoint or a compatible `label_mapping.json`.

Large weight files are excluded by the repository's `.gitignore`, so the presence of a model directory in one development workspace does not mean a fresh clone includes the weights. Obtain a reviewed model artifact through the project's approved training process and place it in a local directory; do not commit large or unreviewed weights. Set `EMOSENSE_MODEL_DIR` to that directory, then restart the backend.

The ML scripts are under `ml/`, including `train_bert.py`, `train_distilbert.py`, and `evaluation.py`. The GoEmotions dataset/cache is under `data/go_emotions/`. Training may download base models/dataset artifacts and requires additional disk, memory, and potentially GPU resources. The current report [`../reports/selected_model.json`](../reports/selected_model.json) marks model selection smoke-only/not promotable and says full-split training was not completed. No model quality claim is implied by installing or loading a checkpoint.

## Start the backend

With the backend virtual environment active and from `backend/`:

```powershell
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

The API is available at `http://127.0.0.1:8000`; Swagger UI is at `http://127.0.0.1:8000/docs`. `--reload` is for development only.

Alternatively, from `backend/`, run `python main.py` for development. This entry point enables reload, binds to `0.0.0.0`, and uses the optional `PORT` environment variable (default `8000`); use the Uvicorn command above for an explicit local bind address. Do not expose this reload-enabled entry point as a production server.

Alternatively, after installing the package, the `moodmentor` CLI is available. Run `moodmentor --help` to see its supported options.

## Frontend setup and run

In a second terminal from the repository root:

```powershell
Set-Location .\frontend
npm ci
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
npm run dev
```

Vite serves the development app on port 5173. Confirm `frontend/.env` contains the correct API URL and `backend/.env` allows `http://localhost:5173` in `CORS_ORIGINS`. The conditional copy commands preserve any existing local `.env`; edit it instead if it already exists.

## Optional feedback analytics dashboard

The Streamlit dashboard uses the API's login and feedback routes; it does not connect directly to MySQL. With the backend virtual environment active, from the repository root:

```powershell
python -m pip install -r .\dashboard\requirements.txt
python -m streamlit run .\dashboard\feedback_dashboard.py
```

Set `EMOSENSE_API_BASE_URL` if the backend is not at `http://localhost:8000`.

## Tests and production build

From `backend/`:

```powershell
python -m pytest tests/ -v
```

From `frontend/`:

```powershell
npm test
npm run build
```

The frontend production output is written to `frontend/dist/`. See [API reference](API_REFERENCE.md) for request examples and [deployment guide](DEPLOYMENT.md) before exposing the service publicly.

For the recorded automated and live integration test scope and results, see [Testing and verification](TESTING.md).

For participant instructions and privacy details, see the [pilot participant guide](PILOT_EVALUATION_GUIDE.md). Before inviting participants, follow the [pilot launch checklist](PILOT_LAUNCH_CHECKLIST.md). Do not use real participant data in development or automated test databases.
