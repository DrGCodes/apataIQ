"""
FastAPI Main Application & REST API
Intelligent Construction Quantity Surveying, Project Management & Real Estate Investment Analysis System
"""

import os
import hmac
from typing import Dict, Any, Optional, List
from fastapi import FastAPI, HTTPException, Query, Body, File, UploadFile, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .services.financial_engine import ProjectFinancialInputs, FinancialEngine
from .services.qs_engine import QuantitySurveyingEngine
from .services.market_price_engine import MarketPriceEngine
from .services.drawing_engine import DrawingEngine, MeasurementAnnotation
from .services.scheduling_engine import SchedulingEngine
from .services.procurement_engine import ProcurementEngine
from .services.monte_carlo_engine import MonteCarloSimulationEngine, MonteCarloConfig
from .services.reporting_engine import ReportingEngine
from .services.history_engine import HistoryEngine
from .services.location_engine import LocationEngine
from .services.database import DatabaseEngine, parse_mysql_url

app = FastAPI(
    title="ApataIQ — Intelligent Construction QS & Real Estate Investment System",
    description="Database-backed Quantity Surveying, Construction Project Management & Real Estate Feasibility Engine",
    version="1.1.0",
)


def _configure_cors() -> Dict[str, Any]:
    raw_origins = os.environ.get("CORS_ALLOWED_ORIGINS", "").strip()
    if raw_origins:
        origins = [o.strip() for o in raw_origins.split(",") if o.strip()]
        return {"allow_origins": origins, "allow_credentials": True}
    is_prod = os.environ.get("RENDER") is not None or os.environ.get("ENVIRONMENT") == "production"
    if is_prod:
        return {"allow_origins": [], "allow_credentials": False}
    return {
        "allow_origins": [
            "http://localhost:5000",
            "http://127.0.0.1:5000",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
        ],
        "allow_credentials": True,
    }


_cors_cfg = _configure_cors()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_cfg["allow_origins"],
    allow_credentials=_cors_cfg["allow_credentials"],
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Non-destructive startup: run pending migrations and reference location seeding only.
db_engine = DatabaseEngine()
if os.environ.get("APATAIQ_AUTO_SEED_DEMO", "").strip().lower() == "true":
    if not db_engine.list_projects():
        db_engine.seed_demo_data(project_id=1)

reporting_engine = ReportingEngine()


def _is_production() -> bool:
    return os.environ.get("RENDER") is not None or os.environ.get("ENVIRONMENT") == "production"


def _require_database_admin(
    x_admin_token: Optional[str] = Header(default=None, alias="X-Admin-Token"),
    authorization: Optional[str] = Header(default=None),
):
    """Protect operational database endpoints using APATAIQ_ADMIN_TOKEN."""
    configured_token = os.environ.get("APATAIQ_ADMIN_TOKEN", "").strip()
    if not configured_token:
        if _is_production():
            raise HTTPException(
                status_code=403,
                detail="Database admin endpoints are disabled in production unless APATAIQ_ADMIN_TOKEN is configured.",
            )
        return

    provided = x_admin_token
    if not provided and authorization and authorization.lower().startswith("bearer "):
        provided = authorization[7:].strip()

    if not provided or not hmac.compare_digest(provided, configured_token):
        raise HTTPException(status_code=401, detail="Invalid or missing admin token.")


def _load_project_inputs(project_id: int) -> ProjectFinancialInputs:
    """Load persisted project and parameter record from the database."""
    saved = db_engine.get_project_inputs(project_id)
    if not saved:
        raise HTTPException(
            status_code=404,
            detail=f"Project {project_id} not found. Create a project via POST /api/projects or run demo seeding.",
        )
    inputs = ProjectFinancialInputs()
    for k, v in saved.items():
        if hasattr(inputs, k) and (v is not None or k in ("land_acquisition_cost_ghs", "equity_contribution_ghs", "loan_amount_ghs")):
            setattr(inputs, k, v)
    return inputs


def _project_params_response(project_id: int, inputs: ProjectFinancialInputs) -> Dict[str, Any]:
    return {
        "project_id": project_id,
        "client_name": inputs.client_name,
        "project_name": inputs.project_name,
        "location": inputs.location,
        "property_type": inputs.property_type,
        "units_count": inputs.units_count,
        "gross_floor_area_m2": inputs.gross_floor_area_m2,
        "construction_start": inputs.construction_start,
        "construction_completion": inputs.construction_completion,
        "construction_duration_months": inputs.construction_duration_months,
        "holding_period_months": inputs.holding_period_months,
        "exchange_rate_ghs_usd": inputs.exchange_rate_ghs_usd,
        "budget_exchange_rate": inputs.budget_exchange_rate,
        "exchange_rate_source": inputs.exchange_rate_source,
        "exchange_rate_effective_date": inputs.exchange_rate_effective_date,
        "expected_selling_price_usd": inputs.expected_selling_price_usd,
        "construction_cost_ghs": inputs.construction_cost_ghs,
        "contingency_rate": inputs.contingency_rate,
        "land_acquisition_cost_ghs": inputs.land_acquisition_cost_ghs,
        "equity_contribution_ghs": inputs.equity_contribution_ghs,
        "loan_amount_ghs": inputs.loan_amount_ghs,
        "loan_origination_fee_rate": inputs.loan_origination_fee_rate,
        "sales_commission_rate": inputs.sales_commission_rate,
        "legal_and_closing_rate": inputs.legal_and_closing_rate,
        "marketing_cost_ghs": inputs.marketing_cost_ghs,
        "statutory_permits_ghs": inputs.statutory_permits_ghs,
        "professional_fees_ghs": inputs.professional_fees_ghs,
        "profit_tax_rate": inputs.profit_tax_rate,
        "annual_borrowing_rate": inputs.annual_borrowing_rate,
        "financing_structure": inputs.financing_structure,
        "debt_financing_ratio": inputs.debt_financing_ratio,
        "china_sourcing_enabled": inputs.china_sourcing_enabled,
        "painting_specification": inputs.painting_specification,
        "painting_rate_per_m2_ghs": inputs.painting_rate_per_m2_ghs,
        "utilities_specification": inputs.utilities_specification,
        "temporary_utilities_ghs": inputs.temporary_utilities_ghs,
        "permanent_utilities_ghs": inputs.permanent_utilities_ghs,
        "region_id": inputs.region_id,
        "region_name": inputs.region_name,
        "mmda_id": inputs.mmda_id,
        "mmda_name": inputs.mmda_name,
        "location_composite_factor": inputs.location_composite_factor,
        "input_quality": inputs.get_input_quality_map(),
    }


def _build_qs_engine(project_id: int, inputs: ProjectFinancialInputs) -> QuantitySurveyingEngine:
    return QuantitySurveyingEngine(
        exchange_rate=inputs.exchange_rate_ghs_usd,
        units_count=inputs.units_count,
        china_sourcing_enabled=inputs.china_sourcing_enabled,
        painting_specification=inputs.painting_specification,
        utilities_specification=inputs.utilities_specification,
        region_id=inputs.region_id,
        mmda_id=inputs.mmda_id,
        contingency_rate=inputs.contingency_rate,
        db_engine=db_engine,
        project_id=project_id,
    )


# -------------------------------------------------------------
# 0. PROJECTS MANAGEMENT (MULTI-PROJECT ISOLATION)
# -------------------------------------------------------------
class CreateProjectPayload(BaseModel):
    client_name: str = Field(..., min_length=1, max_length=200)
    project_name: str = Field(..., min_length=1, max_length=200)
    property_type: str = "Two-storey residential development"
    region_id: str = "GAR"
    mmda_id: Optional[str] = "AMA"
    gross_floor_area_m2: float = Field(245.8, gt=0)
    units_count: int = Field(1, ge=1, le=500)
    exchange_rate_ghs_usd: float = Field(16.0, gt=0)
    expected_selling_price_usd: float = Field(230000.0, gt=0)
    construction_cost_ghs: float = Field(1529876.25, gt=0)
    contingency_rate: float = Field(0.10, ge=0.0, le=1.0)
    land_acquisition_cost_ghs: Optional[float] = Field(None, ge=0.0)
    equity_contribution_ghs: Optional[float] = Field(None, ge=0.0)
    loan_amount_ghs: Optional[float] = Field(None, ge=0.0)


@app.get("/api/projects")
def list_projects():
    """List all projects in the database."""
    return {"projects": db_engine.list_projects()}


@app.post("/api/projects", status_code=201)
def create_project(payload: CreateProjectPayload):
    """Create a new isolated project and validate its location profile."""
    try:
        loc_engine = LocationEngine(db_engine=db_engine)
        factors = loc_engine.get_location_factors(payload.region_id, payload.mmda_id)
        data = payload.model_dump()
        data["region_id"] = factors["region_id"]
        data["region_name"] = factors["region_name"]
        data["mmda_id"] = factors["mmda_id"]
        data["mmda_name"] = factors["mmda_name"]
        data["location"] = f"{factors['mmda_name']}, {factors['region_name']}, Ghana"
        created = db_engine.create_project(data)
        return {"status": "SUCCESS", "project": created}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# -------------------------------------------------------------
# 1. PROJECT PARAMETERS & SETTINGS ENDPOINTS
# -------------------------------------------------------------
@app.get("/api/project/parameters")
def get_project_parameters(project_id: int = Query(1, ge=1)):
    """Retrieve current persisted project parameters."""
    inputs = _load_project_inputs(project_id)
    return _project_params_response(project_id, inputs)


class UpdateParametersPayload(BaseModel):
    units_count: Optional[int] = Field(None, ge=1, le=500)
    gross_floor_area_m2: Optional[float] = Field(None, gt=0)
    exchange_rate_ghs_usd: Optional[float] = Field(None, gt=0)
    exchange_rate_source: Optional[str] = None
    exchange_rate_effective_date: Optional[str] = None
    expected_selling_price_usd: Optional[float] = Field(None, gt=0)
    construction_cost_ghs: Optional[float] = Field(None, gt=0)
    contingency_rate: Optional[float] = Field(None, ge=0.0, le=1.0)
    land_acquisition_cost_ghs: Optional[float] = Field(None, ge=0.0)
    equity_contribution_ghs: Optional[float] = Field(None, ge=0.0)
    loan_amount_ghs: Optional[float] = Field(None, ge=0.0)
    annual_borrowing_rate: Optional[float] = Field(None, ge=0.0, le=2.0)
    financing_structure: Optional[str] = None
    debt_financing_ratio: Optional[float] = Field(None, ge=0.0, le=1.0)
    construction_duration_months: Optional[int] = Field(None, ge=1, le=120)
    holding_period_months: Optional[int] = Field(None, ge=0, le=120)
    china_sourcing_enabled: Optional[bool] = None
    painting_specification: Optional[str] = None
    painting_rate_per_m2_ghs: Optional[float] = Field(None, gt=0)
    utilities_specification: Optional[str] = None
    temporary_utilities_ghs: Optional[float] = Field(None, ge=0.0)
    permanent_utilities_ghs: Optional[float] = Field(None, ge=0.0)
    region_id: Optional[str] = None
    region_name: Optional[str] = None
    mmda_id: Optional[str] = None
    mmda_name: Optional[str] = None
    input_quality: Optional[Dict[str, str]] = None


@app.post("/api/project/parameters")
def update_project_parameters(
    payload: UpdateParametersPayload,
    project_id: int = Query(1, ge=1),
):
    """Validate and persist centralized project parameters to the database."""
    inputs = _load_project_inputs(project_id)
    updates = payload.model_dump(exclude_unset=True)

    if "financing_structure" in updates and updates["financing_structure"]:
        fs = updates["financing_structure"].upper()
        if fs not in {"A", "B", "C", "D", "E", "F", "G"}:
            raise HTTPException(status_code=400, detail="financing_structure must be one of A, B, C, D, E, F, G.")
        updates["financing_structure"] = fs

    spec_changed = False
    loc_changed = False
    quality = inputs.get_input_quality_map()

    for field, val in updates.items():
        if field == "input_quality" and isinstance(val, dict):
            quality.update(val)
            continue
        if hasattr(inputs, field):
            setattr(inputs, field, val)
            if field in quality:
                quality[field] = "MISSING" if val is None else "USER_ENTERED"
            if field in ("china_sourcing_enabled", "painting_specification", "utilities_specification"):
                spec_changed = True
            if field in ("region_id", "mmda_id"):
                loc_changed = True

    loc_engine = LocationEngine(db_engine=db_engine)
    if loc_changed:
        try:
            mmda_arg = updates.get("mmda_id") if "mmda_id" in updates else (inputs.mmda_id if "region_id" not in updates else None)
            factors = loc_engine.get_location_factors(inputs.region_id, mmda_arg)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        inputs.region_id = factors["region_id"]
        inputs.region_name = factors["region_name"]
        inputs.mmda_id = factors["mmda_id"]
        inputs.mmda_name = factors["mmda_name"]
        inputs.location_composite_factor = factors["composite_location_factor"]
        inputs.location = f"{inputs.mmda_name}, {inputs.region_name}, Ghana"
        if "statutory_permits_ghs" not in payload.model_fields_set:
            inputs.statutory_permits_ghs = factors["statutory_permit_fee_ghs"]

    if (spec_changed or loc_changed) and "construction_cost_ghs" not in payload.model_fields_set:
        qs = _build_qs_engine(project_id, inputs)
        boq = qs.generate_detailed_boq()
        gfa_ratio = (inputs.gross_floor_area_m2 / 246.0) if inputs.gross_floor_area_m2 > 0 else 1.0
        inputs.construction_cost_ghs = round(boq["essential_total_ghs"] * gfa_ratio, 2)
        db_engine.save_boq_items(project_id, boq["items"])

    try:
        inputs.validate_ranges()
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    db_updates = dict(inputs.__dict__)
    db_updates["input_quality_json"] = quality
    db_engine.update_project_parameters(project_id, db_updates)
    persisted = _load_project_inputs(project_id)
    return {
        "status": "SUCCESS",
        "message": "Parameters updated successfully.",
        "parameters": _project_params_response(project_id, persisted),
    }


# -------------------------------------------------------------
# 1.1 REGIONAL LOCATION & MMDA ENDPOINTS
# -------------------------------------------------------------
@app.get("/api/project/locations/regions")
def get_regions():
    """List all 16 administrative regions of Ghana with key logistics indices."""
    return LocationEngine(db_engine=db_engine).list_regions()


@app.get("/api/project/locations/mmdas")
def get_mmdas(region_id: Optional[str] = Query(None, description="Region code e.g. GAR, ASH, CEN")):
    """List representative MMDAs in Ghana or in a given region."""
    try:
        return LocationEngine(db_engine=db_engine).list_mmdas(region_id=region_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/project/locations/profile")
def get_location_profile(
    region_id: str = Query("GAR"),
    mmda_id: Optional[str] = Query(None),
):
    """Retrieve location factors and cost multipliers; rejects unknown region/MMDA codes."""
    try:
        return LocationEngine(db_engine=db_engine).get_location_factors(region_id=region_id, mmda_id=mmda_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# -------------------------------------------------------------
# 2. FINANCIAL FEASIBILITY & CASH FLOW ENDPOINTS
# -------------------------------------------------------------
@app.get("/api/project/financials")
def get_financial_evaluation(project_id: int = Query(1, ge=1)):
    """Deterministic valuation, DCF cash flows, break-even and target prices in GHS and USD."""
    inputs = _load_project_inputs(project_id)
    try:
        return FinancialEngine(inputs).compute_all()
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/project/sensitivities")
def get_sensitivity_scenarios(project_id: int = Query(1, ge=1)):
    """Interactive 2D matrices (price vs cost, borrowing vs interest, FX shocks)."""
    inputs = _load_project_inputs(project_id)
    try:
        return FinancialEngine(inputs).run_sensitivity_scenarios()
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# -------------------------------------------------------------
# 3. QUANTITY SURVEYING & 20-COLUMN BOQ ENDPOINTS
# -------------------------------------------------------------
@app.get("/api/project/boq")
def get_detailed_boq(
    project_id: int = Query(1, ge=1),
    regenerate: bool = Query(False),
):
    """Retrieve persisted 20-column BOQ (returns empty state if ungenerated unless regenerate=true)."""
    inputs = _load_project_inputs(project_id)
    qs = _build_qs_engine(project_id, inputs)
    if not regenerate:
        persisted = qs.get_persisted_boq()
        if persisted is not None:
            return {**persisted, "is_empty": False}
        loc_profile = qs.location_engine.get_location_factors(inputs.region_id, inputs.mmda_id)
        empty_summary = qs._summarize_boq_items([], loc_profile)
        return {**empty_summary, "is_empty": True}

    boq = qs.generate_detailed_boq()
    db_engine.save_boq_items(project_id, boq["items"])
    db_engine.update_project_parameters(project_id, {"construction_cost_ghs": boq["essential_total_ghs"]})
    return {**boq, "is_empty": False}


@app.post("/api/project/boq/generate")
def generate_project_boq(project_id: int = Query(1, ge=1)):
    """Generate and persist 20-column BOQ from the project's saved inputs, location, and DB market prices."""
    inputs = _load_project_inputs(project_id)
    qs = _build_qs_engine(project_id, inputs)
    boq = qs.generate_detailed_boq()
    db_engine.save_boq_items(project_id, boq["items"])
    db_engine.update_project_parameters(project_id, {"construction_cost_ghs": boq["essential_total_ghs"]})
    return {"status": "SUCCESS", "boq": {**boq, "is_empty": False}}


class BOQItemUpdatePayload(BaseModel):
    work_description: Optional[str] = None
    material_specification: Optional[str] = None
    quantity: Optional[float] = Field(None, gt=0)
    material_unit_cost: Optional[float] = Field(None, ge=0)
    labour_unit_cost: Optional[float] = Field(None, ge=0)
    equipment_unit_cost: Optional[float] = Field(None, ge=0)
    transportation_cost: Optional[float] = Field(None, ge=0)
    supplier: Optional[str] = None
    price_source: Optional[str] = None
    measurement_confidence: Optional[str] = None
    source_status: Optional[str] = None
    procurement_status: Optional[str] = None
    actual_expenditure_ghs: Optional[float] = Field(None, ge=0)
    remarks: Optional[str] = None
    change_reason: str = "User BOQ adjustment"


@app.patch("/api/project/boq/{item_number}")
def update_boq_line_item(
    item_number: str,
    payload: BOQItemUpdatePayload,
    project_id: int = Query(1, ge=1),
):
    """Edit a persisted BOQ line item, recalculate BOQ & project budget, and record audit history."""
    inputs = _load_project_inputs(project_id)
    updates = payload.model_dump(exclude_unset=True)
    change_reason = updates.pop("change_reason", "User BOQ adjustment")
    if "source_status" not in updates:
        updates["source_status"] = "USER_ENTERED"

    valid_source_statuses = {"VERIFIED_QUOTE", "ESTIMATE", "USER_ENTERED", "MEASURED", "PROVISIONAL"}
    if updates["source_status"] not in valid_source_statuses:
        raise HTTPException(status_code=400, detail=f"Invalid source_status. Allowed: {sorted(valid_source_statuses)}")

    try:
        updated_row = db_engine.update_boq_item(
            project_id=project_id,
            item_number=item_number,
            updates=updates,
            exchange_rate=inputs.exchange_rate_ghs_usd,
            change_reason=change_reason,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    qs = _build_qs_engine(project_id, inputs)
    boq = qs.get_persisted_boq()
    if boq:
        db_engine.update_project_parameters(project_id, {"construction_cost_ghs": boq["essential_total_ghs"]})
    return {"status": "SUCCESS", "updated_item": updated_row, "boq_summary": boq}


@app.get("/api/project/boq/revisions")
def list_boq_edit_revisions(
    project_id: int = Query(1, ge=1),
    item_number: Optional[str] = Query(None),
):
    """Return audit trail of BOQ line-item edits."""
    _load_project_inputs(project_id)
    return {"revisions": db_engine.list_boq_revisions(project_id=project_id, item_number=item_number)}


# -------------------------------------------------------------
# 4. ARCHITECTURAL DRAWING & VISUAL OVERLAY ENDPOINTS
# -------------------------------------------------------------
@app.get("/api/project/drawings")
def get_drawings_info(project_id: int = Query(1, ge=1)):
    """Return drawing metadata and extraction result for the project's first registered drawing."""
    _load_project_inputs(project_id)
    drawing_engine = DrawingEngine(db_engine=db_engine, project_id=project_id)
    registered = drawing_engine.list_drawings()
    if not registered:
        raise HTTPException(status_code=404, detail=f"No drawings registered for project {project_id}.")
    first = registered[0]
    default_page = 3 if (first.file_name == "Augustus_Architectural.pdf" and first.total_pages >= 3) else 1
    try:
        return drawing_engine.analyze_drawing(first.file_name, default_page)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/project/drawings/list")
def list_available_drawings(project_id: int = Query(1, ge=1)):
    """List all architectural and structural drawings in the project repository."""
    _load_project_inputs(project_id)
    return DrawingEngine(db_engine=db_engine, project_id=project_id).list_drawings()


@app.post("/api/project/drawings/upload")
async def upload_drawing(
    file: UploadFile = File(...),
    project_id: int = Query(1, ge=1),
    overwrite: bool = Query(False),
):
    """Validate and ingest a new architectural/engineering drawing (PDF, PNG, JPG, TIFF)."""
    _load_project_inputs(project_id)
    drawing_engine = DrawingEngine(db_engine=db_engine, project_id=project_id)
    try:
        content = await file.read()
        saved = drawing_engine.save_uploaded_drawing(file.filename or "", content, overwrite=overwrite)
        analysis = drawing_engine.analyze_drawing(saved.file_name, 1)
        return {
            "status": "SUCCESS",
            "message": f"Successfully ingested {saved.file_name} ({saved.total_pages} page(s)).",
            "drawing": saved.model_dump(),
            "initial_analysis": analysis.model_dump(),
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Upload failed: {e}")


@app.get("/api/project/drawings/analyze")
def analyze_specific_drawing(
    filename: str = Query(...),
    page: int = Query(1, ge=1),
    scale: str = Query("1:100"),
    project_id: int = Query(1, ge=1),
):
    """Analyze and extract dimensions for a specific drawing file and page."""
    _load_project_inputs(project_id)
    drawing_engine = DrawingEngine(db_engine=db_engine, project_id=project_id)
    try:
        return drawing_engine.analyze_drawing(filename, page, scale)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/project/drawings/render/{page_num}")
def render_drawing_page_legacy(page_num: int, project_id: int = Query(1, ge=1)):
    """Render page for first registered project drawing."""
    _load_project_inputs(project_id)
    drawing_engine = DrawingEngine(db_engine=db_engine, project_id=project_id)
    drawings = drawing_engine.list_drawings()
    if not drawings:
        raise HTTPException(status_code=404, detail=f"No drawings registered for project_id={project_id}.")
    try:
        img_path = drawing_engine.render_page_to_image(drawings[0]["file_name"], page_num)
        return FileResponse(img_path, media_type="image/png")
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/project/drawings/render-file")
def render_drawing_file_page(
    filename: str = Query(...),
    page: int = Query(1, ge=1),
    project_id: int = Query(1, ge=1),
):
    """Render any validated drawing file and page as PNG."""
    _load_project_inputs(project_id)
    drawing_engine = DrawingEngine(db_engine=db_engine, project_id=project_id)
    try:
        img_path = drawing_engine.render_page_to_image(filename, page)
        return FileResponse(img_path, media_type="image/png")
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


class CustomAnnotationPayload(BaseModel):
    filename: str
    page: int = Field(..., ge=1)
    annotation_id: str = Field(..., min_length=1)
    element_category: str = Field(..., min_length=1)
    element_name: str = Field(..., min_length=1)
    dimension_string: str = Field(..., min_length=1)
    extracted_value: float = Field(..., ge=0)
    unit: str = Field(..., min_length=1)
    measurement_method: str = "User manual verification"
    confidence_score: float = Field(1.0, ge=0.0, le=1.0)
    verification_status: str = "USER_ENTERED"
    rag_status: str = "GREEN"
    notes: str = ""
    polygon_coords: List[List[float]] = []


@app.post("/api/project/drawings/annotation")
def save_measurement_annotation(
    payload: CustomAnnotationPayload,
    project_id: int = Query(1, ge=1),
):
    """Persist user-corrected or custom-measured room/dimension annotation in the database."""
    _load_project_inputs(project_id)
    drawing_engine = DrawingEngine(db_engine=db_engine, project_id=project_id)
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
        polygon_coords=payload.polygon_coords,
    )
    try:
        updated = drawing_engine.add_or_update_annotation(payload.filename, payload.page, anno)
        return {"status": "SUCCESS", "annotations": [a.model_dump() for a in updated]}
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


class SyncTakeoffPayload(BaseModel):
    gross_floor_area_m2: float = Field(..., gt=0)
    external_wall_length_m: Optional[float] = Field(None, gt=0)
    filename: Optional[str] = None
    notes: Optional[str] = None


@app.post("/api/project/drawings/sync")
def sync_takeoff_to_project(
    payload: SyncTakeoffPayload,
    project_id: int = Query(1, ge=1),
):
    """Sync extracted/verified GFA to persisted project parameters, recalculate BOQ, and record DB snapshot."""
    inputs = _load_project_inputs(project_id)
    prev_gfa = inputs.gross_floor_area_m2 if inputs.gross_floor_area_m2 > 0 else payload.gross_floor_area_m2
    cost_per_m2 = inputs.construction_cost_ghs / prev_gfa if prev_gfa > 0 else 0.0
    inputs.gross_floor_area_m2 = payload.gross_floor_area_m2
    if cost_per_m2 > 0:
        inputs.construction_cost_ghs = round(payload.gross_floor_area_m2 * cost_per_m2, 2)

    db_engine.update_project_parameters(
        project_id,
        {
            "gross_floor_area_m2": inputs.gross_floor_area_m2,
            "construction_cost_ghs": inputs.construction_cost_ghs,
        },
    )

    qs = _build_qs_engine(project_id, inputs)
    boq = qs.get_persisted_boq()
    if boq is None:
        boq = qs.generate_detailed_boq()
        db_engine.save_boq_items(project_id, boq["items"])
    hist = HistoryEngine(db_engine=db_engine, project_id=project_id)
    plan_label = payload.filename or "Takeoff_Sync.pdf"
    snap = hist.record_snapshot(
        plan_name=plan_label,
        gfa_m2=payload.gross_floor_area_m2,
        boq_data={**boq, "exchange_rate": inputs.exchange_rate_ghs_usd},
        notes=payload.notes or f"Synchronized takeoff from {plan_label} (GFA: {payload.gross_floor_area_m2} m²)",
    )

    return {
        "status": "SUCCESS",
        "message": f"Updated project GFA to {payload.gross_floor_area_m2} m² and recorded history revision {snap.revision_tag}.",
        "snapshot": snap.model_dump(),
        "parameters": _project_params_response(project_id, _load_project_inputs(project_id)),
    }


# -------------------------------------------------------------
# 5. GHANA MARKET PRICES & SUPPLIER REGISTRY ENDPOINTS
# -------------------------------------------------------------
@app.get("/api/project/prices")
def get_market_prices(
    project_id: int = Query(1, ge=1),
    freshness_days: int = Query(30, ge=1, le=365),
):
    """List persisted building material and labour prices with freshness flags."""
    _load_project_inputs(project_id)
    pe = MarketPriceEngine(db_engine=db_engine, project_id=project_id, freshness_days=freshness_days)
    return {
        "prices": pe.list_all_prices(),
        "historical_trends": pe.get_historical_trends(),
    }


class PriceUpdatePayload(BaseModel):
    item_code: str = Field(..., min_length=1)
    selected_procurement_price: float = Field(..., gt=0)
    supplier: Optional[str] = None
    verification_status: Optional[str] = None
    price_date: Optional[str] = None
    source_url_or_ref: Optional[str] = None


@app.post("/api/project/prices/update")
def update_market_price(
    payload: PriceUpdatePayload,
    project_id: int = Query(1, ge=1),
):
    """Persist procurement price update for a material item in the database."""
    _load_project_inputs(project_id)
    pe = MarketPriceEngine(db_engine=db_engine, project_id=project_id)
    try:
        updated = pe.update_price(
            payload.item_code,
            payload.model_dump(exclude_unset=True),
        )
        return {"status": "SUCCESS", "updated_record": updated.model_dump()}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# -------------------------------------------------------------
# 6. CONSTRUCTION SCHEDULING & EVM ENDPOINTS
# -------------------------------------------------------------
@app.get("/api/project/schedule")
def get_construction_schedule(project_id: int = Query(1, ge=1)):
    """Return persisted WBS tasks, milestones, EVM performance and delay impact."""
    inputs = _load_project_inputs(project_id)
    sch = SchedulingEngine(
        exchange_rate=inputs.exchange_rate_ghs_usd,
        annual_interest_rate=inputs.annual_borrowing_rate,
        total_budget_ghs=inputs.construction_cost_ghs * (1.0 + inputs.contingency_rate) * inputs.units_count,
        debt_financing_ratio=inputs.debt_financing_ratio,
        project_name=inputs.project_name,
        db_engine=db_engine,
        project_id=project_id,
    )
    return sch.get_full_schedule()


class ScheduleTaskUpdatePayload(BaseModel):
    progress_pct: Optional[float] = Field(None, ge=0.0, le=100.0)
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    planned_value_ghs: Optional[float] = Field(None, ge=0.0)
    earned_value_ghs: Optional[float] = Field(None, ge=0.0)
    actual_cost_ghs: Optional[float] = Field(None, ge=0.0)
    contractor: Optional[str] = None
    actual_start_date: Optional[str] = None
    actual_end_date: Optional[str] = None


@app.patch("/api/project/schedule/tasks/{task_id}")
def update_schedule_task(
    task_id: str,
    payload: ScheduleTaskUpdatePayload,
    project_id: int = Query(1, ge=1),
):
    """Validate and persist an update to a schedule task and return refreshed EVM."""
    inputs = _load_project_inputs(project_id)
    sch = SchedulingEngine(
        exchange_rate=inputs.exchange_rate_ghs_usd,
        annual_interest_rate=inputs.annual_borrowing_rate,
        total_budget_ghs=inputs.construction_cost_ghs * (1.0 + inputs.contingency_rate) * inputs.units_count,
        debt_financing_ratio=inputs.debt_financing_ratio,
        project_name=inputs.project_name,
        db_engine=db_engine,
        project_id=project_id,
    )
    try:
        updated = sch.update_task(task_id, payload.model_dump(exclude_unset=True))
        return {"status": "SUCCESS", "task": updated, "schedule": sch.get_full_schedule()}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# -------------------------------------------------------------
# 7. PROCUREMENT, GRNs & INVENTORY TRACKING ENDPOINTS
# -------------------------------------------------------------
@app.get("/api/project/procurement")
def get_procurement_overview(project_id: int = Query(1, ge=1)):
    """Persisted 3-way supplier RFQs, POs, derived inventory balances, and dynamic alerts."""
    inputs = _load_project_inputs(project_id)
    proc = ProcurementEngine(exchange_rate=inputs.exchange_rate_ghs_usd, db_engine=db_engine, project_id=project_id)
    return {
        "suppliers": db_engine.list_suppliers(project_id),
        "rfqs": [r.model_dump() for r in proc.get_rfq_comparisons()],
        "purchase_orders": [p.model_dump() for p in proc.get_purchase_orders()],
        "grns": db_engine.list_grns(project_id),
        "inventory": [i.model_dump() for i in proc.get_inventory_tracking()],
        "alerts": [a.model_dump() for a in proc.get_procurement_alerts()],
        "china_sourcing": proc.get_china_sourcing_analysis(),
    }


class PurchaseOrderPayload(BaseModel):
    po_number: str = Field(..., min_length=1)
    supplier_name: str = Field(..., min_length=1)
    item_description: str = Field(..., min_length=1)
    quantity: float = Field(..., gt=0)
    unit: str = Field(..., min_length=1)
    unit_price_ghs: float = Field(..., gt=0)
    issue_date: str
    expected_delivery_date: str
    status: str = "ISSUED"
    payment_terms: str = "Payment on delivery"
    item_code: Optional[str] = None


@app.post("/api/project/procurement/po", status_code=201)
def create_or_update_purchase_order(
    payload: PurchaseOrderPayload,
    project_id: int = Query(1, ge=1),
):
    """Create or update a persisted purchase order."""
    inputs = _load_project_inputs(project_id)
    valid_statuses = {"DRAFT", "ISSUED", "PARTIALLY_DELIVERED", "FULFILLED"}
    if payload.status not in valid_statuses:
        raise HTTPException(status_code=400, detail=f"Invalid PO status. Allowed: {sorted(valid_statuses)}")

    total_ghs = round(payload.quantity * payload.unit_price_ghs, 2)
    total_usd = round(total_ghs / inputs.exchange_rate_ghs_usd, 2)
    po_data = payload.model_dump()
    po_data["total_amount_ghs"] = total_ghs
    po_data["total_amount_usd"] = total_usd
    saved = db_engine.create_or_update_purchase_order(project_id, po_data)
    return {"status": "SUCCESS", "purchase_order": saved}


class GRNPayload(BaseModel):
    grn_number: str = Field(..., min_length=1)
    po_number: Optional[str] = None
    item_code: str = Field(..., min_length=1)
    material_name: Optional[str] = None
    quantity_received: float = Field(..., gt=0)
    unit: str = Field(..., min_length=1)
    received_date: str
    qa_status: str = "PASSED"
    received_by: str = "Site Storekeeper"
    notes: str = ""
    expected_consumption: float = Field(0.0, ge=0)
    reorder_level: float = Field(0.0, ge=0)


@app.post("/api/project/procurement/grn", status_code=201)
def record_goods_received_note(
    payload: GRNPayload,
    project_id: int = Query(1, ge=1),
):
    """Record a Goods Received Note and automatically credit derived inventory."""
    _load_project_inputs(project_id)
    try:
        grn = db_engine.record_grn_receipt(project_id, payload.model_dump())
        return {"status": "SUCCESS", "grn": grn}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to record GRN: {e}")


class InventoryTransactionPayload(BaseModel):
    item_code: str = Field(..., min_length=1)
    tx_type: str
    quantity: float = Field(..., gt=0)
    reference_no: str = ""
    actor: str = "Site Storekeeper"
    notes: str = ""
    tx_date: str


@app.post("/api/project/procurement/inventory/transaction", status_code=201)
def record_inventory_transaction(
    payload: InventoryTransactionPayload,
    project_id: int = Query(1, ge=1),
):
    """Record material issue/usage or stock adjustment and return updated derived balances."""
    inputs = _load_project_inputs(project_id)
    tx_type = payload.tx_type.upper()
    if tx_type not in {"RECEIPT", "ISSUE", "ADJUSTMENT"}:
        raise HTTPException(status_code=400, detail="tx_type must be RECEIPT, ISSUE, or ADJUSTMENT.")
    try:
        data = payload.model_dump()
        data["tx_type"] = tx_type
        db_engine.record_inventory_transaction(project_id, data)
        proc = ProcurementEngine(exchange_rate=inputs.exchange_rate_ghs_usd, db_engine=db_engine, project_id=project_id)
        return {
            "status": "SUCCESS",
            "inventory": [i.model_dump() for i in proc.get_inventory_tracking()],
            "alerts": [a.model_dump() for a in proc.get_procurement_alerts()],
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# -------------------------------------------------------------
# 8. MONTE CARLO RISK SIMULATION ENDPOINTS
# -------------------------------------------------------------
class SimulationPayload(BaseModel):
    iterations: Optional[int] = Field(None, ge=500, le=200_000)
    random_seed: Optional[int] = None


@app.get("/api/project/simulate/config")
def get_monte_carlo_config(project_id: int = Query(1, ge=1)):
    """Retrieve persisted Monte Carlo risk assumptions for a project."""
    _load_project_inputs(project_id)
    return db_engine.get_monte_carlo_config(project_id)


@app.put("/api/project/simulate/config")
def save_monte_carlo_config(
    payload: MonteCarloConfig,
    project_id: int = Query(1, ge=1),
):
    """Validate and persist project Monte Carlo risk assumptions."""
    _load_project_inputs(project_id)
    saved = db_engine.save_monte_carlo_config(project_id, payload.model_dump())
    return {"status": "SUCCESS", "config": saved}


@app.post("/api/project/simulate")
def run_monte_carlo_simulation(
    payload: SimulationPayload = Body(default=SimulationPayload()),
    project_id: int = Query(1, ge=1),
):
    """Execute vectorized Monte Carlo simulation using persisted project inputs and risk config."""
    inputs = _load_project_inputs(project_id)
    cfg_dict = db_engine.get_monte_carlo_config(project_id)
    try:
        cfg = MonteCarloConfig(**cfg_dict)
        sim = MonteCarloSimulationEngine(
            iterations=payload.iterations or cfg.iterations,
            random_seed=payload.random_seed if payload.random_seed is not None else cfg.random_seed,
            config=cfg,
        )
        soft_costs = inputs.statutory_permits_ghs + inputs.professional_fees_ghs + inputs.marketing_cost_ghs
        return sim.run_simulation(
            base_construction_cost_ghs=inputs.construction_cost_ghs,
            base_contingency_ghs=inputs.construction_cost_ghs * inputs.contingency_rate,
            base_selling_price_usd=inputs.expected_selling_price_usd,
            base_exchange_rate=inputs.exchange_rate_ghs_usd,
            base_interest_rate=inputs.annual_borrowing_rate,
            base_land_cost_ghs=inputs.land_acquisition_cost_ghs,
            base_soft_costs_ghs=soft_costs,
            units_count=inputs.units_count,
            debt_financing_ratio=inputs.debt_financing_ratio,
            loan_origination_fee_rate=inputs.loan_origination_fee_rate,
            sales_commission_rate=inputs.sales_commission_rate,
            legal_and_closing_rate=inputs.legal_and_closing_rate,
            profit_tax_rate=inputs.profit_tax_rate,
            base_construction_months=inputs.construction_duration_months,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# -------------------------------------------------------------
# 9. REPORT EXPORTS (EXCEL, PDF, CSV)
# -------------------------------------------------------------
@app.get("/api/reports/download/{report_type}")
def download_project_report(
    report_type: str,
    project_id: int = Query(1, ge=1),
):
    """Download executive Excel (.xlsx), PDF (.pdf) or BOQ (.csv)."""
    inputs = _load_project_inputs(project_id)
    fin = FinancialEngine(inputs).compute_all()
    qs = _build_qs_engine(project_id, inputs)
    boq = qs.get_persisted_boq()
    if boq is None:
        loc_profile = qs.location_engine.get_location_factors(inputs.region_id, inputs.mmda_id)
        boq = qs._summarize_boq_items([], loc_profile)
    sch = SchedulingEngine(
        exchange_rate=inputs.exchange_rate_ghs_usd,
        annual_interest_rate=inputs.annual_borrowing_rate,
        total_budget_ghs=inputs.construction_cost_ghs * (1.0 + inputs.contingency_rate) * inputs.units_count,
        debt_financing_ratio=inputs.debt_financing_ratio,
        project_name=inputs.project_name,
        db_engine=db_engine,
        project_id=project_id,
    ).get_full_schedule()
    proc = ProcurementEngine(exchange_rate=inputs.exchange_rate_ghs_usd, db_engine=db_engine, project_id=project_id)
    proc_dict = {
        "rfqs": [r.model_dump() for r in proc.get_rfq_comparisons()],
        "pos": [p.model_dump() for p in proc.get_purchase_orders()],
    }
    cfg = MonteCarloConfig(**db_engine.get_monte_carlo_config(project_id))
    sim = MonteCarloSimulationEngine(config=cfg).run_simulation(
        base_construction_cost_ghs=inputs.construction_cost_ghs,
        base_contingency_ghs=inputs.construction_cost_ghs * inputs.contingency_rate,
        base_selling_price_usd=inputs.expected_selling_price_usd,
        base_exchange_rate=inputs.exchange_rate_ghs_usd,
        base_interest_rate=inputs.annual_borrowing_rate,
        base_land_cost_ghs=inputs.land_acquisition_cost_ghs or 0.0,
        units_count=inputs.units_count,
        debt_financing_ratio=inputs.debt_financing_ratio,
        loan_origination_fee_rate=inputs.loan_origination_fee_rate,
        sales_commission_rate=inputs.sales_commission_rate,
        legal_and_closing_rate=inputs.legal_and_closing_rate,
        profit_tax_rate=inputs.profit_tax_rate,
        base_construction_months=inputs.construction_duration_months,
    )

    slug = "".join(c if c.isalnum() else "_" for c in inputs.project_name).strip("_") or f"Project_{project_id}"
    rt = report_type.lower()
    if rt in ("excel", "xlsx"):
        path = reporting_engine.generate_excel_workbook(fin, boq, sch, proc_dict, sim)
        return FileResponse(path, filename=f"{slug}_Master_Model.xlsx", media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    if rt == "pdf":
        path = reporting_engine.generate_pdf_report(fin, boq, sch, sim)
        return FileResponse(path, filename=f"{slug}_Executive_Report.pdf", media_type="application/pdf")
    if rt == "csv":
        path = reporting_engine.generate_boq_csv(boq)
        return FileResponse(path, filename=f"{slug}_BOQ.csv", media_type="text/csv")
    raise HTTPException(status_code=400, detail="Invalid report type. Supported: excel, pdf, csv.")


# -------------------------------------------------------------
# 10. PLAN & BOQ REVISION HISTORY & AUDIT TRAIL ENDPOINTS
# -------------------------------------------------------------
@app.get("/api/project/history")
def get_plan_boq_history(project_id: int = Query(1, ge=1)):
    """Return chronological audit trail of plan revisions from relational database."""
    _load_project_inputs(project_id)
    hist = HistoryEngine(db_engine=db_engine, project_id=project_id)
    snapshots = hist.list_snapshots()
    return {
        "snapshots": snapshots,
        "total_revisions": len(snapshots),
    }


@app.get("/api/project/history/compare")
def compare_plan_revisions(
    rev_a: str = Query(..., description="Revision ID or tag for baseline A"),
    rev_b: str = Query(..., description="Revision ID or tag for comparison B"),
    project_id: int = Query(1, ge=1),
):
    """Side-by-side variance analysis between two revisions."""
    _load_project_inputs(project_id)
    try:
        return HistoryEngine(db_engine=db_engine, project_id=project_id).compare_revisions(rev_a, rev_b)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


class SnapshotManualPayload(BaseModel):
    plan_name: Optional[str] = None
    revision_tag: Optional[str] = None
    notes: Optional[str] = "Manual revision snapshot"


@app.post("/api/project/history/snapshot")
def create_history_snapshot(
    payload: SnapshotManualPayload,
    project_id: int = Query(1, ge=1),
):
    """Capture current plan parameters and BOQ as a persisted historical snapshot."""
    inputs = _load_project_inputs(project_id)
    qs = _build_qs_engine(project_id, inputs)
    boq = qs.get_persisted_boq()
    if boq is None:
        loc_profile = qs.location_engine.get_location_factors(inputs.region_id, inputs.mmda_id)
        boq = qs._summarize_boq_items([], loc_profile)
    drawings = db_engine.list_drawing_files(project_id)
    fallback_plan_name = drawings[0]["file_name"] if drawings else f"{inputs.project_name} Baseline Plan"
    hist = HistoryEngine(db_engine=db_engine, project_id=project_id)
    snap = hist.record_snapshot(
        plan_name=payload.plan_name or fallback_plan_name,
        gfa_m2=inputs.gross_floor_area_m2,
        boq_data={**boq, "exchange_rate": inputs.exchange_rate_ghs_usd},
        revision_tag=payload.revision_tag,
        notes=payload.notes or "Manual snapshot capture",
    )
    return {"status": "SUCCESS", "snapshot": snap.model_dump()}


@app.post("/api/project/history/activate/{revision_id}")
def activate_history_revision(
    revision_id: str,
    project_id: int = Query(1, ge=1),
):
    """Activate a historical plan and BOQ revision as the active project baseline."""
    inputs = _load_project_inputs(project_id)
    hist = HistoryEngine(db_engine=db_engine, project_id=project_id)
    target = hist.set_active_baseline(revision_id)
    if not target:
        raise HTTPException(status_code=404, detail=f"Revision {revision_id} not found.")

    updates: Dict[str, Any] = {
        "gross_floor_area_m2": target.gross_floor_area_m2,
        "construction_cost_ghs": target.essential_direct_cost_ghs or inputs.construction_cost_ghs,
    }
    if target.exchange_rate and target.exchange_rate > 0:
        updates["exchange_rate_ghs_usd"] = target.exchange_rate

    db_engine.update_project_parameters(project_id, updates)
    return {
        "status": "SUCCESS",
        "message": f"Activated revision {target.revision_tag} ({target.plan_name}) as active project baseline.",
        "active_snapshot": target.model_dump(),
        "parameters": _project_params_response(project_id, _load_project_inputs(project_id)),
    }


# -------------------------------------------------------------
# 11. PROTECTED DATABASE OPERATIONS ENDPOINTS
# -------------------------------------------------------------
class MySQLConnectionPayload(BaseModel):
    mysql_url: Optional[str] = None
    host: Optional[str] = None
    port: int = Field(3306, ge=1, le=65535)
    user: Optional[str] = None
    password: Optional[str] = None
    database: Optional[str] = None
    create_database: bool = False
    auto_seed: bool = False
    migrate_from_sqlite: bool = False


class SQLiteConnectionPayload(BaseModel):
    db_path: Optional[str] = None
    auto_seed: bool = False


def _resolve_mysql_payload(payload: MySQLConnectionPayload) -> Dict[str, Any]:
    if payload.mysql_url:
        return parse_mysql_url(payload.mysql_url.strip())
    return {
        "host": payload.host or os.environ.get("MYSQL_HOST", "127.0.0.1"),
        "port": payload.port or int(os.environ.get("MYSQL_PORT", "3306")),
        "user": payload.user or os.environ.get("MYSQL_USER", "root"),
        "password": payload.password if payload.password is not None else os.environ.get("MYSQL_PASSWORD", ""),
        "database": payload.database or os.environ.get("MYSQL_DATABASE", "apataiq"),
    }


def _ensure_runtime_db_switch_allowed():
    if _is_production() or os.environ.get("APATAIQ_ALLOW_RUNTIME_DB_SWITCH", "false").strip().lower() != "true":
        raise HTTPException(
            status_code=403,
            detail="Runtime database backend switching is disabled. Configure DB_BACKEND/MYSQL_* via environment variables.",
        )


@app.get("/api/database/status", dependencies=[Depends(_require_database_admin)])
def get_database_status():
    """Return database engine status, schema tables, and row counts (no filesystem paths)."""
    return db_engine.get_database_status(include_paths=False)


@app.get("/api/database/config", dependencies=[Depends(_require_database_admin)])
def get_database_config():
    """Return current database backend and non-sensitive settings."""
    return db_engine.get_connection_config(include_paths=False)


@app.post("/api/database/mysql/test", dependencies=[Depends(_require_database_admin)])
def test_mysql_connection(payload: MySQLConnectionPayload = Body(default=MySQLConnectionPayload())):
    """Test connectivity to a MySQL server without switching the active backend."""
    _ensure_runtime_db_switch_allowed()
    try:
        cfg = _resolve_mysql_payload(payload)
        result = DatabaseEngine.test_mysql_connection(cfg)
        return {"status": "SUCCESS", **result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        raise HTTPException(status_code=400, detail="MySQL connection test failed. Check host, port, credentials, and network access.")


@app.post("/api/database/mysql/connect", dependencies=[Depends(_require_database_admin)])
def connect_mysql_database(payload: MySQLConnectionPayload):
    """Connect the active backend to MySQL (only when runtime DB switching is explicitly enabled)."""
    _ensure_runtime_db_switch_allowed()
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
            migrated = db_engine.migrate_from_sqlite(source_db_path=previous_sqlite_path, overwrite=False)
            status = db_engine.get_database_status(include_paths=False)
        return {
            "status": "SUCCESS",
            "message": f"Connected to MySQL database '{cfg['database']}'.",
            "migrated_rows": migrated,
            "database": status,
            "config": db_engine.get_connection_config(include_paths=False),
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except Exception:
        raise HTTPException(status_code=400, detail="Failed to connect to MySQL. Check credentials and server status.")


@app.post("/api/database/sqlite/connect", dependencies=[Depends(_require_database_admin)])
def connect_sqlite_database(payload: SQLiteConnectionPayload = Body(default=SQLiteConnectionPayload())):
    """Switch active backend to SQLite (only when runtime DB switching is explicitly enabled)."""
    _ensure_runtime_db_switch_allowed()
    try:
        status = db_engine.connect_sqlite(db_path=payload.db_path, auto_seed=payload.auto_seed)
        return {
            "status": "SUCCESS",
            "message": "Connected to SQLite database.",
            "database": status,
            "config": db_engine.get_connection_config(include_paths=False),
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to connect to SQLite: {e}")


@app.post("/api/database/migrate", dependencies=[Depends(_require_database_admin)])
def migrate_sqlite_to_active_database(
    source_db_path: Optional[str] = Body(None, embed=True),
    overwrite: bool = Body(False, embed=True),
):
    """Migrate records from SQLite into the active MySQL database."""
    _ensure_runtime_db_switch_allowed()
    if db_engine.backend != "mysql":
        raise HTTPException(status_code=400, detail="Active backend is not MySQL.")
    try:
        counts = db_engine.migrate_from_sqlite(source_db_path=source_db_path, overwrite=overwrite)
        return {
            "status": "SUCCESS",
            "message": "SQLite data migrated to MySQL successfully.",
            "migrated_rows": counts,
            "database": db_engine.get_database_status(include_paths=False),
        }
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Migration failed: {e}")


@app.get("/api/database/table/{table_name}", dependencies=[Depends(_require_database_admin)])
def get_database_table_rows(
    table_name: str,
    project_id: Optional[int] = Query(None, ge=1),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    """Query records from an allowed database table (admin-protected, project-filterable)."""
    allowed_tables = set(DatabaseEngine.TABLES)
    if table_name not in allowed_tables:
        raise HTTPException(status_code=400, detail=f"Table '{table_name}' not accessible.")

    project_scoped_tables = {
        "project_parameters", "boq_items", "boq_revisions", "plan_revisions",
        "market_prices", "market_price_history", "suppliers", "procurement_rfqs",
        "purchase_orders", "goods_received_notes", "inventory_items",
        "inventory_transactions", "schedule_tasks", "schedule_milestones",
        "drawing_files", "drawing_annotations", "monte_carlo_configs", "audit_logs",
    }

    ph = db_engine.placeholder
    with db_engine.get_connection() as conn:
        cursor = conn.cursor()
        if project_id is not None and table_name in project_scoped_tables:
            cursor.execute(
                f"SELECT * FROM {table_name} WHERE project_id = {ph} LIMIT {ph} OFFSET {ph};",
                (project_id, limit, offset),
            )
            rows = [dict(r) for r in cursor.fetchall()]
            cursor.execute(f"SELECT COUNT(*) AS total FROM {table_name} WHERE project_id = {ph};", (project_id,))
        elif project_id is not None and table_name == "projects":
            cursor.execute(
                f"SELECT * FROM projects WHERE id = {ph} LIMIT {ph} OFFSET {ph};",
                (project_id, limit, offset),
            )
            rows = [dict(r) for r in cursor.fetchall()]
            cursor.execute(f"SELECT COUNT(*) AS total FROM projects WHERE id = {ph};", (project_id,))
        else:
            cursor.execute(f"SELECT * FROM {table_name} LIMIT {ph} OFFSET {ph};", (limit, offset))
            rows = [dict(r) for r in cursor.fetchall()]
            cursor.execute(f"SELECT COUNT(*) AS total FROM {table_name};")
        total = int(cursor.fetchone()["total"])
        return {"table": table_name, "total_records": total, "limit": limit, "offset": offset, "records": rows}


@app.post("/api/database/seed", dependencies=[Depends(_require_database_admin)])
def seed_demo_database(project_id: int = Query(1, ge=1)):
    """Idempotently seed demo data only in non-production environments (never deletes existing data)."""
    if _is_production():
        raise HTTPException(status_code=403, detail="Demo seeding via HTTP is disabled in production.")
    counts = db_engine.seed_demo_data(project_id=project_id)
    return {"status": "SUCCESS", "seeded": counts, "database": db_engine.get_database_status(include_paths=False)}


@app.post("/api/database/backup", dependencies=[Depends(_require_database_admin)])
def backup_database():
    """Create a database backup snapshot without exposing server filesystem paths."""
    dest = db_engine.backup_database()
    return {"status": "SUCCESS", "message": f"Backup created successfully: {os.path.basename(dest)}", "backup_filename": os.path.basename(dest)}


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
