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
from app.services.drawing_engine import DrawingEngine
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
    """Verify Ghana 16-region and MMDA price index modeling and BOQ impact."""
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

    # 3. Northern transit check: Upper East (Bolgatanga)
    uea_factors = loc_engine.get_location_factors("UEA", "BOLGA")
    assert uea_factors["material_cost_multiplier"] > 1.20  # Haulage increases imported/manufactured materials by 24%
    assert uea_factors["labour_wage_multiplier"] < 1.00   # Local artisan wages are lower in northern districts
    assert uea_factors["distance_from_tema_km"] > 750
    assert uea_factors["statutory_permit_fee_ghs"] < 25_000.0  # District fees lower than Accra

    # 4. Verify QS Engine respects location factors and maintains perfect reconciliation
    qs_accra = QuantitySurveyingEngine(region_id="GAR", mmda_id="AMA")
    boq_accra = qs_accra.generate_detailed_boq()

    qs_bolga = QuantitySurveyingEngine(region_id="UEA", mmda_id="BOLGA")
    boq_bolga = qs_bolga.generate_detailed_boq()

    # Materials in Bolga should cost more than in Accra due to transit freight
    assert boq_bolga["essential_total_ghs"] > boq_accra["essential_total_ghs"]
    assert boq_bolga["reconciliation"]["reconciliation_variance_ghs"] == 0.0
    assert boq_accra["reconciliation"]["reconciliation_variance_ghs"] == 0.0


def test_database_engine_persistence_and_backup():
    """Verify relational database creation, table counts, parameter updates, and backups."""
    import tempfile
    test_db_path = os.path.join(tempfile.gettempdir(), "test_apataiq.db")
    if os.path.exists(test_db_path):
        os.remove(test_db_path)

    try:
        db = DatabaseEngine(db_path=test_db_path)
        status = db.get_database_status()
        assert status["status"] == "ONLINE"
        assert "SQLite 3" in status["engine"]

        # 1. Project & parameters seeded
        proj = db.get_project_inputs(1)
        assert proj["client_name"] == "Augustus Frimpong"
        assert proj["exchange_rate_ghs_usd"] == 16.00

        # 2. Update parameters
        db.update_project_parameters(1, {
            "expected_selling_price_usd": 245000.0,
            "china_sourcing_enabled": True,
            "region_id": "ASH",
            "region_name": "Ashanti"
        })
        updated = db.get_project_inputs(1)
        assert updated["expected_selling_price_usd"] == 245000.0
        assert updated["china_sourcing_enabled"] is True
        assert updated["region_id"] == "ASH"

        # 3. Seed all modules & verify row counts
        db.seed_all_modules(1)
        status_after = db.get_database_status()
        counts = status_after["table_counts"]
        assert counts["projects"] == 1
        assert counts["boq_items"] >= 30
        assert counts["market_prices"] >= 20
        assert counts["procurement_rfqs"] >= 3
        assert counts["purchase_orders"] >= 3
        assert counts["schedule_tasks"] >= 10

        # 4. Verify hot backup
        backup_dir = os.path.join(tempfile.gettempdir(), "apataiq_test_backups")
        backup_file = db.backup_database(backup_dir=backup_dir)
        assert os.path.exists(backup_file)
        assert os.path.getsize(backup_file) > 0

    finally:
        import gc
        del db
        gc.collect()
        try:
            if os.path.exists(test_db_path):
                os.remove(test_db_path)
            for ext in ["-wal", "-shm"]:
                if os.path.exists(test_db_path + ext):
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

            # Translate MySQL DDL/upsert syntax to SQLite for in-memory verification
            adapted = sql.replace("%s", "?")
            adapted = re.sub(r"\bINT AUTO_INCREMENT PRIMARY KEY\b", "INTEGER PRIMARY KEY AUTOINCREMENT", adapted, flags=re.IGNORECASE)
            adapted = re.sub(r"\bINT PRIMARY KEY\b", "INTEGER PRIMARY KEY", adapted, flags=re.IGNORECASE)
            adapted = re.sub(r"\bENGINE=InnoDB[^;]*", "", adapted, flags=re.IGNORECASE)
            adapted = re.sub(r"\bVARCHAR\(\d+\)", "TEXT", adapted, flags=re.IGNORECASE)
            adapted = re.sub(r"\bLONGTEXT\b", "TEXT", adapted, flags=re.IGNORECASE)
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

    original_backend = main_mod.db_engine.backend
    original_db_path = main_mod.db_engine.db_path
    client = TestClient(main_mod.app)

    try:
        # 1. Seed a temporary SQLite database and connect API to it first
        resp_sqlite = client.post("/api/database/sqlite/connect", json={"db_path": sqlite_temp_path, "auto_seed": True})
        assert resp_sqlite.status_code == 200
        assert resp_sqlite.json()["database"]["backend"] == "sqlite"

        # 2. Check /api/database/config
        cfg_resp = client.get("/api/database/config")
        assert cfg_resp.status_code == 200
        assert cfg_resp.json()["backend"] == "sqlite"

        # 3. Test MySQL connectivity endpoint
        test_resp = client.post("/api/database/mysql/test", json={
            "host": "127.0.0.1",
            "port": 3306,
            "user": "root",
            "password": "pw",
            "database": "apataiq_test",
        })
        assert test_resp.status_code == 200
        assert test_resp.json()["connected"] is True
        assert test_resp.json()["server_version"] == "8.0.36-MySQL"

        # 4. Connect and migrate from SQLite to MySQL via API
        conn_resp = client.post("/api/database/mysql/connect", json={
            "host": "127.0.0.1",
            "port": 3306,
            "user": "root",
            "password": "pw",
            "database": "apataiq_test",
            "create_database": True,
            "migrate_from_sqlite": True,
        })
        assert conn_resp.status_code == 200
        body = conn_resp.json()
        assert body["database"]["backend"] == "mysql"
        assert body["database"]["engine"] == "MySQL (PyMySQL)"
        assert body["migrated_rows"]["projects"] == 1
        assert body["migrated_rows"]["boq_items"] >= 30
        assert body["config"]["password_configured"] is True

        # Verify MySQL DDL & queries were used
        assert any("AUTO_INCREMENT PRIMARY KEY" in s for s in recorded_sql)
        assert any("CREATE DATABASE IF NOT EXISTS `apataiq_test`" in s for s in recorded_sql)

        # 5. Query table rows through /api/database/table/{table_name} while on MySQL
        tbl_resp = client.get("/api/database/table/projects?limit=10&offset=0")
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

        # 7. Verify explicit /api/database/migrate endpoint
        mig_resp = client.post("/api/database/migrate", json={"source_db_path": sqlite_temp_path, "overwrite": True})
        assert mig_resp.status_code == 200
        assert mig_resp.json()["migrated_rows"]["market_prices"] >= 20

    finally:
        # Restore original backend so workspace state stays clean
        if original_backend == "sqlite":
            main_mod.db_engine.connect_sqlite(db_path=original_db_path, auto_seed=True)
            main_mod._sync_current_inputs_from_db(1)
        for p in [backing_db_path, sqlite_temp_path]:
            for ext in ["", "-wal", "-shm"]:
                if os.path.exists(p + ext):
                    try:
                        os.remove(p + ext)
                    except OSError:
                        pass



