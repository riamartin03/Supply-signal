# SupplySignal Kerala

A full-stack, evidence-led commodity data-quality and market-intelligence application for Kerala. It combines public DES-style observations, synthetic demonstration transactions, statistical anomaly detection, human review, tamper-evident audit history and privacy-preserving business aggregation.

> **Prototype data notice:** The bundled seed data and CSV examples are synthetic demonstration data, not official live DES observations. Replace them only with lawfully obtained public datasets and retain source/provenance information. Official source records are treated as read-only. No business-level transactions are exposed to general analysts.

## Technology
- Frontend: React 18, TypeScript, Vite, Tailwind CSS, React Router, Axios, Recharts, React-Leaflet, Lucide.
- Backend: Python 3.12, FastAPI, Pydantic, SQLAlchemy 2, Alembic, JWT, Pandas/NumPy/scikit-learn.
- Database: Neon hosted PostgreSQL (primary); SQLite fallback for quick local smoke tests.

## Architecture
See [docs/architecture.md](docs/architecture.md), [docs/database_schema.md](docs/database_schema.md) and [docs/api_documentation.md](docs/api_documentation.md). The frontend talks to FastAPI; only the backend connects to Neon. Swagger docs: `http://localhost:8000/docs`.

## 1. Prerequisites (Windows)
1. Install **Python 3.12** from https://www.python.org/downloads/windows/ and select **Add Python to PATH**.
2. Install **Node.js LTS** from https://nodejs.org/ (npm is included).
3. Install VS Code (recommended): https://code.visualstudio.com/.
4. Create a free Neon account at https://neon.tech/ and create a PostgreSQL project/database. Choose a region suitable for your users.

No Docker and no local PostgreSQL server are required. PostgreSQL runs remotely on Neon.

## 2. Configure Neon
In the Neon project dashboard, open **Connect**, select your database and obtain the connection string. Use the pooled connection string if your Neon plan offers it. Ensure it includes SSL (`sslmode=require`). SQLAlchemy/psycopg format:

```text
postgresql+psycopg://USER:PASSWORD@HOST/DATABASE?sslmode=require
```

Copy `backend/.env.example` to `backend/.env` and edit it:

```env
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST/DATABASE?sslmode=require
SECRET_KEY=replace_with_a_long_random_secret
ACCESS_TOKEN_EXPIRE_MINUTES=60
CORS_ORIGINS=http://localhost:5173
ENVIRONMENT=development
MIN_BUSINESSES_FOR_AGGREGATION=5
```

Keep the URL and secret private. Never put them in frontend files or commit `.env`. If Neon provides `postgresql://` rather than `postgresql+psycopg://`, change the prefix to `postgresql+psycopg://` while retaining the host, database, credentials and query parameters.

## 3. Backend installation (Terminal 1 — PowerShell)
Open PowerShell in the extracted `SupplySignal-Kerala` folder:

```powershell
cd backend
python -m venv venv
.env\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env with your Neon DATABASE_URL and a unique SECRET_KEY
```

If PowerShell blocks activation for this terminal, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, then activate again. You can alternatively use Command Prompt: `venv\Scripts\activate.bat`.

## 4. Create schema and seed demonstration data (Terminal 1)
From the `backend` folder with venv activated and `.env` configured:

```powershell
alembic upgrade head
python scripts/seed.py
```

The app also creates missing metadata tables on startup for convenient development, but Alembic is the schema migration workflow. Run migrations after model/schema changes. The seed script is safe to re-run for the bundled demo data.

## 5. Start backend (Terminal 1)
Still in `backend`:

```powershell
uvicorn app.main:app --reload
```

Check `http://localhost:8000/health` and API docs at `http://localhost:8000/docs`.

## 6. Frontend installation and start (Terminal 2 — PowerShell)
Open a second PowerShell window in the project root:

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

Open `http://localhost:5173`. The frontend API base URL defaults to `http://localhost:8000/api`; override it with `VITE_API_URL` in `frontend/.env` if needed. Restart Vite after changing `.env`.

## 7. Demonstration accounts
After running the seed script:

| Role | Email | Password |
|---|---|---|
| Administrator | `admin@supplysig.local` | `admin12345` |
| Data reviewer | `reviewer@supplysig.local` | `review12345` |
| Shop / wholesaler | `shop@supplysig.local` | `shop12345` |
| General analyst | `analyst@supplysig.local` | `analyst12345` |

These credentials are for local demonstration only. Change them before any real deployment. Public registration permits analyst and shop roles only; privileged roles are seeded/admin-managed.

## 8. Main workflows
- **Overview:** dashboard cards and price trend come from backend endpoints.
- **DES Data:** reviewers/admins upload CSV files. Rows retain their original payload; invalid fields create quality issues.
- **Data Quality:** reviewer/admin runs validation and filters issues.
- **Anomalies:** reviewer/admin runs IQR/Z-score detection. A statistical flag is not proof of an error, fraud or manipulation.
- **Billing:** shop users submit transactions and import CSV; API scopes access to their own business.
- **Review Centre:** reviewer/admin marks issues reviewed or rejects them; actions are audited. Correction proposals are separate records.
- **Audit:** reviewer/admin verifies the SHA-256 hash chain. This is tamper-evident application-level auditing, not guaranteed immutability against privileged database changes.
- **Market Intelligence:** DES district/commodity aggregates are shown. Contributed business aggregates are suppressed unless the distinct-business count reaches `MIN_BUSINESSES_FOR_AGGREGATION` (default 5).
- **AI Insights:** deterministic evidence-based explanations work without an LLM key.

## 9. CSV formats
DES upload accepts common headings: `commodity` (or `crop`), `district`, `date` (or `observed_on`), `price`, `unit`, and optional `market`. Transaction import requires `commodity,quantity,unit,unit_price,transaction_date`. Example files are in `data/`.

## 10. Tests
Backend (PowerShell, from `backend` with venv activated):

```powershell
$env:DATABASE_URL="sqlite://"
pytest -q
```

Frontend (from `frontend`):

```powershell
npm install
npm test
npm run build
```

Use a separate Neon branch/database for integration testing. Never point tests at production data.

## 11. Geographic boundaries
The project does not bundle unverified district polygons. `data/geojson/README.md` explains where to add a verified, appropriately licensed Kerala district GeoJSON. Until then, Market Intelligence displays actual district-level tabular summaries and does not fabricate map boundaries. A choropleth is intentionally not shown without verified geometry.

## 12. Troubleshooting
- **`python` not recognized:** reinstall Python 3.12 with “Add Python to PATH”; reopen PowerShell. Try `py -3.12` in place of `python`.
- **`node` / `npm` not recognized:** install Node.js LTS, reopen terminal, run `node -v` and `npm -v`.
- **Venv activation blocked:** use `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`; then `venv\Scripts\Activate.ps1`. Or use Command Prompt activation.
- **Missing Python package:** activate `backend\venv` and rerun `pip install -r requirements.txt`.
- **Invalid Neon URL:** verify username, password, host, database and URL-encode reserved password characters. Use `postgresql+psycopg://` and `sslmode=require`.
- **SSL / connection failure:** copy the latest Neon connection string, ensure network access, SSL mode is required, and try the pooled endpoint if connection limits are reached.
- **Migration failure:** verify `.env` is loaded from `backend`, check Neon connectivity, then run `alembic current` and `alembic upgrade head`. Do not delete production tables to resolve a migration error.
- **CORS error:** set `CORS_ORIGINS=http://localhost:5173` in backend `.env`, restart FastAPI, and ensure frontend uses the same origin.
- **Frontend cannot reach API:** check backend is running at port 8000, visit `/health`, verify `VITE_API_URL`, then restart Vite.
- **401 after login:** sign in again; JWT tokens expire after the configured duration.

## 13. Deployment notes
For a later deployment, host the API and frontend separately, use managed secret storage, configure exact CORS origins, enforce HTTPS, rotate keys, create database backups, add rate limiting and structured monitoring, run a security review, and use a production migration process. This project is not security-certified and should not be represented as a government-certified service.

## Scope and implementation notes
The current project includes a functional React/FastAPI integrated workflow for login, dashboard, CSV import, validation, statistical detection, transaction entry/import, review actions, audit verification and protected aggregate APIs. The district map is deliberately deferred until verified GeoJSON is supplied. User management is a read-only admin view in this build. Notifications are represented in the database schema but do not yet have a full notification centre. Transaction export and editable correction-value UI are future extensions; the API includes the core transaction update and correction proposal operations. These limits are disclosed rather than replaced with fake controls.
