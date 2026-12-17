# Nectar AssetGuard — AI Asset Health Prediction

**Monitor. Predict. Prevent.**

Nectar AssetGuard is an end-to-end AI-powered predictive maintenance platform designed to monitor critical facility and industrial equipment, including Chillers, Water Pumps, Generators, Air Handling Units (AHUs), and Elevators.

The platform integrates sensor telemetry ingestion and preprocessing with machine learning-based failure prediction, Explainable AI (SHAP), Remaining Useful Life (RUL) estimation, AI-assisted maintenance recommendations, alert management, and role-based work order execution.

---

## 1. Problem Statement

Buildings and industrial facilities rely on the continuous operation of physical assets. Reactive maintenance (fixing equipment only after failure) can cause costly unplanned downtime, emergency repair expenses, and safety risks.

Traditional calendar-based preventive maintenance can also be inefficient because it may schedule unnecessary maintenance for healthy equipment while missing unexpected degradation between inspection intervals.

An intelligent system is needed to continuously monitor equipment conditions, identify early warning signs, estimate potential failures, and support proactive maintenance decisions.

## 2. Proposed Solution

Nectar AssetGuard implements an end-to-end predictive maintenance workflow.

1. **Asset Register and Threshold Management:** Manage equipment across buildings with configurable normal, warning, critical, and physical validity limits.

2. **Telemetry Ingestion and Preprocessing:** Ingest sensor readings through REST APIs or batch CSV uploads. Supported parameters include `temperature`, `vibration`, `pressure`, `power_draw`, and `runtime_hours`. Invalid or physically impossible measurements are quarantined, while stale or missing telemetry is detected.

3. **Independent Asset Health Scoring:** Calculate an asset health score from 0–100 using weighted sensor health and short-term trend penalties.
   - Good: 80–100
   - Watch: 50–79
   - Critical: 0–49

4. **ML-Based Failure Prediction and RUL:** Use a trained `RandomForestClassifier` to estimate 24-hour failure risk and a `RandomForestRegressor` to estimate Remaining Useful Life in operating hours. Cold-start and stale-data guards prevent misleading predictions when sufficient valid telemetry is unavailable.

5. **Explainable AI (SHAP):** Use `shap.TreeExplainer` to explain individual predictions and identify sensor features that increase or decrease estimated failure risk.

6. **AI Maintenance Recommendations:** Integrate Google Gemini to generate structured maintenance guidance grounded in verified telemetry. A deterministic rule-based fallback is available when the Gemini API key is not configured or the service is unavailable.

7. **Alert Management and Work Orders:** Deduplicate repeated active issues for the same asset, prevent duplicate work orders, and support role-based maintenance execution from assignment through completion and permanent maintenance history logging.

---

## 3. Technology Stack and Rationale

| Layer | Technology | Rationale |
|---|---|---|
| Frontend | React 18, Vite, JavaScript, Tailwind CSS, Recharts, Axios, React Router | Modular single-page application development, responsive UI, telemetry visualization, and API communication. |
| Backend | Python 3.11, FastAPI, SQLAlchemy 2.0, Pydantic v2 | REST API development, input validation, and relational database management. |
| Authentication and Security | PyJWT, bcrypt | JWT-based authentication and secure password hashing. |
| Database | SQLite (local), PostgreSQL (production) | Lightweight local development and persistent relational storage in deployment. |
| AI / ML | Pandas, NumPy, Scikit-learn, Joblib, SHAP | Data processing, Random Forest models, model persistence, and explainability. |
| LLM | Google Gemini API (`httpx`) with rule-based fallback | AI-assisted maintenance guidance with deterministic fallback support. |
| Testing | Pytest, FastAPI `TestClient` | Automated API, role-based access, ML, and edge-case testing. |
| Deployment | Vercel, Render | Frontend and backend hosting. |
| Version Control | Git, GitHub | Source code management and version control. |

---

## 4. System Architecture

Nectar AssetGuard follows a frontend–backend architecture. The React frontend communicates with the FastAPI backend through REST APIs. The backend handles authentication, telemetry processing, health scoring, machine learning predictions, alerts, and maintenance workflows.

SQLAlchemy manages database operations. SQLite is used for local development, while PostgreSQL is used in the deployed production environment.

### Architecture Diagram

```mermaid
flowchart LR
    SIM["Sensor Simulator / CSV / IoT Gateway"] -->|REST / CSV| API["FastAPI Backend"]
    UI["React + Vite + Tailwind UI"] -->|JWT + Axios| API

    API --> AUTH["Authentication and RBAC"]
    API --> PRE["Preprocessing and Quarantine"]

    PRE --> DB[("PostgreSQL Production / SQLite Local")]
    PRE --> HS["Health Score Engine (0–100)"]
    PRE --> ML["ML Service (RF Classifier + RUL + SHAP)"]

    ML --> ALERT["Alert Deduplication Engine"]
    HS --> ALERT

    ALERT --> WO["Work Order and Maintenance Workflow"]
    ML --> LLM["Gemini API / Deterministic Fallback"]

    DB --> API
    API --> UI
```

### End-to-End Data Flow

1. Users log in through the application.
2. Assets are registered and configured.
3. Sensor readings are submitted through REST APIs or CSV uploads.
4. The backend validates and preprocesses the incoming telemetry.
5. Invalid readings are rejected or quarantined.
6. Valid readings are stored in the database.
7. The health scoring engine calculates the asset health score.
8. ML models estimate failure risk and Remaining Useful Life.
9. SHAP explains the factors influencing predictions.
10. Maintenance recommendations are generated.
11. Alerts are created and deduplicated when applicable.
12. Maintenance managers create and assign work orders.
13. Technicians perform maintenance and update work order status.
14. Completed activities are stored in maintenance history.

---

## 5. Database Design

The application uses SQLAlchemy ORM for database operations.

- **SQLite:** Used for local development.
- **PostgreSQL:** Used for the deployed production environment.

### Main Database Entities

| Entity | Purpose |
|---|---|
| USERS | Stores user accounts, roles, and authentication information. |
| BUILDINGS | Stores building and facility information. |
| ASSETS | Stores registered industrial equipment details. |
| SENSOR_READINGS | Stores sensor telemetry submitted for assets. |
| PREDICTIONS | Stores asset health, failure risk, and RUL prediction results. |
| ALERTS | Stores generated alerts and their statuses. |
| WORK_ORDERS | Stores maintenance tasks, assignments, priorities, and statuses. |
| MAINTENANCE_RECORDS | Stores completed maintenance activities. |
| ASSET_THRESHOLDS | Stores configurable sensor thresholds. |
| AUDIT_LOGS | Records relevant system activities. |

### Entity Relationship Diagram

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

*Note: This diagram represents the main logical entities and relationships.*

---

## 6. Setup and Installation

### Prerequisites

- Python 3.11+
- Node.js 20+
- npm
- Git

### Clone the Repository

```bash
git clone https://github.com/Sudhikshaa16/Nectar-AssetGuard.git
cd Nectar-AssetGuard
```

### Environment Variables

Copy `.env.example` to `.env` in the repository root if you wish to customize defaults or configure an optional Gemini API key.

```bash
cp .env.example .env
```

The application uses the following configuration variables:

| Variable | Description |
|---|---|
| `DATABASE_URL` | Database connection URL. Defaults to SQLite for local development. |
| `JWT_SECRET_KEY` | Secret key used for signing JWT access tokens. |
| `STALE_INTERVAL_MINUTES` | Time interval after which telemetry is considered stale. Default: `60`. |
| `PREDICTION_HORIZON_HOURS` | Prediction lookahead period. Default: `24`. |
| `MIN_HISTORY_READINGS` | Minimum valid readings required before ML/RUL inference. Default: `3`. |
| `GEMINI_API_KEY` | Optional Google Gemini API key. |
| `VITE_API_BASE_URL` | Backend URL used by the frontend. Local default: `http://localhost:8000`. |

**Security:** Never commit `.env` files, JWT secrets, database connection strings, or API keys to a public repository. Use secure environment variables in production.

### Backend Setup

Navigate to the backend directory:

```bash
cd backend
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows PowerShell:

```powershell
.venv\Scripts\activate
```

For macOS/Linux:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

### Model Training and Sample Dataset Generation

Train the Random Forest Classifier and RUL Regressor using synthetic time-series trajectories:

```bash
python -m app.ml.train
```

Generate a sample sensor readings CSV file:

```bash
python -m app.simulator.generate_readings --mode demo --output data/sample_sensor_data.csv --seed 42
```

### Start the Backend Server

From the `backend/` directory:

```bash
uvicorn app.main:app --reload --port 8000
```

The backend will be available at:

```text
http://localhost:8000
```

The application initializes the database and seed data according to its configured startup behavior.

### API Documentation

FastAPI provides interactive API documentation.

- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc

### Frontend Setup and Startup

Open a new terminal and navigate to the frontend directory:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Configure the frontend environment variable:

```env
VITE_API_BASE_URL=http://localhost:8000
```

Start the frontend:

```bash
npm run dev
```

Open the application:

```text
http://localhost:5173
```

---

## 7. Demo Credentials

The following demo credentials are supplied for the application. Verify that the accounts are available in the deployed environment before sharing them publicly.

| Role | Email | Password |
|---|---|---|
| Admin | `admin@assetguard.demo` | `Admin@1234` |
| Maintenance Manager | `manager@assetguard.demo` | `Manager@1234` |
| Technician | `technician@assetguard.demo` | `Tech@1234` |

### Role-Based Access

- **Admin:** User, building, asset, threshold, analytics, alert, and work order management.
- **Maintenance Manager:** View assets, predictions, and alerts; ingest telemetry; create and assign work orders; review maintenance records.
- **Technician:** View assigned work orders and start, update, and complete assigned tasks with inspection and repair notes.

---

## 8. Sensor Simulator Usage

The simulator at `backend/app/simulator/generate_readings.py` generates reproducible time-dependent sensor trajectories representing:

- Healthy assets.
- Degrading assets.
- Critical assets.

### Export Demo CSV

```bash
python -m app.simulator.generate_readings --mode demo --steps 24 --seed 42 --output data/sample_sensor_data.csv
```

### Generate Labelled ML Training Data

```bash
python -m app.simulator.generate_readings --mode training --steps 72 --seed 42 --output data/training_sample.csv
```

### Stream Readings to the Running Backend

```bash
python -m app.simulator.generate_readings --mode demo --push-api --api-url http://localhost:8000
```

These commands should be run from the backend directory with the virtual environment activated.

---

## 9. Running Tests

Run the automated Pytest suite from the `backend/` directory:

```bash
pytest
```

### Tested Scenarios

The test suite is designed to cover the following areas:

- User registration, login, JWT enforcement, and role-based access control.
- Asset creation, search, filtering, and non-destructive archiving.
- REST sensor ingestion and CSV batch upload.
- Accepted, rejected, and duplicate reading reports.
- Machine learning prediction and independent health scoring.
- SHAP local feature contributions.
- RUL estimation and uncertainty bounds.
- Gemini integration fallback.
- Work order completion and maintenance history logging.

### Important Edge Cases

**1. Missing or stale sensor readings**

- Detects missing or outdated telemetry.
- Returns `stale_data` status when applicable.
- Avoids presenting stale predictions as current.
- Generates a stale telemetry alert.

**2. Physically impossible sensor values**

- Detects invalid measurements, such as a running chiller reporting `-18.5°C`.
- Quarantines the invalid reading with a reason.
- Excludes quarantined readings from the ML pipeline.
- Retains valid high readings for analysis.

**3. Brand-new assets without sufficient history**

- Returns `insufficient_data` status.
- Avoids generating fabricated failure probabilities or RUL estimates.

**4. Alert and work order deduplication**

- Prevents repeated active issues from generating unnecessary duplicate alerts.
- Prevents duplicate work orders for the same active issue.

**5. Post-maintenance behavior**

- Records completed maintenance activities.
- Does not automatically mark an asset healthy after work order completion.
- Requires subsequent valid sensor readings to confirm recovery.

---

## 10. Machine Learning Evaluation Results

The models were trained and evaluated using synthetic asset telemetry data.

The training and testing split used `GroupShuffleSplit` by `asset_id` to evaluate performance on unseen assets.

| Dataset | Assets | Samples |
|---|---:|---:|
| Training | 67 | 4,690 |
| Testing | 23 | 1,610 |
| Total | 90 | 6,300 |

### Failure Prediction — Random Forest Classifier

Prediction horizon: 24 hours.

| Metric | Result |
|---|---:|
| Accuracy | 92.80% |
| Precision | 87.14% |
| Recall | 96.48% |
| F1 Score | 91.57% |
| ROC-AUC | 0.9843 |

### Confusion Matrix

| Actual / Predicted | No Failure | Failure |
|---|---:|---:|
| No Failure | 864 | 93 |
| Failure | 23 | 630 |

- True Negatives (TN): 864
- False Positives (FP): 93
- False Negatives (FN): 23
- True Positives (TP): 630

### Remaining Useful Life — Random Forest Regressor

RUL estimates are expressed in operating hours and capped at 300 hours.

| Metric | Result |
|---|---:|
| Mean Absolute Error (MAE) | 13.39 hours |
| R² Score | 0.9301 |

**Evaluation Disclaimer:** These results were obtained using synthetic telemetry and the defined evaluation setup. They demonstrate model performance on the generated dataset and should not be interpreted as validated real-world industrial failure prediction performance.

---

## 11. Application Screenshots

### Login Page

<img width="1920" height="1080" alt="Nectar AssetGuard Login Page" src="https://github.com/user-attachments/assets/63db3d9d-b9c8-49a4-9247-734b92847ef5" />

### Operations Dashboard

<img width="1920" height="1080" alt="Operations Dashboard" src="https://github.com/user-attachments/assets/2149a091-0bc7-4afc-a7d3-12c43b91c56f" />

### Asset Register

<img width="1920" height="1080" alt="Asset Register" src="https://github.com/user-attachments/assets/b18f6ce5-9fe9-4513-975a-77b118612941" />

### Sensor Monitoring

<img width="1920" height="1080" alt="Sensor Monitoring" src="https://github.com/user-attachments/assets/c64007a6-6458-47f9-94dc-cdd1f387926f" />

### AI Predictions and Explainable AI

<img width="1920" height="1080" alt="AI Predictions" src="https://github.com/user-attachments/assets/c448e7b0-f1e0-4806-b14b-c6fb1f72b5da" />

<img width="1920" height="1080" alt="SHAP Explainability" src="https://github.com/user-attachments/assets/d0c48797-3ad1-4624-b905-1211cd24d104" />

### Alert Management

<img width="1920" height="1080" alt="Alert Management" src="https://github.com/user-attachments/assets/5af2b691-fa2f-4797-b8e8-f38003319fea" />

### Work Order Management

<img width="1920" height="1080" alt="Work Order Management" src="https://github.com/user-attachments/assets/6e939308-7ae5-4506-818b-e23a98907431" />

### Maintenance History

<img width="1920" height="1080" alt="Maintenance History" src="https://github.com/user-attachments/assets/eae8ad27-a3de-4a9c-b73e-17f6a0d2ec70" />

### Settings and Thresholds

<img width="1920" height="1080" alt="Settings and Thresholds" src="https://github.com/user-attachments/assets/b61ef31e-5835-48fb-a17f-da904c16fcbe" />

---

## 12. Live Deployment

Nectar AssetGuard is deployed using Vercel and Render.

| Component | Link |
|---|---|
| Live Application | [Nectar AssetGuard](https://nectar-assetguard-frontend.vercel.app/login) |
| Backend Health Check | [Backend API Health](https://nectar-assetguard-api.onrender.com/api/health) |
| GitHub Repository | [Nectar AssetGuard](https://github.com/Sudhikshaa16/Nectar-AssetGuard) |

### Deployment Architecture

- **Frontend:** React application hosted on Vercel.
- **Backend:** FastAPI application hosted on Render.
- **Production Database:** PostgreSQL hosted on Render.
- **API Communication:** REST APIs over HTTPS.

*Note: The backend may take some time to respond after an idle period because the hosting service can spin down inactive free-tier services.*

---

## 13. Assumptions and Known Limitations

1. **Synthetic Data:** All training and demonstration telemetry is generated synthetically using the simulator. Model probabilities and RUL estimates reflect synthetic degradation patterns and do not represent validated real-world industrial failure distributions.

2. **Model Calibration:** `predict_proba` outputs are treated as relative statistical risk estimates (`is_probability_estimate = true`), not guaranteed physical failure probabilities.

3. **Explainability Scope:** SHAP `TreeExplainer` attributes feature contributions relative to the trained model. Explanations do not establish the cause of a specific mechanical defect.

4. **LLM Grounding:** When `GEMINI_API_KEY` is unavailable, recommendations are generated by a deterministic rule-based engine and identified as `deterministic_fallback`.

5. **Sensor Dependency:** Prediction quality depends on the accuracy, frequency, and completeness of incoming sensor readings.

6. **Cold-Start Handling:** New assets without sufficient valid sensor history are not assigned fabricated failure probabilities or RUL estimates.

7. **Post-Maintenance Health:** Completing a work order creates a permanent `MaintenanceRecord` and updates `last_maintenance_date`, but does not automatically mark the asset's health as Good. Valid post-repair sensor readings must confirm recovery.

8. **Operational Decisions:** Predictions and recommendations are decision-support outputs. Qualified maintenance personnel should review equipment conditions before taking operational action.

---

## 14. Future Enhancements

Potential improvements include:

- Integration with real industrial IoT sensors and streaming telemetry.
- Training and validating models using real historical equipment failure data.
- Advanced time-series forecasting.
- Automated maintenance scheduling.
- Email, SMS, and push notifications for critical alerts.
- Advanced asset-level trend analysis.
- Model monitoring and periodic retraining.
- Docker-based deployment and CI/CD automation.
- Expanded automated test coverage.

---

## 15. Project Structure

The repository is organized into frontend and backend components.

```text
Nectar-AssetGuard/
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── auth.py
│   │   ├── database.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   ├── routers/
│   │   ├── services/
│   │   ├── ml/
│   │   └── simulator/
│   │
│   ├── requirements.txt
│   └── ...
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/
│   │   └── ...
│   │
│   ├── package.json
│   └── ...
│
├── screenshots/
│   └── ...
│
├── .env.example
├── README.md
└── ...
```

*This is a high-level representation. The actual repository structure may contain additional files and directories.*

---

## 16. Demo Video

**Project Demonstration:** [Watch Nectar AssetGuard Demo](https://drive.google.com/file/d/1o0dApvl7IiGLPDDlQxE0gEIWR1apYAWQ/view?usp=sharing)

The demonstration video covers:

- Project introduction and problem statement.
- System architecture and database design.
- Application dashboard and asset management.
- Sensor monitoring and CSV upload.
- AI-based asset health prediction.
- SHAP-based explainability.
- Maintenance recommendations.
- Alert management and edge cases.
- Work order lifecycle.
- Admin, Maintenance Manager, and Technician workflows.
- Maintenance history.
- Challenges, limitations, and future enhancements.

---

## 17. GitHub Repository

**Source Code:** [Nectar AssetGuard — GitHub Repository](https://github.com/Sudhikshaa16/Nectar-AssetGuard)

---

## 18. Conclusion

Nectar AssetGuard demonstrates how machine learning, Explainable AI, and full-stack application development can be integrated to support predictive maintenance in industrial environments.

By combining asset monitoring, sensor data analysis, failure-risk estimation, Remaining Useful Life prediction, explainable AI, maintenance recommendations, alert management, and work order execution, the platform provides a centralized solution for monitoring equipment health and supporting proactive maintenance decisions.

**Nectar AssetGuard — Monitor. Predict. Prevent.**
