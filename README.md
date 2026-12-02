# ApataIQ — Intelligent Construction Quantity Surveying, Project Management & Real Estate Investment Analysis System

**Scope:** Multi-Project Quantity Surveying, Procurement, Scheduling & Feasibility Platform (Ghana)  
**Database Backends:** SQLite (default local) & MySQL via PyMySQL  
**API:** Python 3.10+ / FastAPI + Responsive Single-Page Dashboard

---

## 1. System Overview

**ApataIQ** is a database-backed construction intelligence and real estate feasibility platform tailored for residential and mixed-use developments in Ghana.

All project inputs, bills of quantities (BOQ), schedules, procurement quotes/GRNs/inventory balances, architectural drawings, measurement annotations, Monte Carlo configurations, and revision snapshots are persisted per `project_id` in the active SQLite or MySQL database.

### Key Capabilities

1. **Architectural Drawing Ingestion & Visual Takeoff (`Tab 2`)**:
   - Ingests PDF, PNG, JPEG, and TIFF drawings into project-scoped storage (`project_{project_id}/`).
   - Interactive SVG measurement overlay with **RAG status tagging** (`GREEN`: verified dimensions, `AMBER`: derived estimates, `RED`: provisional quantities) persisted in `drawing_annotations`.
   - Scale-aware GFA extraction and sync-to-BOQ workflow.

2. **20-Column Bill of Quantities (`Tab 3`)**:
   - Covers SMM/CESMM/NRM sections **A through K** in dual currency (`GHS` and `USD`) with isolated contingency buffer and zero-variance reconciliation checks.
   - Generates initial BOQs from saved project parameters, location indices, and database market prices, or imports/adjusts line items with revision auditing.

3. **Intelligent Ghana Market Price & Regional Location Engines (`Tab 10`)**:
   - Database-backed material price registry (`market_prices`) across cement, reinforcement steel, roofing, blocks, aggregates, finishes, and artisan piece rates.
   - Models all 16 Ghanaian administrative regions and representative MMDAs (port haulage premiums, wage multipliers, statutory permit fees).

4. **Construction Programme & Critical Path Scheduling (`Tab 4`)**:
   - Persisted WBS schedule tasks and milestones (`schedule_tasks`, `schedule_milestones`).
   - Earned Value Management (PV, EV, AC, CPI, SPI, EAC) and daily carrying-cost delay calculator.

5. **Procurement, Inventory & China Sourcing (`Tab 5`)**:
   - 3-Way supplier RFQ comparisons, purchase orders, Goods Received Notes (GRNs), and real-time derived inventory balances & wastage alerts.
   - Project-scoped comparative China CIF vs. local showroom sourcing packages (`china_sourcing_packages`).

6. **Real Estate Feasibility, Debt Structuring & Risk Analysis (`Tabs 6–8`)**:
   - Deterministic DCF, Project & Equity IRR, ROE, ROI, break-even pricing, and 7 debt structures (`A`–`G`).
   - Interactive 2D stress-test matrices and 10,000-iteration vectorized Monte Carlo simulation with persisted `monte_carlo_configs`.
   - Missing required assumptions (such as unconfirmed land acquisition cost) are flagged as incomplete rather than silently treated as confirmed zero values.

7. **Plan & BOQ Revision History (`Tab 9`) & Exports**:
   - Database-backed snapshots (`plan_boq_snapshots`) with side-by-side variance comparison and baseline activation.
   - OpenPyXL Excel workbook (`.xlsx`), ReportLab PDF summary (`.pdf`), and BOQ CSV exports scoped per `project_id`.

---

## 2. Technology Architecture

```
apataIQ/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI server, REST API endpoints, static mounts
│   │   ├── services/
│   │   │   ├── drawing_engine.py    # PyMuPDF ingestion, scale calibration, visual SVG overlay
│   │   │   ├── qs_engine.py         # 20-column BOQ (Sections A-K), reconciliation checks
│   │   │   ├── market_price_engine.py# 2026 Greater Accra suppliers & price indices
│   │   │   ├── financial_engine.py  # Deterministic DCF, IRR, ROE, ROI, 7 Debt structures
│   │   │   ├── scheduling_engine.py # 6-month WBS, critical path, EVM, delay costs
│   │   │   ├── procurement_engine.py# 3-way RFQs, POs, inventory, wastage alerts
│   │   │   ├── monte_carlo_engine.py# 10,000-iteration vectorized risk simulation
│   │   │   └── reporting_engine.py  # OpenPyXL & ReportLab document generation
│   ├── data/
│   │   ├── drawings/                # Architectural & Structural drawing PDFs
│   │   └── cache/                   # High-res rendered page images & export artifacts
│   └── tests/
│       └── test_apata_iq.py         # Automated pytest test suite
├── frontend/
│   └── index.html                   # Modern responsive SPA dashboard with Tailwind CSS & Chart.js
├── run.py                           # Single-command launcher
├── requirements.txt                 # Python dependencies
└── README.md
```

---

## 3. Database Configuration, Migrations & Seeding

### Environment Setup

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Copy `env.example` to `.env` (never commit `.env`) and configure your database backend:
   - **SQLite (default local `backend/data/apataiq.db`):**
     ```env
     ENVIRONMENT=development
     PORT=5000
     DB_BACKEND=sqlite
     ```
   - **MySQL (via PyMySQL):**
     ```env
     ENVIRONMENT=development
     PORT=5000
     DB_BACKEND=mysql
     MYSQL_HOST=127.0.0.1
     MYSQL_PORT=3306
     MYSQL_USER=apataiq_app
     MYSQL_PASSWORD=REPLACE_WITH_YOUR_LOCAL_PASSWORD
     MYSQL_DATABASE=apataiq
     ```
     (Or provide `MYSQL_URL=mysql+pymysql://...`.)

### Migrations & Project Initialization

Initialize or upgrade schema tables safely without dropping existing data:
```bash
python backend/scripts/db_cli.py migrate
```

Other helpful database CLI commands (pass `--db-path <file>` to target an alternate SQLite file):
- `python backend/scripts/db_cli.py status` — Check connection status, schema version, and row counts.
- `python backend/scripts/db_cli.py backup` — Write a safe SQLite snapshot before schema updates.
- `python backend/scripts/db_cli.py migrate-sqlite-to-mysql` — Copy an existing SQLite dataset cleanly to MySQL without overwriting non-empty targets unless `--overwrite` is explicitly passed.

### Development Demo Seeding (Explicit Only)

ApataIQ does **not** automatically inject demo records in production (`ENVIRONMENT=production`) and never renders hardcoded demo records for empty/unseeded projects. To populate a local development/demo dataset explicitly:

```bash
python backend/scripts/db_cli.py seed
```

`seed` is idempotent: it inserts missing benchmark demo records for Project `1` (`market_prices`, `suppliers`, `boq_items`, `schedule_tasks`, `china_sourcing_packages`, `drawing_files`, etc.) without overwriting user-modified operational rows.

### Creating Real Projects

1. Start the server:
   ```bash
   python run.py
   ```
2. Open `http://127.0.0.1:5000` and click **+ New** in the top bar (or send `POST /api/projects`) to create an isolated project.
3. Newly created projects start clean (no demo BOQ lines, demo drawings, demo RFQs, or demo snapshots). Use **Detailed BOQ -> Generate Initial BOQ from Project Inputs** (`POST /api/project/boq/generate?project_id=N`) or upload architectural plans via **Drawing Ingestion & Takeoff** to populate records for that project.

### Running Automated Tests

```bash
python -m pytest backend/tests/test_apata_iq.py -v
```
Tests run exclusively against isolated temporary SQLite databases. Set `APATAIQ_TEST_MYSQL_URL` pointing to a disposable test database (name containing `test`) to also execute the opt-in live MySQL integration test.

---

## 4. Known Limitations & Recommendations

1. **Structural Bar Bending Schedules:** Structural rebar quantities extracted from general architectural drawings should be treated as **provisional** until an explicit structural bar bending schedule is confirmed by the engineer of record.
2. **Unconfirmed Inputs:** Missing financial inputs (e.g., `land_acquisition_cost_ghs`) remain `null` and flag feasibility outputs as `PROVISIONAL / INCOMPLETE` until entered.
3. **Production Security:** Keep `ENVIRONMENT=production` and `APATAIQ_ALLOW_RUNTIME_DB_SWITCH=false` in deployed environments, and supply `APATAIQ_ADMIN_TOKEN` if protected `/api/database/*` admin endpoints are enabled.
