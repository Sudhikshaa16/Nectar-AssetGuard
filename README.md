# Nectar AssetGuard — AI Asset Health Prediction

**Monitor. Predict. Prevent.**

Nectar AssetGuard is an end-to-end AI-powered predictive maintenance platform built for monitoring critical facility and industrial equipment—Chillers, Water Pumps, Generators, Air Handling Units (AHUs), and Elevators. It connects sensor telemetry ingestion and preprocessing with machine learning failure prediction, explainable AI (SHAP), remaining useful life (RUL) estimation, Gemini-powered maintenance guidance, deduplicated alerting, and role-based work order execution.

---

## 1. Problem Statement

Buildings and industrial facilities rely on continuous operation of physical assets. Reactive maintenance ("fix after failure") causes costly unplanned downtime, emergency repair premiums, and safety hazards, while rigid calendar-based preventive schedules waste technician hours on healthy machines and still miss sudden degradation between inspection intervals.

## 2. Proposed Solution

Nectar AssetGuard implements a closed-loop predictive maintenance workflow:
1. **Asset Register & Thresholds**: Manage equipment across buildings with configurable normal, warning, critical, and physical validity bounds.
2. **Telemetry Ingestion & Preprocessing**: Ingest real-time REST or batch CSV sensor readings (`temperature`, `vibration`, `pressure`, `power_draw`, `runtime_hours`), automatically quarantining physically impossible or malformed measurements and detecting stale/missing feeds.
3. **Independent Health Scoring (0–100)**: Calculates weighted sensor health (`Good` 80–100, `Watch` 50–79, `Critical` 0–49) with short-term trend penalties.
4. **ML Failure Prediction & RUL**: Uses a trained `RandomForestClassifier` (24-hour failure risk probability) and `RandomForestRegressor` (RUL in operating hours with tree-ensemble uncertainty bounds), strictly enforcing cold-start (`insufficient_data`) and stale-data guards.
5. **Explainable AI (SHAP)**: Explains individual asset predictions via `shap.TreeExplainer`, surfacing which sensor features increased or decreased failure risk compared to asset-specific normal ranges.
6. **LLM Maintenance Recommendations**: Integrates Google Gemini (with deterministic rule-based fallback when `GEMINI_API_KEY` is unset or unavailable) to generate structured inspection guidance grounded strictly in verified telemetry.
7. **Alert Deduplication & Work Orders**: Groups repeated occurrences of the same active issue per asset, prevents duplicate work orders, and enforces role-based execution from assignment to completion and permanent maintenance history logging.

---

## 3. Technology Stack & Rationale

| Layer | Technology | Rationale |
|---|---|---|
| **Frontend** | React 18, Vite, JavaScript, Tailwind CSS, Recharts, Axios, React Router | Fast modular SPA development, clean enterprise UI styling, responsive telemetry charts, and simple JWT interceptor integration. |
| **Backend** | Python 3.11, FastAPI, SQLAlchemy 2.0, Pydantic v2 | High-performance async-capable REST APIs, automatic Swagger/OpenAPI docs, strict input validation, and clean relational ORM modeling. |
| **Auth & Security** | PyJWT, bcrypt | Industry-standard stateless bearer authentication and salted adaptive password hashing. |
| **Database** | SQLite (`PRAGMA foreign_keys=ON`) | Zero-infrastructure local execution with full relational foreign-key constraints and unique/composite indexing. |
| **AI / ML** | Pandas, NumPy, Scikit-learn, Joblib, SHAP | Transparent, well-calibrated tree ensembles (`RandomForestClassifier` / `RandomForestRegressor`) with exact `TreeExplainer` local feature attribution. |
| **LLM** | Google Gemini API (`httpx`) + Rule-Based Fallback | Natural-language advisory guidance with deterministic resilience when API keys or network access are unavailable. |
| **Testing** | Pytest, FastAPI `TestClient` | Fast isolated end-to-end API, RBAC, ML, and edge-case verification using temporary SQLite databases. |

---

## 4. System Architecture

```mermaid
flowchart LR
    SIM["Sensor Simulator / CSV / IoT Gateway"] -->|REST / CSV| API["FastAPI Backend"]
    UI["React + Vite + Tailwind UI"] -->|JWT + Axios| API
    API --> PRE["Preprocessing & Quarantine"]
    PRE --> DB[("SQLite Relational DB")]
    PRE --> HS["Health Score Engine (0-100)"]
    PRE --> ML["ML Service (RF Classifier + RUL + SHAP)"]
    ML --> ALERT["Alert Deduplication Engine"]
    HS --> ALERT
    ALERT --> WO["Work Order & Maintenance Workflow"]
    ML --> LLM["Gemini API / Deterministic Fallback"]
    DB --> API
```

## 5. Database ER Diagram

```mermaid
erDiagram
    USERS ||--o{ WORK_ORDERS : "assigned_to / created_by"
    USERS ||--o{ MAINTENANCE_RECORDS : "performed_by"
    USERS ||--o{ AUDIT_LOGS : "actor"
    BUILDINGS ||--o{ ASSETS : "houses"
    ASSETS ||--o{ SENSOR_READINGS : "records"
    ASSETS ||--o{ PREDICTIONS : "evaluates"
    ASSETS ||--o{ ALERTS : "triggers"
    ASSETS ||--o{ WORK_ORDERS : "schedules"
    ASSETS ||--o{ MAINTENANCE_RECORDS : "logs"
    ASSETS ||--o{ ASSET_THRESHOLDS : "overrides"
    ALERTS ||--o| WORK_ORDERS : "links"
    WORK_ORDERS ||--o{ MAINTENANCE_RECORDS : "generates"
```

---

## 6. Setup & Installation

### Prerequisites
- Python 3.11+
- Node.js 20+ and npm

### Environment Variables
Copy `.env.example` to `.env` in the repository root if you wish to customize defaults or add a Gemini API key:
```bash
cp .env.example .env
```
Key variables:
- `DATABASE_URL`: Defaults to `sqlite:///./assetguard.db` inside `backend/`.
- `JWT_SECRET_KEY`: Secret key for signing JWT access tokens.
- `STALE_INTERVAL_MINUTES`: Default `60` minutes before telemetry is flagged stale.
- `PREDICTION_HORIZON_HOURS`: Default `24` hours lookahead horizon.
- `MIN_HISTORY_READINGS`: Default `3` sequential valid readings required before ML/RUL inference.
- `GEMINI_API_KEY`: Optional Google Gemini API key (if omitted, deterministic fallback recommendations are returned).
- `VITE_API_BASE_URL`: Backend URL for the frontend (default `http://localhost:8000`).

### Backend Setup
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

### Model Training & Sample Dataset Generation
Train the Random Forest Classifier & RUL Regressor from synthetic time-series trajectories and generate the sample CSV dataset:
```bash
cd backend
.venv\Scripts\python.exe -m app.ml.train
.venv\Scripts\python.exe -m app.simulator.generate_readings --mode demo --output data/sample_sensor_data.csv --seed 42
```

### Start Backend Server (Auto-initializes DB & Seed Data)
```bash
cd backend
.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```
Interactive API documentation is available at:
- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`

### Frontend Setup & Startup
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

---

## 7. Demo Credentials

| Role | Email | Password | Permissions |
|---|---|---|---|
| **Admin** | `admin@assetguard.demo` | `Admin@1234` | Full user, building, asset, threshold, analytics, alert, and work order control |
| **Maintenance Manager** | `manager@assetguard.demo` | `Manager@1234` | View assets/predictions/alerts, ingest telemetry, create & assign work orders, review maintenance records |
| **Technician** | `technician@assetguard.demo` | `Tech@1234` | View assigned work orders only, start/update/complete assigned work orders with inspection & repair notes |

*(An additional technician `elena.tech@assetguard.demo` / `Tech@1234` is also seeded for multi-technician assignment testing.)*

---

## 8. Sensor Simulator Usage

`backend/app/simulator/generate_readings.py` generates reproducible time-dependent **Healthy**, **Degrading**, and **Critical** sensor trajectories.

- **Export demo CSV**:
  ```bash
  .venv\Scripts\python.exe -m app.simulator.generate_readings --mode demo --steps 24 --seed 42 --output data/sample_sensor_data.csv
  ```
- **Generate labelled ML training data CSV**:
  ```bash
  .venv\Scripts\python.exe -m app.simulator.generate_readings --mode training --steps 72 --seed 42 --output data/training_sample.csv
  ```
- **Stream readings directly to the running backend API**:
  ```bash
  .venv\Scripts\python.exe -m app.simulator.generate_readings --mode demo --push-api --api-url http://localhost:8000
  ```

---

## 9. Running Tests

Run the full automated Pytest suite from `backend/`:
```bash
cd backend
.venv\Scripts\pytest.exe
```

Tested scenarios include:
- User registration, login, JWT enforcement, and strict backend RBAC (`Admin`, `Maintenance Manager`, `Technician`).
- Asset creation, search/filtering, non-destructive archiving (preserving historical records).
- REST sensor ingestion and CSV batch upload with explicit accepted/rejected/duplicate reports.
- **Required Edge Cases**:
  1. Missing/stale sensor readings (`status: "stale_data"`, no misleading current prediction, stale alert generated).
  2. Impossible sensor values (e.g., running Chiller reporting `-18.5°C` quarantined with reason, excluded from ML pipeline; genuine high readings retained).
  3. Brand-new asset without history (`status: "insufficient_data"`, no fabricated probability or RUL).
  4. Alert deduplication & duplicate work order prevention.
- ML failure prediction, independent health score, SHAP local contributions, RUL uncertainty bounds, Gemini fallback, and work order completion logging `MaintenanceRecord` without auto-marking asset health as Good.

---

## 10. ML Evaluation Results (Observed on Held-Out Synthetic Test Assets)

Trained via `app/ml/train.py` using `GroupShuffleSplit` by `asset_id` (67 training assets / 4,690 samples; 23 unseen test assets / 1,610 samples) with strictly causal rolling features (zero future or cross-asset leakage):

- **Failure Prediction (`RandomForestClassifier`, 24h Horizon)**:
  - **Accuracy**: `92.80%` (`0.9280`)
  - **Precision**: `87.14%` (`0.8714`)
  - **Recall**: `96.48%` (`0.9648`)
  - **F1-Score**: `91.57%` (`0.9157`)
  - **ROC AUC**: `0.9843`
  - **Confusion Matrix**: `[[864, 93], [23, 630]]` (TN=864, FP=93, FN=23, TP=630)
- **Remaining Useful Life (`RandomForestRegressor`, capped at 300 hrs)**:
  - **MAE**: `13.39` operating hours
  - **R² Score**: `0.9301`

---

## 11. Assumptions & Known Limitations

1. **Synthetic Data Disclaimer**: All training and demonstration telemetry is generated synthetically by `generate_readings.py`. Model probabilities and RUL estimates reflect synthetic degradation curves and do **not** represent validated real-world industrial failure distributions.
2. **Model Calibration**: `predict_proba` outputs are treated as relative statistical risk estimates (`is_probability_estimate = true`) rather than guaranteed physical failure probabilities.
3. **Explainability Scope**: SHAP `TreeExplainer` attributes feature contributions relative to the trained model and normal operating thresholds; explanations do not constitute proof of a specific mechanical defect.
4. **LLM Grounding**: Without `GEMINI_API_KEY`, recommendations are generated by a deterministic rule-based engine clearly labeled as `deterministic_fallback`.
5. **Post-Maintenance Health**: Completing a work order creates a permanent `MaintenanceRecord` and updates `last_maintenance_date`, but does **not** automatically mark an asset's health score as Good—verified post-repair sensor readings must confirm recovery.
