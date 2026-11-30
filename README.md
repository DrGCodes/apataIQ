# ApataIQ — Intelligent Construction Quantity Surveying, Project Management & Real Estate Investment Analysis System

**Project:** Augustus Frimpong Residential Development  
**Location:** Greater Accra, Ghana  
**Property Type:** Two-Storey Luxury Residential Villa  
**Version:** 1.0.0 Production Release  

---

## 1. System Overview

**ApataIQ** is an enterprise-grade, multidisciplinary construction intelligence and financial engineering platform developed for the **Augustus Frimpong Residential Development** in Greater Accra, Ghana. 

The platform synthesizes the expertise of a **Senior Chartered Quantity Surveyor, Civil and Structural Engineer, Construction Project Manager, Ghanaian Procurement Specialist, Real Estate Investment Analyst, Financial Risk Analyst, Senior Full-Stack Engineer, and Data Visualization Specialist**.

### Key Capabilities

1. **Architectural Drawing Ingestion & Visual Takeoff**:
   - Ingests PDF, PNG, JPEG, TIFF architectural drawings.
   - Extracts building dimensions, gross floor area (245.8 ~ 246 m²), room dimensions, wall perimeters (52m) and thicknesses (150mm), and gridlines (1-7, A-I).
   - Interactive SVG visual measurement overlay with **RAG status tagging** (GREEN: verified dimension strings, AMBER: derived/openings estimates, RED: structural provisional quantities).
   - Dimension-first calibration principle (no raw pixel scaling without explicit scale verification).

2. **20-Column Bill of Quantities (BOQ)**:
   - Covers SMM/CESMM/NRM compliant Sections **A through K**: Preliminaries, Earthworks, Substructure, Superstructure, Roofing, Architectural Finishes, Doors and Windows, Mechanical & Electrical Services, Interior Fittings, External Works, and Optional Enhancements.
   - Dual currency throughout (GHS and USD).
   - 10% contingency and inflation buffer strictly separated from committed contract sums.
   - Automated reconciliation engine guaranteeing GHS 0.00 variance between detailed takeoff, executive budget, procurement orders, and cash-flow schedule.

3. **Intelligent Ghana Market Price Engine**:
   - Curated 2026 Greater Accra price database across cement (Ghacem, Dangote, CIMAF), reinforcement steel (B5 Plus, Tema Steel, Sentuo), roofing (Domod, Western Rods, Rocksters), blocks, aggregates, sand, tiles, and artisan piece rates.
   - Automated 30-day freshness checks and supplier quotation tracking.

4. **Construction Programme & Critical Path Scheduling**:
   - 6-month construction programme (November 30, 2026 to May 30, 2027) with provisional milestone checkpoints.
   - Greater Accra seasonal modeling (Harmattan, Christmas shutdown, 21-28 day concrete slab curing, May rainy season onset).
   - Earned Value Management (PV, EV, AC, CPI, SPI, EAC).
   - Real-time financial delay impact calculator (daily interest carrying cost + site prelims burn rate).

5. **Procurement & Inventory Engine**:
   - 3-Way supplier RFQ comparator (cement, rebar, roofing).
   - Purchase order tracking and goods receipt notes (GRN).
   - Stock balance monitoring, expected vs actual consumption, and wastage percentage tracking with automated threshold alerts.

6. **Real Estate Feasibility & Debt Amortization Engine**:
   - Deterministic financial evaluation (Total Development Cost, Gross Profit, Net Profit after 15% corporate tax, Net ROI, Net ROE, Project IRR, Equity IRR).
   - Supports 7 distinct debt financing structures (Structures A through G: Full Upfront, Progressive S-Curve Drawdowns, Equity-First, Interest-Only, Capitalized Interest, Amortizing, Flat Rate) with day-count conventions.
   - Break-even selling price and target selling prices for 20%, 25%, 30%, and 40% net margin.
   - Prevents treating missing financial inputs as confirmed zero values.

7. **Sensitivity Analysis & Monte Carlo Risk Simulation**:
   - 2D heatmaps (Selling Price vs Construction Cost, Borrowing Rate vs Debt Ratio, FX sensitivity).
   - Vectorized 10,000-run Monte Carlo simulation modeling simultaneous shocks across prices, labour, exchange rates, delays, and interest rates.
   - P10, P50, P90 cost estimates and simulated contingency adequacy analysis.

8. **Export & Reporting Center**:
   - Formatted multi-sheet Excel workbook (.xlsx) via OpenPyXL.
   - Executive PDF project summary report via ReportLab.
   - Standard CSV exports.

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

## 3. Quick Start & Installation

### Prerequisites
- Python 3.10+ (Tested on Python 3.15)
- Modern web browser (Chrome, Edge, Firefox, Safari)

### Installation
1. Clone or navigate to the project directory:
   ```bash
   cd "C:\Users\eugen\OneDrive - Collin College\1.Frimps Intelligence\apataIQ"
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Run the automated test suite:
   ```bash
   python -m pytest backend/tests/test_apata_iq.py -v
   ```

4. Launch the application:
   ```bash
   python run.py
   ```

5. Open your browser and navigate to:
   - **Interactive Web Dashboard:** `http://127.0.0.1:8000`
   - **Interactive Swagger REST API Docs:** `http://127.0.0.1:8000/docs`

---

## 4. Key Performance Baseline & Seed Comparison

| Parameter | Preliminary Seed Estimate | ApataIQ Reconciled Baseline | Verification Status |
| :--- | :--- | :--- | :--- |
| **Gross Floor Area (GFA)** | 244.0 m² | 245.8 m² (~246 m²) | Measured from Architectural Plans (GF: 124.6 m², FF: 121.2 m²) |
| **Direct Construction Cost** | GHS 1,345,200 | GHS 1,529,876 | Measured 20-column BOQ with verified 2026 Accra prices |
| **10% Contingency Buffer** | GHS 134,520 | GHS 152,988 | Isolated from committed contractor spend |
| **Approved Construction Budget** | GHS 1,479,720 | GHS 1,682,864 | Fully reconciled with procurement & cash flow |
| **Expected Selling Price** | USD 230,000 | USD 230,000 (GHS 3,680,000 @ 16.00) | User editable |
| **Net Development Profit** | - | USD 75,695 (GHS 1,211,114) | Net after 15% corporate profit tax |
| **Net ROI / Net ROE** | - | **53.7% Net ROI / 242.2% Net ROE** | Structure B Progressive Financing (25% p.a.) |
| **Break-Even Selling Price** | - | **USD 134,245** | Safety margin: +41.6% |
| **Investment Recommendation** | - | **PROCEED (GREEN)** | Meets >= 30% hurdle rate |

---

## 5. User Roles and Access Control

- **Property Owner:** High-level executive dashboard, KPI tracking, profit realization, export downloads.
- **Chartered Quantity Surveyor:** Full takeoff editing, 20-column BOQ rate adjustments, measurement confidence management.
- **Civil & Structural Engineer:** Substructure and superstructure review, rebar schedule verification, provisional sign-offs.
- **Construction Project Manager:** Schedule updates, Gantt critical path tracking, milestone certification, EVM inspection.
- **Procurement Officer:** Supplier RFQs, 3-way quote comparisons, purchase orders, inventory and wastage management.
- **Financial Risk Analyst:** Monte Carlo simulations, debt structure optimization, interest carrying calculations.
- **Investor:** Investment returns, project & equity IRR, sensitivity matrices, break-even validation.
- **Read-Only Observer:** Read-only viewing of dashboard and summary reports.

---

## 6. Known Limitations & Recommendations

1. **Structural Bar Bending Schedules:** While architectural dimensions are verified from the drawing set, full rebar quantities remain **provisional** until an explicit structural bar bending schedule is approved by the engineer of record.
2. **Geotechnical Investigation:** Presumed soil bearing capacity is taken at standard Greater Accra baseline (150 kN/m² @ 1.2m depth). Foundation strip depths must be confirmed following on-site trial pitting.
3. **Macroeconomic FX Rates:** Exchange rate is initialized at Bank of Ghana reference rate (16.00 GHS/USD). If the Cedi experiences rapid fluctuations, update the rate in the centralized settings tab to immediately recalculate uncommitted procurement.
