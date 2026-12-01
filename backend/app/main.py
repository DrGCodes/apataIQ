"""
FastAPI Main Application & REST API
Intelligent Construction Quantity Surveying, Project Management & Real Estate Investment Analysis System
Project: Augustus Frimpong Residential Development — Greater Accra, Ghana
"""

import os
from typing import Dict, Any, Optional, List
from fastapi import FastAPI, HTTPException, Query, Body, File, UploadFile, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from .services.financial_engine import ProjectFinancialInputs, FinancialEngine
from .services.qs_engine import QuantitySurveyingEngine
from .services.market_price_engine import MarketPriceEngine
from .services.drawing_engine import DrawingEngine
from .services.scheduling_engine import SchedulingEngine
from .services.procurement_engine import ProcurementEngine
from .services.monte_carlo_engine import MonteCarloSimulationEngine
from .services.reporting_engine import ReportingEngine
from .services.history_engine import HistoryEngine, PlanBOQSnapshot
from .services.location_engine import LocationEngine
from .services.database import DatabaseEngine, parse_mysql_url

app = FastAPI(
    title="ApataIQ — Intelligent Construction QS & Real Estate Investment System",
    description="Multidisciplinary Quantity Surveying, Construction Project Management & Real Estate Feasibility Engine for Augustus Frimpong Residential Development, Greater Accra, Ghana",
    version="1.0.0"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Singleton state store in memory & persistent relational database
current_inputs = ProjectFinancialInputs()
db_engine = DatabaseEngine()
price_engine = MarketPriceEngine()
drawing_engine = DrawingEngine()
scheduling_engine = SchedulingEngine()
procurement_engine = ProcurementEngine()
reporting_engine = ReportingEngine()
history_engine = HistoryEngine()
location_engine = LocationEngine()

def _sync_current_inputs_from_db(project_id: int = 1):
    """Sync persisted database project parameters into the in-memory singleton."""
    try:
        saved_db = db_engine.get_project_inputs(project_id)
        if saved_db:
            for k, v in saved_db.items():
                if hasattr(current_inputs, k) and v is not None:
                    setattr(current_inputs, k, v)
    except Exception:
        pass


# Sync persisted database inputs into runtime singleton on startup
_sync_current_inputs_from_db(1)


# -------------------------------------------------------------
# 1. PROJECT PARAMETERS & SETTINGS ENDPOINTS
# -------------------------------------------------------------
@app.get("/api/project/parameters")
def get_project_parameters():
    """Retrieve current centralized editable project parameters."""
    return {
        "client_name": current_inputs.client_name,
        "project_name": current_inputs.project_name,
        "location": current_inputs.location,
        "property_type": current_inputs.property_type,
        "units_count": current_inputs.units_count,
        "gross_floor_area_m2": current_inputs.gross_floor_area_m2,
        "construction_start": current_inputs.construction_start,
        "construction_completion": current_inputs.construction_completion,
        "construction_duration_months": current_inputs.construction_duration_months,
        "holding_period_months": current_inputs.holding_period_months,
        "exchange_rate_ghs_usd": current_inputs.exchange_rate_ghs_usd,
        "budget_exchange_rate": current_inputs.budget_exchange_rate,
        "expected_selling_price_usd": current_inputs.expected_selling_price_usd,
        "construction_cost_ghs": current_inputs.construction_cost_ghs,
        "contingency_rate": current_inputs.contingency_rate,
        "land_acquisition_cost_ghs": current_inputs.land_acquisition_cost_ghs,
        "equity_contribution_ghs": current_inputs.equity_contribution_ghs,
        "loan_amount_ghs": current_inputs.loan_amount_ghs,
        "loan_origination_fee_rate": current_inputs.loan_origination_fee_rate,
        "sales_commission_rate": current_inputs.sales_commission_rate,
        "legal_and_closing_rate": current_inputs.legal_and_closing_rate,
        "marketing_cost_ghs": current_inputs.marketing_cost_ghs,
        "statutory_permits_ghs": current_inputs.statutory_permits_ghs,
        "professional_fees_ghs": current_inputs.professional_fees_ghs,
        "profit_tax_rate": current_inputs.profit_tax_rate,
        "annual_borrowing_rate": current_inputs.annual_borrowing_rate,
        "financing_structure": current_inputs.financing_structure,
        "debt_financing_ratio": current_inputs.debt_financing_ratio,
        "china_sourcing_enabled": current_inputs.china_sourcing_enabled,
        "painting_specification": current_inputs.painting_specification,
        "painting_rate_per_m2_ghs": current_inputs.painting_rate_per_m2_ghs,
        "utilities_specification": current_inputs.utilities_specification,
        "temporary_utilities_ghs": current_inputs.temporary_utilities_ghs,
        "permanent_utilities_ghs": current_inputs.permanent_utilities_ghs,
        "region_id": current_inputs.region_id,
        "region_name": current_inputs.region_name,
        "mmda_id": current_inputs.mmda_id,
        "mmda_name": current_inputs.mmda_name,
        "location_composite_factor": current_inputs.location_composite_factor
    }


class UpdateParametersPayload(BaseModel):
    units_count: Optional[int] = None
    exchange_rate_ghs_usd: Optional[float] = None
    expected_selling_price_usd: Optional[float] = None
    construction_cost_ghs: Optional[float] = None
    contingency_rate: Optional[float] = None
    land_acquisition_cost_ghs: Optional[float] = None
    equity_contribution_ghs: Optional[float] = None
    loan_amount_ghs: Optional[float] = None
    annual_borrowing_rate: Optional[float] = None
    financing_structure: Optional[str] = None
    construction_duration_months: Optional[int] = None
    holding_period_months: Optional[int] = None
    china_sourcing_enabled: Optional[bool] = None
    painting_specification: Optional[str] = None
    painting_rate_per_m2_ghs: Optional[float] = None
    utilities_specification: Optional[str] = None
    temporary_utilities_ghs: Optional[float] = None
    permanent_utilities_ghs: Optional[float] = None
    region_id: Optional[str] = None
    region_name: Optional[str] = None
    mmda_id: Optional[str] = None
    mmda_name: Optional[str] = None


@app.post("/api/project/parameters")
def update_project_parameters(payload: UpdateParametersPayload):
    """Modify centralized project parameters with immediate system recalculation."""
    global current_inputs
    spec_changed = False
    loc_changed = False
    for field, val in payload.model_dump(exclude_unset=True).items():
        if hasattr(current_inputs, field):
            setattr(current_inputs, field, val)
            if field in ["china_sourcing_enabled", "painting_specification", "utilities_specification"]:
                spec_changed = True
            if field in ["region_id", "mmda_id"]:
                loc_changed = True

    if loc_changed:
        factors = location_engine.get_location_factors(current_inputs.region_id, current_inputs.mmda_id)
        current_inputs.region_name = factors.get("region_name", current_inputs.region_name)
        current_inputs.mmda_name = factors.get("mmda_name", current_inputs.mmda_name)
        current_inputs.location_composite_factor = factors.get("composite_location_factor", 1.0)
        current_inputs.location = f"{current_inputs.mmda_name}, {current_inputs.region_name}, Ghana"
        if "statutory_permits_ghs" not in payload.model_fields_set:
            current_inputs.statutory_permits_ghs = factors.get("statutory_permit_estimate_ghs", current_inputs.statutory_permits_ghs)

    # Recalculate construction cost if specifications or location changed and construction_cost_ghs was not explicit
    if (spec_changed or loc_changed) and "construction_cost_ghs" not in payload.model_fields_set:
        qs = QuantitySurveyingEngine(
            exchange_rate=current_inputs.exchange_rate_ghs_usd,
            units_count=current_inputs.units_count,
            china_sourcing_enabled=current_inputs.china_sourcing_enabled,
            painting_specification=current_inputs.painting_specification,
            utilities_specification=current_inputs.utilities_specification,
            region_id=current_inputs.region_id,
            mmda_id=current_inputs.mmda_id
        )
        boq = qs.generate_detailed_boq()
        gfa_ratio = (current_inputs.gross_floor_area_m2 / 246.0) if current_inputs.gross_floor_area_m2 > 0 else 1.0
        current_inputs.construction_cost_ghs = round(boq["essential_total_ghs"] * gfa_ratio, 2)

    try:
        db_engine.update_project_parameters(1, current_inputs.__dict__)
    except Exception:
        pass

    return {"status": "SUCCESS", "message": "Parameters updated successfully.", "parameters": get_project_parameters()}


# -------------------------------------------------------------
# 1.1 REGIONAL LOCATION & MMDA ENDPOINTS
# -------------------------------------------------------------
@app.get("/api/project/locations/regions")
def get_regions():
    """List all 16 administrative regions of Ghana with key logistics indices."""
    return location_engine.list_regions()


@app.get("/api/project/locations/mmdas")
def get_mmdas(region_id: Optional[str] = Query(None, description="Region code e.g. GAR, ASH, CEN")):
    """List MMDAs (Metropolitan, Municipal and District Assemblies) in Ghana or a given region."""
    return location_engine.list_mmdas(region_id=region_id)


@app.get("/api/project/locations/profile")
def get_location_profile(
    region_id: str = Query("GAR"),
    mmda_id: str = Query("AMA")
):
    """Retrieve detailed location factors, distance from ports/quarries, and cost multipliers."""
    return location_engine.get_location_factors(region_id=region_id, mmda_id=mmda_id)


# -------------------------------------------------------------
# 2. FINANCIAL FEASIBILITY & CASH FLOW ENDPOINTS
# -------------------------------------------------------------
@app.get("/api/project/financials")
def get_financial_evaluation():
    """Deterministic valuation, DCF cash flows, break-even and target prices in GHS and USD."""
    engine = FinancialEngine(current_inputs)
    return engine.compute_all()


@app.get("/api/project/sensitivities")
def get_sensitivity_scenarios():
    """Interactive 2D matrices (price vs cost, borrowing vs interest, FX shocks)."""
    engine = FinancialEngine(current_inputs)
    return engine.run_sensitivity_scenarios()


# -------------------------------------------------------------
# 3. QUANTITY SURVEYING & 20-COLUMN BOQ ENDPOINTS
# -------------------------------------------------------------
@app.get("/api/project/boq")
def get_detailed_boq():
    """Retrieve full 20-column BOQ with phase subtotals, contingency and reconciliation checks."""
    qs = QuantitySurveyingEngine(
        exchange_rate=current_inputs.exchange_rate_ghs_usd,
        units_count=current_inputs.units_count,
        china_sourcing_enabled=current_inputs.china_sourcing_enabled,
        painting_specification=current_inputs.painting_specification,
        utilities_specification=current_inputs.utilities_specification,
        region_id=current_inputs.region_id,
        mmda_id=current_inputs.mmda_id
    )
    return qs.generate_detailed_boq()


# -------------------------------------------------------------
# 4. ARCHITECTURAL DRAWING & VISUAL OVERLAY ENDPOINTS
# -------------------------------------------------------------
@app.get("/api/project/drawings")
def get_drawings_info():
    """Return drawing metadata and extraction result for baseline plan."""
    return drawing_engine.analyze_drawing("Augustus_Architectural.pdf", 3)


@app.get("/api/project/drawings/list")
def list_available_drawings():
    """List all architectural and structural drawings in the project repository."""
    return drawing_engine.list_drawings()


@app.post("/api/project/drawings/upload")
async def upload_drawing(file: UploadFile = File(...)):
    """Upload and ingest a new architectural/engineering drawing (PDF, PNG, JPG, TIFF, DXF)."""
    try:
        content = await file.read()
        saved = drawing_engine.save_uploaded_drawing(file.filename, content)
        # Pre-analyze first page
        analysis = drawing_engine.analyze_drawing(saved.file_name, 1)
        return {
            "status": "SUCCESS",
            "message": f"Successfully ingested {file.filename} ({saved.total_pages} page(s)).",
            "drawing": saved.model_dump(),
            "initial_analysis": analysis.model_dump()
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Upload failed: {str(e)}")


@app.get("/api/project/drawings/analyze")
def analyze_specific_drawing(
    filename: str = Query("Augustus_Architectural.pdf"),
    page: int = Query(1),
    scale: str = Query("1:100")
):
    """Analyze and extract dimensions and spaces for a specific drawing file and page."""
    return drawing_engine.analyze_drawing(filename, page, scale)


@app.get("/api/project/drawings/render/{page_num}")
def render_drawing_page_legacy(page_num: int):
    """Render page for default drawing."""
    img_path = drawing_engine.render_page_to_image("Augustus_Architectural.pdf", page_num)
    if os.path.exists(img_path):
        return FileResponse(img_path, media_type="image/png")
    raise HTTPException(status_code=404, detail="Page render failed.")


@app.get("/api/project/drawings/render-file")
def render_drawing_file_page(
    filename: str = Query("Augustus_Architectural.pdf"),
    page: int = Query(1)
):
    """Render any drawing file and page as high-res PNG."""
    img_path = drawing_engine.render_page_to_image(filename, page)
    if os.path.exists(img_path):
        return FileResponse(img_path, media_type="image/png")
    raise HTTPException(status_code=404, detail="Page render failed.")


class CustomAnnotationPayload(BaseModel):
    filename: str
    page: int
    annotation_id: str
    element_category: str
    element_name: str
    dimension_string: str
    extracted_value: float
    unit: str
    measurement_method: str = "User manual verification"
    confidence_score: float = 1.0
    verification_status: str = "VERIFIED"
    rag_status: str = "GREEN"
    notes: str = ""
    polygon_coords: List[List[float]] = []


@app.post("/api/project/drawings/annotation")
def save_measurement_annotation(payload: CustomAnnotationPayload):
    """Save user-corrected or custom-measured room/dimension on a drawing."""
    from .services.drawing_engine import MeasurementAnnotation
    anno = MeasurementAnnotation(
        annotation_id=payload.annotation_id,
        sheet_reference=f"{payload.filename} (Page {payload.page})",
        element_category=payload.element_category,
        element_name=payload.element_name,
        dimension_string=payload.dimension_string,
        extracted_value=payload.extracted_value,
        unit=payload.unit,
        measurement_method=payload.measurement_method,
        confidence_score=payload.confidence_score,
        verification_status=payload.verification_status,
        rag_status=payload.rag_status,
        notes=payload.notes,
        polygon_coords=payload.polygon_coords
    )
    updated = drawing_engine.add_or_update_annotation(payload.filename, payload.page, anno)
    return {"status": "SUCCESS", "annotations": [a.model_dump() for a in updated]}


class SyncTakeoffPayload(BaseModel):
    gross_floor_area_m2: float
    external_wall_length_m: Optional[float] = None
    filename: Optional[str] = "Augustus_Architectural.pdf"
    notes: Optional[str] = None


@app.post("/api/project/drawings/sync")
def sync_takeoff_to_project(payload: SyncTakeoffPayload):
    """Sync newly extracted/verified GFA to project parameters, recalculate BOQ, and record history revision."""
    global current_inputs
    current_inputs.gross_floor_area_m2 = payload.gross_floor_area_m2
    # Baseline direct construction cost scales with GFA relative to base 246m2
    base_cost_per_m2 = 1_345_200.0 / 246.0
    current_inputs.construction_cost_ghs = round(payload.gross_floor_area_m2 * base_cost_per_m2, 2)
    
    # Generate updated BOQ and record snapshot
    qs = QuantitySurveyingEngine(
        exchange_rate=current_inputs.exchange_rate_ghs_usd,
        units_count=current_inputs.units_count,
        china_sourcing_enabled=current_inputs.china_sourcing_enabled,
        painting_specification=current_inputs.painting_specification,
        utilities_specification=current_inputs.utilities_specification,
        region_id=current_inputs.region_id,
        mmda_id=current_inputs.mmda_id
    )
    boq = qs.generate_detailed_boq()
    snap = history_engine.record_snapshot(
        plan_name=payload.filename or "Takeoff_Sync.pdf",
        gfa_m2=payload.gross_floor_area_m2,
        boq_data=boq,
        notes=payload.notes or f"Synchronized takeoff from plan (GFA: {payload.gross_floor_area_m2} m²)"
    )

    return {
        "status": "SUCCESS",
        "message": f"Updated project GFA to {payload.gross_floor_area_m2} m² and recorded history revision {snap.revision_tag}.",
        "snapshot": snap.model_dump(),
        "parameters": get_project_parameters()
    }


# -------------------------------------------------------------
# 5. GHANA MARKET PRICES & SUPPLIER REGISTRY ENDPOINTS
# -------------------------------------------------------------
@app.get("/api/project/prices")
def get_market_prices():
    """List 2026 Greater Accra building material and labour prices with freshness flags."""
    return {
        "prices": price_engine.list_all_prices(),
        "historical_trends": price_engine.get_historical_trends()
    }


class PriceUpdatePayload(BaseModel):
    item_code: str
    selected_procurement_price: float
    supplier: Optional[str] = None
    verification_status: Optional[str] = None


@app.post("/api/project/prices/update")
def update_market_price(payload: PriceUpdatePayload):
    """Update procurement price for a material item."""
    try:
        updated = price_engine.update_price(
            payload.item_code,
            payload.model_dump(exclude_unset=True)
        )
        return {"status": "SUCCESS", "updated_record": updated.model_dump()}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# -------------------------------------------------------------
# 6. CONSTRUCTION SCHEDULING & EVM ENDPOINTS
# -------------------------------------------------------------
@app.get("/api/project/schedule")
def get_construction_schedule():
    """Return 6-month WBS, Gantt milestones, EVM performance and delay impact calculator."""
    sch = SchedulingEngine(
        exchange_rate=current_inputs.exchange_rate_ghs_usd,
        annual_interest_rate=current_inputs.annual_borrowing_rate,
        total_budget_ghs=current_inputs.construction_cost_ghs * (1.0 + current_inputs.contingency_rate) * current_inputs.units_count
    )
    return sch.get_full_schedule()


# -------------------------------------------------------------
# 7. PROCUREMENT & INVENTORY TRACKING ENDPOINTS
# -------------------------------------------------------------
@app.get("/api/project/procurement")
def get_procurement_overview():
    """3-way supplier comparisons, POs, inventory balances, wastage %, and anomaly alerts."""
    proc = ProcurementEngine(exchange_rate=current_inputs.exchange_rate_ghs_usd)
    return {
        "rfqs": [r.model_dump() for r in proc.get_rfq_comparisons()],
        "purchase_orders": [p.model_dump() for p in proc.get_purchase_orders()],
        "inventory": [i.model_dump() for i in proc.get_inventory_tracking()],
        "alerts": [a.model_dump() for a in proc.get_procurement_alerts()],
        "china_sourcing": proc.get_china_sourcing_analysis()
    }


# -------------------------------------------------------------
# 8. MONTE CARLO RISK SIMULATION ENDPOINTS
# -------------------------------------------------------------
class SimulationPayload(BaseModel):
    iterations: int = 10_000
    random_seed: int = 42


@app.post("/api/project/simulate")
def run_monte_carlo_simulation(payload: SimulationPayload):
    """Execute 10,000 vector iterations simulating simultaneous project risks."""
    sim = MonteCarloSimulationEngine(
        iterations=payload.iterations,
        random_seed=payload.random_seed
    )
    return sim.run_simulation(
        base_construction_cost_ghs=current_inputs.construction_cost_ghs,
        base_contingency_ghs=current_inputs.construction_cost_ghs * current_inputs.contingency_rate,
        base_selling_price_usd=current_inputs.expected_selling_price_usd,
        base_exchange_rate=current_inputs.exchange_rate_ghs_usd,
        base_interest_rate=current_inputs.annual_borrowing_rate,
        base_land_cost_ghs=current_inputs.land_acquisition_cost_ghs or 180_000.0,
        units_count=current_inputs.units_count
    )


# -------------------------------------------------------------
# 9. REPORT EXPORTS (EXCEL, PDF, CSV)
# -------------------------------------------------------------
@app.get("/api/reports/download/{report_type}")
def download_project_report(report_type: str):
    """Download executive Excel (.xlsx), PDF (.pdf) or BOQ (.csv)."""
    fin = FinancialEngine(current_inputs).compute_all()
    boq = QuantitySurveyingEngine(
        exchange_rate=current_inputs.exchange_rate_ghs_usd,
        units_count=current_inputs.units_count,
        china_sourcing_enabled=current_inputs.china_sourcing_enabled,
        painting_specification=current_inputs.painting_specification,
        utilities_specification=current_inputs.utilities_specification,
        region_id=current_inputs.region_id,
        mmda_id=current_inputs.mmda_id
    ).generate_detailed_boq()
    sch = SchedulingEngine(exchange_rate=current_inputs.exchange_rate_ghs_usd, annual_interest_rate=current_inputs.annual_borrowing_rate).get_full_schedule()
    proc = ProcurementEngine(exchange_rate=current_inputs.exchange_rate_ghs_usd)
    proc_dict = {"rfqs": [r.model_dump() for r in proc.get_rfq_comparisons()], "pos": [p.model_dump() for p in proc.get_purchase_orders()]}
    sim = MonteCarloSimulationEngine(iterations=10000).run_simulation()

    if report_type.lower() == "excel" or report_type.lower() == "xlsx":
        path = reporting_engine.generate_excel_workbook(fin, boq, sch, proc_dict, sim)
        return FileResponse(path, filename="Augustus_Frimpong_Development_Master_Model.xlsx", media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    elif report_type.lower() == "pdf":
        path = reporting_engine.generate_pdf_report(fin, boq, sch, sim)
        return FileResponse(path, filename="Augustus_Frimpong_Executive_Report.pdf", media_type="application/pdf")
    elif report_type.lower() == "csv":
        path = reporting_engine.generate_boq_csv(boq)
        return FileResponse(path, filename="Augustus_Frimpong_BOQ.csv", media_type="text/csv")
    else:
        raise HTTPException(status_code=400, detail="Invalid report type. Supported: excel, pdf, csv.")


# -------------------------------------------------------------
# 10. PLAN & BOQ REVISION HISTORY & AUDIT TRAIL ENDPOINTS
# -------------------------------------------------------------
@app.get("/api/project/history")
def get_plan_boq_history():
    """Return chronological audit trail of all uploaded plans and corresponding BOQ snapshots."""
    return {
        "snapshots": history_engine.list_snapshots(),
        "total_revisions": len(history_engine.snapshots)
    }


@app.get("/api/project/history/compare")
def compare_plan_revisions(
    rev_a: str = Query(..., description="Revision ID or tag for baseline A"),
    rev_b: str = Query(..., description="Revision ID or tag for comparison B")
):
    """Side-by-side variance analysis (GFA, budget delta, cost/m2, phase subtotals) between two revisions."""
    try:
        return history_engine.compare_revisions(rev_a, rev_b)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


class SnapshotManualPayload(BaseModel):
    plan_name: Optional[str] = "Augustus_Architectural.pdf"
    revision_tag: Optional[str] = None
    notes: Optional[str] = "Manual revision snapshot"


@app.post("/api/project/history/snapshot")
def create_history_snapshot(payload: SnapshotManualPayload):
    """Capture current plan parameters and 20-column BOQ as a permanent historical snapshot."""
    qs = QuantitySurveyingEngine(
        exchange_rate=current_inputs.exchange_rate_ghs_usd,
        units_count=current_inputs.units_count,
        china_sourcing_enabled=current_inputs.china_sourcing_enabled,
        painting_specification=current_inputs.painting_specification,
        utilities_specification=current_inputs.utilities_specification,
        region_id=current_inputs.region_id,
        mmda_id=current_inputs.mmda_id
    )
    boq = qs.generate_detailed_boq()
    snap = history_engine.record_snapshot(
        plan_name=payload.plan_name or "Augustus_Architectural.pdf",
        gfa_m2=current_inputs.gross_floor_area_m2,
        boq_data=boq,
        revision_tag=payload.revision_tag,
        notes=payload.notes or "Manual snapshot capture"
    )
    return {"status": "SUCCESS", "snapshot": snap.model_dump()}


@app.post("/api/project/history/activate/{revision_id}")
def activate_history_revision(revision_id: str):
    """Activate a historical plan and BOQ revision as the active project baseline."""
    target = history_engine.set_active_baseline(revision_id)
    if not target:
        raise HTTPException(status_code=404, detail=f"Revision {revision_id} not found.")

    global current_inputs
    current_inputs.gross_floor_area_m2 = target.gross_floor_area_m2
    current_inputs.construction_cost_ghs = target.essential_direct_cost_ghs
    if target.exchange_rate and target.exchange_rate > 0:
        current_inputs.exchange_rate_ghs_usd = target.exchange_rate

    return {
        "status": "SUCCESS",
        "message": f"Activated revision {target.revision_tag} ({target.plan_name}) as active project baseline.",
        "active_snapshot": target.model_dump(),
        "parameters": get_project_parameters()
    }


# -------------------------------------------------------------
# 11. DATABASE STATUS, RAW TABLES & BACKUP ENDPOINTS
# -------------------------------------------------------------
class MySQLConnectionPayload(BaseModel):
    mysql_url: Optional[str] = None
    host: Optional[str] = None
    port: int = 3306
    user: Optional[str] = None
    password: Optional[str] = None
    database: Optional[str] = None
    create_database: bool = True
    auto_seed: bool = True
    migrate_from_sqlite: bool = False


class SQLiteConnectionPayload(BaseModel):
    db_path: Optional[str] = None
    auto_seed: bool = True


def _resolve_mysql_payload(payload: MySQLConnectionPayload) -> Dict[str, Any]:
    """Resolve MySQL connection settings from request payload with env-var fallbacks."""
    if payload.mysql_url:
        return parse_mysql_url(payload.mysql_url.strip())
    return {
        "host": payload.host or os.environ.get("MYSQL_HOST", "127.0.0.1"),
        "port": payload.port or int(os.environ.get("MYSQL_PORT", "3306")),
        "user": payload.user or os.environ.get("MYSQL_USER", "root"),
        "password": payload.password if payload.password is not None else os.environ.get("MYSQL_PASSWORD", ""),
        "database": payload.database or os.environ.get("MYSQL_DATABASE", "apataiq"),
    }


@app.get("/api/database/status")
def get_database_status():
    """Return database engine status, schema tables, row counts, and disk size."""
    return db_engine.get_database_status()


@app.get("/api/database/config")
def get_database_config():
    """Return current database backend and non-sensitive connection settings."""
    return db_engine.get_connection_config()


@app.post("/api/database/mysql/test")
def test_mysql_connection(payload: MySQLConnectionPayload = Body(default=MySQLConnectionPayload())):
    """Test connectivity to a MySQL server without switching the active backend."""
    try:
        cfg = _resolve_mysql_payload(payload)
        result = DatabaseEngine.test_mysql_connection(cfg)
        return {"status": "SUCCESS", **result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"MySQL connection failed: {e}")


@app.post("/api/database/mysql/connect")
def connect_mysql_database(payload: MySQLConnectionPayload):
    """Connect the active backend to MySQL, initialize tables, and optionally migrate SQLite data."""
    try:
        cfg = _resolve_mysql_payload(payload)
        previous_sqlite_path = db_engine.db_path
        status = db_engine.connect_mysql(
            cfg,
            create_database=payload.create_database,
            auto_seed=(payload.auto_seed and not payload.migrate_from_sqlite),
        )
        migrated = None
        if payload.migrate_from_sqlite:
            migrated = db_engine.migrate_from_sqlite(source_db_path=previous_sqlite_path, overwrite=True)
            status = db_engine.get_database_status()
        _sync_current_inputs_from_db(1)
        return {
            "status": "SUCCESS",
            "message": f"Connected to MySQL database '{cfg['database']}' on {cfg['host']}:{cfg['port']}.",
            "migrated_rows": migrated,
            "database": status,
            "config": db_engine.get_connection_config(),
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to connect to MySQL: {e}")


@app.post("/api/database/sqlite/connect")
def connect_sqlite_database(payload: SQLiteConnectionPayload = Body(default=SQLiteConnectionPayload())):
    """Switch the active backend back to local SQLite."""
    try:
        status = db_engine.connect_sqlite(db_path=payload.db_path, auto_seed=payload.auto_seed)
        _sync_current_inputs_from_db(1)
        return {
            "status": "SUCCESS",
            "message": "Connected to SQLite database.",
            "database": status,
            "config": db_engine.get_connection_config(),
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to connect to SQLite: {e}")


@app.post("/api/database/migrate")
def migrate_sqlite_to_active_database(
    source_db_path: Optional[str] = Body(None, embed=True),
    overwrite: bool = Body(True, embed=True),
):
    """Migrate all records from a SQLite file into the currently active database (e.g. MySQL)."""
    if db_engine.backend != "mysql":
        raise HTTPException(
            status_code=400,
            detail="Active backend is SQLite. Connect to MySQL first via POST /api/database/mysql/connect.",
        )
    try:
        counts = db_engine.migrate_from_sqlite(source_db_path=source_db_path, overwrite=overwrite)
        _sync_current_inputs_from_db(1)
        return {
            "status": "SUCCESS",
            "message": "SQLite data migrated to MySQL successfully.",
            "migrated_rows": counts,
            "database": db_engine.get_database_status(),
        }
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Migration failed: {e}")


@app.get("/api/database/table/{table_name}")
def get_database_table_rows(
    table_name: str,
    limit: int = Query(50, le=500),
    offset: int = Query(0, ge=0)
):
    """Query raw records from any database table (e.g. boq_items, market_prices, procurement_rfqs, projects)."""
    allowed_tables = {
        "projects", "project_parameters", "boq_items", "plan_revisions",
        "market_prices", "procurement_rfqs", "purchase_orders", "schedule_tasks"
    }
    if table_name not in allowed_tables:
        raise HTTPException(status_code=400, detail=f"Table '{table_name}' not accessible. Allowed: {list(allowed_tables)}")

    ph = db_engine.placeholder
    with db_engine.get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(f"SELECT * FROM {table_name} LIMIT {ph} OFFSET {ph};", (limit, offset))
        rows = [dict(r) for r in cursor.fetchall()]
        cursor.execute(f"SELECT COUNT(*) as total FROM {table_name};")
        total = cursor.fetchone()["total"]
        return {"table": table_name, "total_records": total, "limit": limit, "offset": offset, "records": rows}


@app.post("/api/database/seed")
def reseed_database():
    """Reseed all tables with baseline Ghanaian construction dataset."""
    db_engine.seed_all_modules(project_id=1)
    return {"status": "SUCCESS", "message": "Database reseeded successfully.", "database": db_engine.get_database_status()}


@app.post("/api/database/backup")
def backup_database():
    """Create a hot backup of the SQLite database or JSON snapshot for MySQL."""
    dest = db_engine.backup_database()
    return {"status": "SUCCESS", "message": f"Backup created successfully at {os.path.basename(dest)}", "backup_path": dest}


# -------------------------------------------------------------
# 12. FRONTEND WEB APPLICATION SERVING
# -------------------------------------------------------------
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
frontend_dir = os.path.join(BASE_DIR, "frontend")
static_dir = os.path.join(frontend_dir, "static")
index_file = os.path.join(frontend_dir, "index.html")

if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.get("/")
def serve_index():
    """Serve main frontend web dashboard."""
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return {"message": "ApataIQ API is running. Access API docs at /docs"}
