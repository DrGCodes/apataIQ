"""
Comprehensive Automated Test Suite for ApataIQ
Augustus Frimpong Residential Development — Greater Accra, Ghana

Tests all Acceptance Criteria:
1. Financial valuation formulas (TDC, Gross/Net Profit, ROI, ROE, IRR)
2. Debt structures (A through G: Full upfront, Progressive, Equity-First, Capitalized)
3. Zero-debt and 100% debt boundary conditions
4. 6-month vs 12-month borrowing durations and post-construction holding periods
5. Dual-currency GHS / USD conversions
6. BOQ reconciliation and 10% contingency isolation
7. Missing input detection (prevents treating missing values as confirmed zero)
8. Architectural drawing takeoff extraction and RAG classifications
9. Monte Carlo 10,000 iteration simulation
10. Report generation (Excel, PDF, CSV)
"""

import os
import sys

# Ensure backend directory is in python search path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import pytest
from app.services.financial_engine import ProjectFinancialInputs, FinancialEngine, calculate_irr_npv
from app.services.qs_engine import QuantitySurveyingEngine
from app.services.market_price_engine import MarketPriceEngine
from app.services.drawing_engine import DrawingEngine, MeasurementAnnotation
from app.services.scheduling_engine import SchedulingEngine
from app.services.procurement_engine import ProcurementEngine
from app.services.monte_carlo_engine import MonteCarloSimulationEngine
from app.services.reporting_engine import ReportingEngine
from app.services.history_engine import HistoryEngine
from app.services.location_engine import LocationEngine
from app.services.database import DatabaseEngine, parse_mysql_url


# -------------------------------------------------------------
# 1. FINANCIAL ENGINE TESTS
# -------------------------------------------------------------
def test_financial_base_calculation():
    inputs = ProjectFinancialInputs(
        construction_cost_ghs=1_345_200.0,
        contingency_rate=0.10,
        expected_selling_price_usd=230_000.0,
        exchange_rate_ghs_usd=16.00,
        annual_borrowing_rate=0.25,
        financing_structure="B"
    )
    engine = FinancialEngine(inputs)
    res = engine.compute_all()

    # Reconciled construction budget = 1,345,200 * 1.10 = 1,479,720 GHS
    assert res["costs"]["direct_construction_cost_ghs"] == 1_345_200.0
    assert res["costs"]["contingency_ghs"] == 134_520.0
    assert res["costs"]["total_construction_budget_ghs"] == 1_479_720.0

    # Selling price = $230,000 * 16.00 = 3,680,000 GHS
    assert res["revenue_profitability"]["total_selling_price_ghs"] == 3_680_000.0
    assert res["revenue_profitability"]["total_selling_price_usd"] == 230_000.0

    # Total Development Cost must be strictly positive and lower than sales price
    tdc = res["costs"]["total_development_cost_ghs"]
    assert tdc > 1_500_000.0
    assert tdc < 3_680_000.0

    # Net profit & ROI
    net_profit_ghs = res["revenue_profitability"]["net_development_profit_ghs"]
    roi = res["revenue_profitability"]["roi"]
    roe = res["revenue_profitability"]["roe"]
    assert net_profit_ghs > 0
    assert roi > 0.30  # Should qualify as GREEN (ROI >= 30%)
    assert res["recommendation"]["classification"] == "GREEN"


def test_zero_debt_and_full_debt_scenarios():
    # Zero Debt Scenario (100% Equity)
    inputs_zero_debt = ProjectFinancialInputs(
        debt_financing_ratio=0.0,
        loan_amount_ghs=0.0,
        equity_contribution_ghs=2_000_000.0
    )
    res_zero = FinancialEngine(inputs_zero_debt).compute_all()
    assert res_zero["financing"]["loan_principal_ghs"] == 0.0
    assert res_zero["financing"]["total_interest_ghs"] == 0.0
    assert res_zero["costs"]["total_financing_cost_ghs"] == 0.0

    # Full Debt Scenario (100% Debt)
    inputs_full_debt = ProjectFinancialInputs(
        debt_financing_ratio=1.0,
        equity_contribution_ghs=0.0
    )
    res_full = FinancialEngine(inputs_full_debt).compute_all()
    assert res_full["financing"]["equity_required_ghs"] == 0.0
    assert res_full["financing"]["total_interest_ghs"] > 0.0


def test_borrowing_durations_and_holding_periods():
    # 6-Month Construction vs 12-Month Construction
    inputs_6mo = ProjectFinancialInputs(construction_duration_months=6, holding_period_months=0)
    inputs_12mo = ProjectFinancialInputs(construction_duration_months=12, holding_period_months=0)
    
    res_6mo = FinancialEngine(inputs_6mo).compute_all()
    res_12mo = FinancialEngine(inputs_12mo).compute_all()

    # Longer duration should incur higher financing carrying interest
    interest_6mo = res_6mo["financing"]["total_interest_ghs"]
    interest_12mo = res_12mo["financing"]["total_interest_ghs"]
    assert interest_12mo > interest_6mo


def test_financing_structures_a_b_c_e():
    inputs_b = ProjectFinancialInputs(financing_structure="B")  # Progressive
    inputs_a = ProjectFinancialInputs(financing_structure="A")  # Full Upfront
    inputs_c = ProjectFinancialInputs(financing_structure="C")  # Equity-First
    inputs_e = ProjectFinancialInputs(financing_structure="E")  # Capitalized

    int_b = FinancialEngine(inputs_b).compute_all()["financing"]["total_interest_ghs"]
    int_a = FinancialEngine(inputs_a).compute_all()["financing"]["total_interest_ghs"]
    int_c = FinancialEngine(inputs_c).compute_all()["financing"]["total_interest_ghs"]
    int_e = FinancialEngine(inputs_e).compute_all()["financing"]["total_interest_ghs"]

    # Structure A (all cash disbursed Day 1) must accrue significantly more interest than Structure B (progressive S-curve)
    assert int_a > int_b
    # Structure C (equity spent first) minimizes outstanding loan balance early, so it has lower interest than Structure B
    assert int_c <= int_b
    # Structure E compounds interest into balance, so it incurs more than Structure B
    assert int_e >= int_b


def test_missing_inputs_warning_flag():
    # Unverified land cost and equity contribution should be flagged as warnings, not treated as confirmed zero
    inputs = ProjectFinancialInputs(
        land_acquisition_cost_ghs=None,
        equity_contribution_ghs=None,
        loan_amount_ghs=None
    )
    res = FinancialEngine(inputs).compute_all()
    assert len(res["flags"]) >= 1
    flag_fields = [f["field"] for f in res["flags"]]
    assert "land_acquisition_cost_ghs" in flag_fields


# -------------------------------------------------------------
# 2. QUANTITY SURVEYING & BOQ RECONCILIATION TESTS
# -------------------------------------------------------------
def test_boq_sections_and_reconciliation():
    qs = QuantitySurveyingEngine(exchange_rate=16.00, units_count=1)
    res = qs.generate_detailed_boq()

    # Must contain sections A through K
    phases = set(it["phase"] for it in res["items"])
    assert any("Preliminaries" in p for p in phases)
    assert any("Earthworks" in p for p in phases)
    assert any("Substructure" in p for p in phases)
    assert any("Superstructure" in p for p in phases)
    assert any("Roofing" in p for p in phases)
    assert any("Finishes" in p for p in phases)
    assert any("Doors and Windows" in p for p in phases)
    assert any("Mechanical" in p for p in phases)
    assert any("Interior Fittings" in p for p in phases)
    assert any("External Works" in p for p in phases)
    assert any("Optional" in p for p in phases)

    # 10% Contingency Check
    essential_base = res["essential_total_ghs"]
    contingency = res["contingency_10pct_ghs"]
    grand_total = res["grand_total_essential_ghs"]
    assert round(essential_base * 0.10, 2) == contingency
    assert round(essential_base + contingency, 2) == grand_total

    # Automated Reconciliation Variance Must be 0.00
    assert res["reconciliation"]["reconciliation_variance_ghs"] == 0.0
    assert res["reconciliation"]["executive_budget_match"] is True


def test_china_sourcing_and_specification_options():
    # 1. China Sourcing Cost Reduction Check
    qs_local = QuantitySurveyingEngine(china_sourcing_enabled=False)
    boq_local = qs_local.generate_detailed_boq()
    
    qs_china = QuantitySurveyingEngine(china_sourcing_enabled=True)
    boq_china = qs_china.generate_detailed_boq()
    
    # China sourcing should save over GHS 100,000 on finishes & fittings
    savings_ghs = boq_local["essential_total_ghs"] - boq_china["essential_total_ghs"]
    assert savings_ghs > 100_000.0
    assert boq_china["contingency_10pct_ghs"] < boq_local["contingency_10pct_ghs"]
    assert boq_china["reconciliation"]["reconciliation_variance_ghs"] == 0.0

    # 2. Painting Specification Options Check
    qs_paint_eco = QuantitySurveyingEngine(painting_specification="ECONOMY").generate_detailed_boq()
    qs_paint_mid = QuantitySurveyingEngine(painting_specification="UPPER_MIDRANGE").generate_detailed_boq()
    qs_paint_prem = QuantitySurveyingEngine(painting_specification="PREMIUM_TEXTURED").generate_detailed_boq()

    assert qs_paint_eco["essential_total_ghs"] < qs_paint_mid["essential_total_ghs"] < qs_paint_prem["essential_total_ghs"]

    # 3. Utilities Specification Options Check
    qs_util_eco = QuantitySurveyingEngine(utilities_specification="BIODIGESTER_ECO").generate_detailed_boq()
    qs_util_std = QuantitySurveyingEngine(utilities_specification="STANDARD").generate_detailed_boq()
    qs_util_self = QuantitySurveyingEngine(utilities_specification="SELF_SUFFICIENT").generate_detailed_boq()

    assert qs_util_eco["essential_total_ghs"] < qs_util_std["essential_total_ghs"] < qs_util_self["essential_total_ghs"]

    # 4. Procurement China Sourcing Analysis
    proc = ProcurementEngine(exchange_rate=16.0)
    china_analysis = proc.get_china_sourcing_analysis()
    assert len(china_analysis["packages"]) == 5
    assert china_analysis["summary"]["net_procurement_savings_ghs"] > 100_000.0
    assert 30.0 <= china_analysis["summary"]["average_savings_percentage"] <= 40.0


# -------------------------------------------------------------
# 3. DRAWING INGESTION & TAKEOFF TESTS
# -------------------------------------------------------------
def test_drawing_extraction_dimensions():
    d_engine = DrawingEngine()
    extraction = d_engine.analyze_architectural_plans()

    assert extraction.gross_floor_area_m2 >= 240.0
    assert extraction.ground_floor_area_m2 >= 120.0
    assert extraction.first_floor_area_m2 >= 120.0
    assert extraction.wall_thickness_mm == 150.0

    # RAG Status Classifications
    rag_statuses = set(m.rag_status for m in extraction.measurements)
    assert "GREEN" in rag_statuses
    assert "AMBER" in rag_statuses
    assert "RED" in rag_statuses


# -------------------------------------------------------------
# 4. MONTE CARLO SIMULATION TESTS
# -------------------------------------------------------------
def test_monte_carlo_10k_iterations():
    sim = MonteCarloSimulationEngine(iterations=10_000, random_seed=123)
    res = sim.run_simulation()

    assert res["iterations"] == 10_000
    assert res["probabilities"]["probability_of_financial_loss"] >= 0.0
    assert res["probabilities"]["probability_of_achieving_20pct_roi"] > 80.0

    # Percentiles: P10 < P50 < P90
    p10 = res["cost_percentiles"]["p10_development_cost_usd"]
    p50 = res["cost_percentiles"]["p50_development_cost_usd"]
    p90 = res["cost_percentiles"]["p90_development_cost_usd"]
    assert p10 < p50 < p90


# -------------------------------------------------------------
# 5. REPORT GENERATION TESTS
# -------------------------------------------------------------
def test_export_engines():
    fin = FinancialEngine(ProjectFinancialInputs()).compute_all()
    boq = QuantitySurveyingEngine().generate_detailed_boq()
    sch = SchedulingEngine().get_full_schedule()
    proc = ProcurementEngine()
    proc_dict = {"rfqs": [r.model_dump() for r in proc.get_rfq_comparisons()], "pos": [p.model_dump() for p in proc.get_purchase_orders()]}
    mc = MonteCarloSimulationEngine(iterations=1000).run_simulation()

    rep = ReportingEngine()
    xlsx_path = rep.generate_excel_workbook(fin, boq, sch, proc_dict, mc)
    pdf_path = rep.generate_pdf_report(fin, boq, sch, mc)
    csv_path = rep.generate_boq_csv(boq)

    assert os.path.exists(xlsx_path) and os.path.getsize(xlsx_path) > 5000
    assert os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 3000
    assert os.path.exists(csv_path) and os.path.getsize(csv_path) > 1000


# -------------------------------------------------------------
# 6. PLAN & BOQ REVISION HISTORY TESTS
# -------------------------------------------------------------
def test_plan_boq_history():
    test_json = "backend/data/test_history_suite.json"
    if os.path.exists(test_json):
        os.remove(test_json)

    try:
        engine = HistoryEngine(data_file=test_json)
        snaps = engine.list_snapshots()
        assert len(snaps) >= 2
        assert snaps[0]["revision_tag"] == "REV-01"
        assert snaps[0]["is_active_baseline"] is True
        assert snaps[1]["revision_tag"] == "REV-02"

        # Record a new revision
        sample_boq = {
            "essential_total_ghs": 1_600_000.0,
            "contingency_10pct_ghs": 160_000.0,
            "grand_total_essential_ghs": 1_760_000.0,
            "exchange_rate": 16.0,
            "external_wall_length_m": 58.0,
            "phase_subtotals_ghs": {
                "A. Preliminaries": 85000.0,
                "B. Earthworks": 20000.0,
                "C. Substructure": 145000.0,
                "D. Superstructure": 285000.0,
                "E. Roofing": 60000.0,
                "F. Architectural Finishes": 290000.0,
                "G. Doors and Windows": 115000.0,
                "H. Mechanical and Electrical Services": 220000.0,
                "I. Interior Fittings": 100000.0,
                "J. External Works": 330000.0,
                "K. Optional Enhancements": 130000.0
            },
            "phase_subtotals_usd": {
                "A. Preliminaries": 5312.5
            },
            "items": [{"item_number": "1"}]
        }
        new_snap = engine.record_snapshot(
            plan_name="Augustus_Client_Variation_A.pdf",
            gfa_m2=265.0,
            boq_data=sample_boq,
            revision_tag="REV-03",
            notes="Client extended master bedroom suite and outdoor terrace"
        )

        assert new_snap.revision_tag == "REV-03"
        assert new_snap.gross_floor_area_m2 == 265.0
        assert new_snap.grand_total_budget_ghs == 1_760_000.0
        assert new_snap.is_active_baseline is True
        # Verify previous active was unset
        assert engine.get_snapshot("REV-01").is_active_baseline is False

        # Compare REV-01 and REV-03
        comp = engine.compare_revisions("REV-01", "REV-03")
        c_stats = comp["comparison"]
        assert c_stats["gfa_diff_m2"] == round(265.0 - 245.8, 2)
        assert c_stats["budget_diff_ghs"] > 0
        assert len(c_stats["phase_variances"]) >= 11

        # Test switching baseline back to REV-01
        activated = engine.set_active_baseline("REV-01")
        assert activated is not None
        assert activated.revision_tag == "REV-01"
        assert activated.is_active_baseline is True
        assert engine.get_snapshot("REV-03").is_active_baseline is False

    finally:
        if os.path.exists(test_json):
            os.remove(test_json)


def test_location_regional_cost_indices():
    """Verify Ghana 16-region and MMDA price index modeling, strict validation, and BOQ impact."""
    loc_engine = LocationEngine()

    # 1. Verify 16 regions are registered
    regions = loc_engine.list_regions()
    assert len(regions) == 16
    region_codes = {r["region_id"] for r in regions}
    assert "GAR" in region_codes and "ASH" in region_codes and "UEA" in region_codes and "NOR" in region_codes

    # 2. Baseline check: Greater Accra (AMA)
    gar_factors = loc_engine.get_location_factors("GAR", "AMA")
    assert gar_factors["material_cost_multiplier"] == 1.000
    assert gar_factors["labour_wage_multiplier"] == 1.000
    assert gar_factors["composite_location_factor"] == 1.000
    assert gar_factors["statutory_permit_fee_ghs"] == 45_000.0
    assert gar_factors["verification_status"] == "BENCHMARK_ESTIMATE"

    # 3. Northern transit check: Upper East (Bolgatanga = BOMA)
    uea_factors = loc_engine.get_location_factors("UEA", "BOMA")
    assert uea_factors["material_cost_multiplier"] > 1.20
    assert uea_factors["labour_wage_multiplier"] < 1.00
    assert uea_factors["distance_from_tema_km"] > 750
    assert uea_factors["statutory_permit_fee_ghs"] < 25_000.0

    # 4. Invalid region or MMDA must raise ValueError instead of falling back silently
    with pytest.raises(ValueError, match="Unknown region_id"):
        loc_engine.get_location_factors("INVALID_REG", "AMA")
    with pytest.raises(ValueError, match="Unknown mmda_id"):
        loc_engine.get_location_factors("UEA", "BOLGA")

    # 5. Verify QS Engine respects location factors and maintains perfect reconciliation
    qs_accra = QuantitySurveyingEngine(region_id="GAR", mmda_id="AMA")
    boq_accra = qs_accra.generate_detailed_boq()

    qs_bolga = QuantitySurveyingEngine(region_id="UEA", mmda_id="BOMA")
    boq_bolga = qs_bolga.generate_detailed_boq()

    assert boq_bolga["essential_total_ghs"] > boq_accra["essential_total_ghs"]
    assert boq_bolga["reconciliation"]["reconciliation_variance_ghs"] == 0.0
    assert boq_accra["reconciliation"]["reconciliation_variance_ghs"] == 0.0


def test_database_engine_persistence_and_backup():
    """Verify non-destructive startup, explicit idempotent seeding, persistence, and backups."""
    import tempfile
    test_db_path = os.path.join(tempfile.gettempdir(), "test_apataiq.db")
    for ext in ["", "-wal", "-shm"]:
        if os.path.exists(test_db_path + ext):
            os.remove(test_db_path + ext)

    try:
        # 1. Clean startup runs migrations only — does NOT auto-create demo projects
        db = DatabaseEngine(db_path=test_db_path)
        status = db.get_database_status()
        assert status["status"] == "ONLINE"
        assert "SQLite 3" in status["engine"]
        assert db.list_projects() == []

        # 2. Explicit demo seeding is idempotent and non-destructive
        first_seed = db.seed_demo_data(1)
        assert first_seed["projects"] == 1
        assert first_seed["boq_items"] >= 30

        proj = db.get_project_inputs(1)
        assert proj["client_name"] == "Augustus Frimpong"
        assert proj["exchange_rate_ghs_usd"] == 16.00

        # 3. Update parameters and ensure re-seeding does NOT overwrite them
        db.update_project_parameters(1, {
            "expected_selling_price_usd": 245000.0,
            "china_sourcing_enabled": True,
            "region_id": "ASH",
            "region_name": "Ashanti",
        })
        second_seed = db.seed_demo_data(1)
        assert second_seed["projects"] == 0
        assert second_seed["boq_items"] == 0

        updated = db.get_project_inputs(1)
        assert updated["expected_selling_price_usd"] == 245000.0
        assert updated["china_sourcing_enabled"] is True
        assert updated["region_id"] == "ASH"

        status_after = db.get_database_status()
        counts = status_after["table_counts"]
        assert counts["projects"] == 1
        assert counts["boq_items"] >= 30
        assert counts["market_prices"] >= 20
        assert counts["procurement_rfqs"] >= 3
        assert counts["purchase_orders"] >= 3
        assert counts["schedule_tasks"] >= 10

        # 4. Reset refuses without explicit confirmation
        with pytest.raises(PermissionError):
            db.reset_test_database(confirm_disposable=False)

        # 5. Verify hot backup
        backup_dir = os.path.join(tempfile.gettempdir(), "apataiq_test_backups")
        backup_file = db.backup_database(backup_dir=backup_dir)
        assert os.path.exists(backup_file)
        assert os.path.getsize(backup_file) > 0

    finally:
        import gc
        del db
        gc.collect()
        for ext in ["", "-wal", "-shm"]:
            if os.path.exists(test_db_path + ext):
                try:
                    os.remove(test_db_path + ext)
                except OSError:
                    pass


def test_mysql_config_parsing_and_env_detection(monkeypatch):
    """Verify MySQL URL parsing, environment variable detection, and password masking."""
    parsed = parse_mysql_url("mysql+pymysql://apata_user:s3cr%40t@db.example.com:3307/apataiq_prod")
    assert parsed == {
        "host": "db.example.com",
        "port": 3307,
        "user": "apata_user",
        "password": "s3cr@t",
        "database": "apataiq_prod",
    }

    monkeypatch.setenv("MYSQL_HOST", "127.0.0.1")
    monkeypatch.setenv("MYSQL_PORT", "3308")
    monkeypatch.setenv("MYSQL_USER", "qs_admin")
    monkeypatch.setenv("MYSQL_PASSWORD", "supersecret")
    monkeypatch.setenv("MYSQL_DATABASE", "apataiq_mysql")
    monkeypatch.delenv("DB_BACKEND", raising=False)

    db = DatabaseEngine(auto_init=False)
    cfg = db.get_connection_config()
    assert cfg["backend"] == "mysql"
    assert cfg["host"] == "127.0.0.1"
    assert cfg["port"] == 3308
    assert cfg["user"] == "qs_admin"
    assert cfg["database"] == "apataiq_mysql"
    assert cfg["password_configured"] is True
    assert "supersecret" not in str(cfg)
    assert db.placeholder == "%s"

    # Explicit DB_BACKEND=sqlite overrides MYSQL_HOST
    monkeypatch.setenv("DB_BACKEND", "sqlite")
    db_sqlite = DatabaseEngine(auto_init=False)
    assert db_sqlite.backend == "sqlite"
    assert db_sqlite.placeholder == "?"


def test_mysql_api_endpoints_and_migration(monkeypatch):
    """Verify MySQL test/connect/migrate/backup API endpoints and MySQL SQL dialect generation."""
    import json
    import re
    import sqlite3
    import tempfile
    from fastapi.testclient import TestClient
    import app.main as main_mod
    import app.services.database as db_mod

    backing_db_path = os.path.join(tempfile.gettempdir(), "test_apataiq_mysql_sim.db")
    sqlite_temp_path = os.path.join(tempfile.gettempdir(), "test_apataiq_src_for_mysql.db")
    backup_dir = os.path.join(tempfile.gettempdir(), "apataiq_mysql_test_backups")
    for p in [backing_db_path, sqlite_temp_path]:
        if os.path.exists(p):
            os.remove(p)

    recorded_sql = []

    class FakeMySQLCursor:
        def __init__(self, sqlite_conn):
            self._conn = sqlite_conn
            self._rows = []

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def execute(self, sql, params=()):
            recorded_sql.append(sql)
            # Ensure no SQLite `?` placeholders leak into MySQL queries
            assert "?" not in sql, f"Unconverted '?' placeholder in MySQL SQL: {sql}"

            upper = sql.strip().upper()
            if upper.startswith("SELECT VERSION()"):
                self._rows = [{"version": "8.0.36-MySQL"}]
                return
            if upper.startswith("SHOW DATABASES LIKE"):
                self._rows = [{"Database": params[0]}]
                return
            if upper.startswith("CREATE DATABASE"):
                self._rows = []
                return
            if "INFORMATION_SCHEMA.TABLES" in upper:
                self._rows = [{"bytes": 65536}]
                return
            if "INFORMATION_SCHEMA.COLUMNS" in upper:
                cur = self._conn.cursor()
                tbl_name = params[1]
                cur.execute(f"PRAGMA table_info({tbl_name});")
                cols = [r["name"] for r in cur.fetchall()]
                if "COUNT(*)" in upper:
                    col_name = params[2]
                    self._rows = [{"cnt": 1 if col_name in cols else 0}]
                else:
                    self._rows = [{"COLUMN_NAME": c} for c in cols]
                return
            if "INFORMATION_SCHEMA.STATISTICS" in upper:
                cur = self._conn.cursor()
                tbl_name = params[1]
                idx_name = params[2]
                cur.execute(f"PRAGMA index_list({tbl_name});")
                idxs = [r["name"] for r in cur.fetchall()]
                self._rows = [{"cnt": 1 if idx_name in idxs else 0}]
                return

            # Translate MySQL DDL/upsert syntax to SQLite for in-memory verification
            adapted = sql.replace("%s", "?")
            adapted = re.sub(r"\bINT AUTO_INCREMENT PRIMARY KEY\b", "INTEGER PRIMARY KEY AUTOINCREMENT", adapted, flags=re.IGNORECASE)
            adapted = re.sub(r"\bINT PRIMARY KEY\b", "INTEGER PRIMARY KEY", adapted, flags=re.IGNORECASE)
            adapted = re.sub(r"\bENGINE=InnoDB[^;]*", "", adapted, flags=re.IGNORECASE)
            adapted = re.sub(r"\bVARCHAR\(\d+\)", "TEXT", adapted, flags=re.IGNORECASE)
            adapted = re.sub(r"\bLONGTEXT\b", "TEXT", adapted, flags=re.IGNORECASE)
            adapted = re.sub(r"\bDATETIME\b", "TIMESTAMP", adapted, flags=re.IGNORECASE)
            adapted = re.sub(r"\bDOUBLE\b", "REAL", adapted, flags=re.IGNORECASE)
            adapted = re.sub(r"\bINT\b", "INTEGER", adapted, flags=re.IGNORECASE)
            if "ON DUPLICATE KEY UPDATE" in upper:
                adapted = re.sub(r"ON DUPLICATE KEY UPDATE[\s\S]*", ";", adapted, flags=re.IGNORECASE)
                adapted = adapted.replace("INSERT INTO plan_revisions", "INSERT OR REPLACE INTO plan_revisions")

            cur = self._conn.cursor()
            cur.execute(adapted, params or ())
            if cur.description:
                self._rows = [dict(r) for r in cur.fetchall()]
            else:
                self._rows = []

        def fetchone(self):
            return self._rows[0] if self._rows else None

        def fetchall(self):
            return list(self._rows)

    class FakeMySQLConnection:
        def __init__(self):
            self._conn = sqlite3.connect(backing_db_path, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row

        def cursor(self):
            return FakeMySQLCursor(self._conn)

        def commit(self):
            self._conn.commit()

        def rollback(self):
            self._conn.rollback()

        def close(self):
            self._conn.close()

    class FakePyMySQL:
        class cursors:
            DictCursor = object

        @staticmethod
        def connect(**kwargs):
            return FakeMySQLConnection()

    monkeypatch.setattr(db_mod, "pymysql", FakePyMySQL)
    monkeypatch.setattr(db_mod, "HAS_PYMYSQL", True)
    monkeypatch.setenv("APATAIQ_ADMIN_TOKEN", "test-admin-secret")
    monkeypatch.setenv("APATAIQ_ALLOW_RUNTIME_DB_SWITCH", "true")

    original_backend = main_mod.db_engine.backend
    original_db_path = main_mod.db_engine.db_path
    client = TestClient(main_mod.app)
    headers = {"X-Admin-Token": "test-admin-secret"}

    try:
        # 0. Verify unauthenticated call to admin endpoint is rejected
        unauth = client.get("/api/database/config")
        assert unauth.status_code == 401

        # 1. Seed a temporary SQLite database and connect API to it first
        resp_sqlite = client.post("/api/database/sqlite/connect", json={"db_path": sqlite_temp_path, "auto_seed": True}, headers=headers)
        assert resp_sqlite.status_code == 200
        assert resp_sqlite.json()["database"]["backend"] == "sqlite"

        # 2. Check /api/database/config (must not leak server path or passwords)
        cfg_resp = client.get("/api/database/config", headers=headers)
        assert cfg_resp.status_code == 200
        assert cfg_resp.json()["backend"] == "sqlite"
        assert "database_path" not in cfg_resp.json()

        # 3. Test MySQL connectivity endpoint
        test_resp = client.post(
            "/api/database/mysql/test",
            json={"host": "127.0.0.1", "port": 3306, "user": "root", "password": "pw", "database": "apataiq_test"},
            headers=headers,
        )
        assert test_resp.status_code == 200
        assert test_resp.json()["connected"] is True
        assert test_resp.json()["server_version"] == "8.0.36-MySQL"

        # 4. Connect and migrate from SQLite to MySQL via API (simulated MySQL adapter)
        conn_resp = client.post(
            "/api/database/mysql/connect",
            json={
                "host": "127.0.0.1",
                "port": 3306,
                "user": "root",
                "password": "pw",
                "database": "apataiq_test",
                "create_database": True,
                "migrate_from_sqlite": True,
            },
            headers=headers,
        )
        assert conn_resp.status_code == 200
        body = conn_resp.json()
        assert body["database"]["backend"] == "mysql"
        assert body["database"]["engine"] == "MySQL (PyMySQL)"
        assert body["migrated_rows"]["projects"] == 1
        assert body["migrated_rows"]["boq_items"] >= 30
        assert body["config"]["password_configured"] is True
        assert "pw" not in str(body)

        # Verify MySQL DDL & queries were used
        assert any("AUTO_INCREMENT PRIMARY KEY" in s for s in recorded_sql)
        assert any("CREATE DATABASE IF NOT EXISTS `apataiq_test`" in s for s in recorded_sql)

        # 5. Query table rows through /api/database/table/{table_name} while on MySQL
        tbl_resp = client.get("/api/database/table/projects?limit=10&offset=0", headers=headers)
        assert tbl_resp.status_code == 200
        assert tbl_resp.json()["total_records"] == 1
        assert tbl_resp.json()["records"][0]["client_name"] == "Augustus Frimpong"

        # 6. Verify MySQL JSON snapshot backup
        backup_path = main_mod.db_engine.backup_database(backup_dir=backup_dir)
        assert backup_path.endswith(".json") and os.path.exists(backup_path)
        with open(backup_path, "r", encoding="utf-8") as f:
            snap = json.load(f)
        assert len(snap["projects"]) == 1
        assert len(snap["boq_items"]) >= 30

        # 7. Verify explicit /api/database/migrate rejects overwrite=False when target has rows
        refused = client.post("/api/database/migrate", json={"source_db_path": sqlite_temp_path, "overwrite": False}, headers=headers)
        assert refused.status_code == 409

        # 8. Verify explicit /api/database/migrate succeeds with overwrite=True
        mig_resp = client.post("/api/database/migrate", json={"source_db_path": sqlite_temp_path, "overwrite": True}, headers=headers)
        assert mig_resp.status_code == 200
        assert mig_resp.json()["migrated_rows"]["market_prices"] >= 20

    finally:
        if original_backend == "sqlite":
            main_mod.db_engine.connect_sqlite(db_path=original_db_path, auto_seed=False)
        for p in [backing_db_path, sqlite_temp_path]:
            for ext in ["", "-wal", "-shm"]:
                if os.path.exists(p + ext):
                    try:
                        os.remove(p + ext)
                    except OSError:
                        pass


def test_domain_persistence_across_restarts_and_validation(monkeypatch):
    """
    Verify DB persistence across engine/connection restarts, project isolation,
    derived inventory/alerts, drawing validation, and strict financial/MC assumptions.
    """
    import tempfile
    from fastapi.testclient import TestClient
    import app.main as main_mod

    temp_db_path = os.path.join(tempfile.gettempdir(), "test_apataiq_domains.db")
    temp_drawings = os.path.join(tempfile.gettempdir(), "test_apataiq_drawings")
    for ext in ["", "-wal", "-shm"]:
        if os.path.exists(temp_db_path + ext):
            os.remove(temp_db_path + ext)

    orig_db = main_mod.db_engine
    test_db = DatabaseEngine(db_path=temp_db_path)
    test_db.seed_demo_data(project_id=1)
    monkeypatch.setattr(main_mod, "db_engine", test_db)
    client = TestClient(main_mod.app)

    try:
        # 1. Market price update persists across new MarketPriceEngine instance & API restart
        mp1 = MarketPriceEngine(db_engine=test_db, project_id=1)
        cement = mp1.get_price("MAT-CEM")
        assert cement is not None
        assert cement.selected_procurement_price == 105.0
        assert cement.verification_status == "ESTIMATED"  # Seeded items not auto-labeled VERIFIED

        upd_resp = client.post("/api/project/prices/update?project_id=1", json={
            "item_code": "MAT-CEM",
            "selected_procurement_price": 112.5,
            "supplier": "Ghacem Verified Depot",
            "verification_status": "VERIFIED",
        })
        assert upd_resp.status_code == 200
        mp2 = MarketPriceEngine(db_engine=DatabaseEngine(db_path=temp_db_path), project_id=1)
        assert mp2.get_price("MAT-CEM").selected_procurement_price == 112.5
        assert mp2.get_price("MAT-CEM").verification_status == "VERIFIED"

        # 2. BOQ edit persists, recalculates totals with project contingency rate, and records revision
        boq_upd = client.patch("/api/project/boq/A.01?project_id=1", json={
            "quantity": 2.0,
            "material_unit_cost": 40000.0,
            "change_reason": "Verified hoarding extension",
        })
        assert boq_upd.status_code == 200
        assert boq_upd.json()["updated_item"]["source_status"] == "USER_ENTERED"
        revs = client.get("/api/project/boq/revisions?project_id=1&item_number=A.01").json()["revisions"]
        assert len(revs) == 1
        assert revs[0]["change_reason"] == "Verified hoarding extension"

        # 3. Procurement GRN & Inventory transaction derive stock & alerts dynamically
        grn_resp = client.post("/api/project/procurement/grn?project_id=1", json={
            "grn_number": "GRN-TEST-99",
            "po_number": "PO-2026-002",
            "item_code": "MAT-CEM",
            "quantity_received": 200.0,
            "unit": "bags",
            "received_date": "2026-12-01",
        })
        assert grn_resp.status_code == 201
        proc_after = client.get("/api/project/procurement?project_id=1").json()
        cem_inv = [i for i in proc_after["inventory"] if i["item_code"] == "MAT-CEM"][0]
        assert cem_inv["total_received"] == 600.0
        assert cem_inv["remaining_stock"] == 278.0
        assert cem_inv["reorder_alert"] is False

        # 4. Schedule task update persists & recalculates EVM
        sch_resp = client.patch("/api/project/schedule/tasks/TSK-09?project_id=1", json={
            "progress_pct": 50.0,
            "actual_cost_ghs": 90000.0,
        })
        assert sch_resp.status_code == 200
        assert sch_resp.json()["task"]["progress_pct"] == 50.0
        sch_reload = SchedulingEngine(db_engine=DatabaseEngine(db_path=temp_db_path), project_id=1).get_full_schedule()
        t09 = [t for t in sch_reload["tasks"] if t["task_id"] == "TSK-09"][0]
        assert t09["progress_pct"] == 50.0
        assert t09["earned_value_ghs"] == 97500.0

        # 5. Drawing validation: missing file -> 404, traversal -> 400, arbitrary PDF has no fake GFA, annotations persist
        assert client.get("/api/project/drawings/analyze?filename=DoesNotExist.pdf&page=1").status_code == 404
        assert client.get("/api/project/drawings/analyze?filename=../secret.pdf&page=1").status_code == 400
        assert client.get("/api/project/drawings/analyze?filename=Augustus_Architectural.pdf&page=999").status_code == 400

        os.makedirs(temp_drawings, exist_ok=True)
        import io
        from PIL import Image
        buf = io.BytesIO()
        Image.new("RGB", (200, 200), color=(255, 255, 255)).save(buf, format="PNG")
        de_custom = DrawingEngine(drawings_dir=temp_drawings, db_engine=test_db, project_id=1)
        de_custom.save_uploaded_drawing("blank_site.png", buf.getvalue())
        res_blank = de_custom.analyze_drawing("blank_site.png", 1)
        assert res_blank.gross_floor_area_m2 == 0.0
        assert res_blank.extraction_status == "INCOMPLETE"

        anno = MeasurementAnnotation(
            annotation_id="USR-RM-1",
            sheet_reference="blank_site.png (Page 1)",
            element_category="ROOM",
            element_name="Verified Studio",
            dimension_string="5,000 mm x 4,000 mm",
            extracted_value=20.0,
            unit="m²",
            measurement_method="User manual calibration",
            confidence_score=1.0,
            verification_status="USER_ENTERED",
            rag_status="GREEN",
            notes="Calibrated manually",
        )
        de_custom.add_or_update_annotation("blank_site.png", 1, anno)
        de_custom_reloaded = DrawingEngine(drawings_dir=temp_drawings, db_engine=DatabaseEngine(db_path=temp_db_path), project_id=1)
        assert de_custom_reloaded.analyze_drawing("blank_site.png", 1).gross_floor_area_m2 == 20.0

        # 6. Project isolation: create Project 2 with missing land cost
        p2_resp = client.post("/api/projects", json={
            "client_name": "Ama Mensah",
            "project_name": "Kumasi Duplex",
            "region_id": "ASH",
            "mmda_id": "KMA",
            "expected_selling_price_usd": 180000.0,
            "construction_cost_ghs": 900000.0,
            "land_acquisition_cost_ghs": None,
        })
        assert p2_resp.status_code == 201
        p2_id = p2_resp.json()["project"]["id"]
        assert p2_id != 1

        # Missing land cost on Project 2 must NOT appear as confirmed 0.0 and must reject simulation
        fin2 = client.get(f"/api/project/financials?project_id={p2_id}").json()
        assert fin2["is_provisional_incomplete"] is True
        assert fin2["costs"]["land_acquisition_cost_ghs"] is None
        sim2 = client.post(f"/api/project/simulate?project_id={p2_id}", json={"iterations": 1000})
        assert sim2.status_code == 400
        # Project 1 remains unaffected
        assert client.get("/api/project/parameters?project_id=1").json()["client_name"] == "Augustus Frimpong"

        # 7. Security: runtime DB switch blocked when APATAIQ_ALLOW_RUNTIME_DB_SWITCH is false
        monkeypatch.setenv("APATAIQ_ALLOW_RUNTIME_DB_SWITCH", "false")
        monkeypatch.delenv("APATAIQ_ADMIN_TOKEN", raising=False)
        assert client.post("/api/database/mysql/test", json={}).status_code == 403

    finally:
        monkeypatch.setattr(main_mod, "db_engine", orig_db)
        import shutil
        if os.path.exists(temp_drawings):
            shutil.rmtree(temp_drawings, ignore_errors=True)
        for ext in ["", "-wal", "-shm"]:
            if os.path.exists(temp_db_path + ext):
                try:
                    os.remove(temp_db_path + ext)
                except OSError:
                    pass


def test_legacy_schema_migration_and_json_history_import():
    """Verify migrations upgrade a legacy 8-table SQLite database without losing existing rows."""
    import sqlite3
    import tempfile

    legacy_db = os.path.join(tempfile.gettempdir(), "test_apataiq_legacy_mig.db")
    for ext in ["", "-wal", "-shm"]:
        if os.path.exists(legacy_db + ext):
            os.remove(legacy_db + ext)

    try:
        # Simulate pre-migration v1 schema with existing project data
        conn = sqlite3.connect(legacy_db)
        conn.execute("""
            CREATE TABLE projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_name TEXT NOT NULL,
                project_name TEXT NOT NULL,
                property_type TEXT NOT NULL,
                location TEXT NOT NULL,
                region_id TEXT DEFAULT 'GAR',
                region_name TEXT DEFAULT 'Greater Accra',
                mmda_id TEXT DEFAULT 'AMA',
                mmda_name TEXT DEFAULT 'Accra Metropolitan Assembly',
                gross_floor_area_m2 REAL DEFAULT 245.8,
                units_count INTEGER DEFAULT 1,
                construction_start TEXT DEFAULT '2026-11-30',
                construction_completion TEXT DEFAULT '2027-05-30',
                construction_duration_months INTEGER DEFAULT 6,
                holding_period_months INTEGER DEFAULT 3,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        conn.execute("""
            CREATE TABLE project_parameters (
                project_id INTEGER PRIMARY KEY,
                exchange_rate_ghs_usd REAL DEFAULT 16.0,
                budget_exchange_rate REAL DEFAULT 16.0,
                expected_selling_price_usd REAL DEFAULT 230000.0,
                construction_cost_ghs REAL DEFAULT 1529876.25,
                contingency_rate REAL DEFAULT 0.10,
                land_acquisition_cost_ghs REAL DEFAULT 180000.0,
                equity_contribution_ghs REAL DEFAULT 500000.0,
                loan_amount_ghs REAL DEFAULT 845200.0,
                loan_origination_fee_rate REAL DEFAULT 0.02,
                sales_commission_rate REAL DEFAULT 0.05,
                legal_and_closing_rate REAL DEFAULT 0.03,
                marketing_cost_ghs REAL DEFAULT 25000.0,
                statutory_permits_ghs REAL DEFAULT 45000.0,
                professional_fees_ghs REAL DEFAULT 45000.0,
                profit_tax_rate REAL DEFAULT 0.15,
                annual_borrowing_rate REAL DEFAULT 0.25,
                financing_structure TEXT DEFAULT 'B',
                debt_financing_ratio REAL DEFAULT 0.65,
                china_sourcing_enabled INTEGER DEFAULT 0,
                painting_specification TEXT DEFAULT 'UPPER_MIDRANGE',
                painting_rate_per_m2_ghs REAL DEFAULT 65.0,
                utilities_specification TEXT DEFAULT 'STANDARD',
                temporary_utilities_ghs REAL DEFAULT 25000.0,
                permanent_utilities_ghs REAL DEFAULT 65000.0,
                location_composite_factor REAL DEFAULT 1.000,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        conn.execute(
            "INSERT INTO projects (id, client_name, project_name, property_type, location) "
            "VALUES (1, 'Legacy Client', 'Legacy Villa', 'Villa', 'Accra');"
        )
        conn.execute("INSERT INTO project_parameters (project_id, expected_selling_price_usd) VALUES (1, 310000.0);")
        conn.commit()
        conn.close()

        db = DatabaseEngine(db_path=legacy_db)
        proj = db.get_project_inputs(1)
        assert proj["client_name"] == "Legacy Client"
        assert proj["expected_selling_price_usd"] == 310000.0

        # Idempotent legacy JSON history import
        legacy_json = os.path.join("backend", "data", "plan_boq_history.json")
        if os.path.exists(legacy_json):
            imported1 = db.import_legacy_history_json(legacy_json, project_id=1)
            imported2 = db.import_legacy_history_json(legacy_json, project_id=1)
            assert imported1 >= 2
            assert imported2 == 0
    finally:
        for ext in ["", "-wal", "-shm"]:
            if os.path.exists(legacy_db + ext):
                try:
                    os.remove(legacy_db + ext)
                except OSError:
                    pass


def test_real_mysql_integration_opt_in():
    """
    Opt-in integration test against a real disposable MySQL server.
    Runs ONLY when APATAIQ_TEST_MYSQL_URL is set and points to a *test* database.
    """
    mysql_url = os.environ.get("APATAIQ_TEST_MYSQL_URL", "").strip()
    if not mysql_url:
        pytest.skip("Set APATAIQ_TEST_MYSQL_URL (pointing to a disposable test MySQL database) to run live MySQL tests.")

    cfg = parse_mysql_url(mysql_url)
    assert "test" in cfg["database"].lower(), "APATAIQ_TEST_MYSQL_URL database name must contain 'test'."

    db = DatabaseEngine(mysql_config=cfg, auto_init=True)
    db.reset_test_database(confirm_disposable=True)
    db.seed_demo_data(project_id=1)
    status = db.get_database_status()
    assert status["backend"] == "mysql"
    assert status["table_counts"]["projects"] == 1
    assert status["table_counts"]["boq_items"] >= 30


def test_unseeded_project_isolation_and_boq_generation(monkeypatch):
    """Verify unseeded projects start empty without demo fixtures and remain isolated across API calls."""
    import tempfile
    from fastapi.testclient import TestClient
    import backend.app.main as main_mod

    temp_db = os.path.join(tempfile.gettempdir(), "test_apataiq_unseeded_iso.db")
    for ext in ["", "-wal", "-shm"]:
        if os.path.exists(temp_db + ext):
            os.remove(temp_db + ext)

    orig_db = main_mod.db_engine
    db = DatabaseEngine(db_path=temp_db)
    monkeypatch.setattr(main_mod, "db_engine", db)
    client = TestClient(main_mod.app)

    try:
        # Empty database starts with zero projects
        assert client.get("/api/projects").json()["projects"] == []

        # Create clean Project 1 (unseeded)
        c1 = client.post("/api/projects", json={
            "client_name": "Kofi Boateng",
            "project_name": "Tema Community 11 Residence",
            "property_type": "Single-storey residential home",
            "region_id": "GAR",
            "mmda_id": "TMA",
            "gross_floor_area_m2": 180.0,
            "units_count": 1,
            "exchange_rate_ghs_usd": 15.5,
            "expected_selling_price_usd": 165000.0,
            "construction_cost_ghs": 780000.0,
            "land_acquisition_cost_ghs": 140000.0,
        })
        assert c1.status_code == 201
        p1_id = c1.json()["project"]["id"]

        # Unseeded project must return clean empty records, never demo fixtures
        boq1 = client.get(f"/api/project/boq?project_id={p1_id}").json()
        assert boq1["is_empty"] is True
        assert boq1["items"] == []
        assert boq1["essential_total_ghs"] == 0.0

        drawings1 = client.get(f"/api/project/drawings/list?project_id={p1_id}").json()
        assert drawings1 == []

        drawing_summary1 = client.get(f"/api/project/drawings?project_id={p1_id}")
        assert drawing_summary1.status_code == 404

        sched1 = client.get(f"/api/project/schedule?project_id={p1_id}").json()
        assert sched1["tasks"] == []
        assert sched1["milestones"] == []

        proc1 = client.get(f"/api/project/procurement?project_id={p1_id}").json()
        assert proc1["rfqs"] == []
        assert proc1["inventory"] == []
        assert proc1["china_sourcing"]["quote_status"] == "EMPTY"
        assert proc1["china_sourcing"]["packages"] == []

        hist1 = client.get(f"/api/project/history?project_id={p1_id}").json()
        assert hist1["snapshots"] == []
        assert hist1["total_revisions"] == 0

        # Explicit BOQ generation persists items for Project 1 only
        gen1 = client.post(f"/api/project/boq/generate?project_id={p1_id}")
        assert gen1.status_code == 200
        assert gen1.json()["boq"]["is_empty"] is False
        assert len(gen1.json()["boq"]["items"]) > 0

        boq1_after = client.get(f"/api/project/boq?project_id={p1_id}").json()
        assert boq1_after["is_empty"] is False
        assert len(boq1_after["items"]) == len(gen1.json()["boq"]["items"])

        # Create clean Project 2 and ensure it stays empty and isolated from Project 1
        c2 = client.post("/api/projects", json={
            "client_name": "Esi Mensah",
            "project_name": "Takoradi Villa",
            "region_id": "WES",
            "mmda_id": "STMA",
            "gross_floor_area_m2": 150.0,
            "units_count": 1,
            "exchange_rate_ghs_usd": 15.5,
            "expected_selling_price_usd": 140000.0,
            "construction_cost_ghs": 650000.0,
        })
        assert c2.status_code == 201
        p2_id = c2.json()["project"]["id"]
        assert p2_id != p1_id

        boq2 = client.get(f"/api/project/boq?project_id={p2_id}").json()
        assert boq2["is_empty"] is True
        assert boq2["items"] == []
    finally:
        monkeypatch.setattr(main_mod, "db_engine", orig_db)
        for ext in ["", "-wal", "-shm"]:
            if os.path.exists(temp_db + ext):
                try:
                    os.remove(temp_db + ext)
                except OSError:
                    pass


def test_seed_idempotency_across_drawings_and_china_sourcing():
    """Verify repeated demo seed calls are idempotent and preserve user edits."""
    import tempfile

    temp_db = os.path.join(tempfile.gettempdir(), "test_apataiq_seed_idem.db")
    for ext in ["", "-wal", "-shm"]:
        if os.path.exists(temp_db + ext):
            os.remove(temp_db + ext)

    try:
        db = DatabaseEngine(db_path=temp_db)
        db.seed_demo_data(project_id=1)
        counts_first = db.get_database_status()["table_counts"]

        # Modify a user record and ensure second seed does not clobber or duplicate
        db.update_project_parameters(1, {"project_name": "User Renamed Project"})
        db.seed_demo_data(project_id=1)
        counts_second = db.get_database_status()["table_counts"]

        assert counts_second == counts_first
        assert counts_second["china_sourcing_packages"] >= 5
        assert counts_second["drawing_files"] >= 1
        assert db.get_project_inputs(1)["project_name"] == "User Renamed Project"
    finally:
        for ext in ["", "-wal", "-shm"]:
            if os.path.exists(temp_db + ext):
                try:
                    os.remove(temp_db + ext)
                except OSError:
                    pass


def test_frontend_has_no_hardcoded_demo_values_and_stays_synced():
    """Ensure frontend/index.html and root index.html are identical and free of hardcoded demo figures."""
    with open(os.path.join("frontend", "index.html"), "r", encoding="utf-8") as f:
        fe_html = f.read()
    with open("index.html", "r", encoding="utf-8") as f:
        root_html = f.read()

    assert fe_html == root_html, "Root index.html must remain synchronized with frontend/index.html."

    forbidden_demo_tokens = [
        "Augustus Frimpong",
        "Augustus_Architectural.pdf",
        "1,682,864",
        "2,255,159",
        "1,211,114",
        "134,245",
        "350,200",
        "231,550",
        "118,650",
        "1,465,854",
        "789,305",
        "216,803",
        "29,317",
        "99.88%",
        "95.40%",
        "21.50%",
        "128,450",
        "138,685",
        "153,042",
        "178,540",
        "REV-01",
    ]
    for token in forbidden_demo_tokens:
        assert token not in fe_html, f"Hardcoded demo token {token!r} found in frontend HTML."

    required_state_elements = [
        "globalLoadingBanner",
        "globalErrorBanner",
        "globalEmptyProjectBanner",
        "drawingEmptyState",
        "boqEmptyState",
        "mcErrorBanner",
        "selActiveProject",
        "modalCreateProject",
    ]
    for elem_id in required_state_elements:
        assert elem_id in fe_html, f"Expected UI state element {elem_id!r} missing from frontend HTML."





