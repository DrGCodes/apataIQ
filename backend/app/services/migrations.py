"""
Versioned, Idempotent Schema Migrations for ApataIQ (SQLite & MySQL)

Applies incremental schema changes safely without dropping or overwriting
existing operational records. Tracks applied versions in `schema_migrations`.
"""

import datetime
from typing import Any, Callable, Dict, List, Tuple


def _dialect_types(backend: str) -> Dict[str, str]:
    is_mysql = backend == "mysql"
    return {
        "auto_pk": "INT AUTO_INCREMENT PRIMARY KEY" if is_mysql else "INTEGER PRIMARY KEY AUTOINCREMENT",
        "int_pk": "INT PRIMARY KEY" if is_mysql else "INTEGER PRIMARY KEY",
        "int_t": "INT" if is_mysql else "INTEGER",
        "flt_t": "DOUBLE" if is_mysql else "REAL",
        "long_text": "LONGTEXT" if is_mysql else "TEXT",
        "v32": "VARCHAR(32)" if is_mysql else "TEXT",
        "v64": "VARCHAR(64)" if is_mysql else "TEXT",
        "v128": "VARCHAR(128)" if is_mysql else "TEXT",
        "v255": "VARCHAR(255)" if is_mysql else "TEXT",
        "ts": "DATETIME DEFAULT CURRENT_TIMESTAMP" if is_mysql else "TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
        "suffix": " ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci" if is_mysql else "",
    }


def _column_exists(cursor, backend: str, table_name: str, column_name: str, db_name: str = "") -> bool:
    if backend == "mysql":
        cursor.execute(
            "SELECT COUNT(*) AS cnt FROM information_schema.COLUMNS "
            "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s AND COLUMN_NAME = %s;",
            (db_name, table_name, column_name),
        )
        return int(cursor.fetchone()["cnt"]) > 0
    cursor.execute(f"PRAGMA table_info({table_name});")
    cols = [r["name"] for r in cursor.fetchall()]
    return column_name in cols


def _add_column_if_missing(cursor, backend: str, table_name: str, column_name: str, column_def: str, db_name: str = ""):
    if not _column_exists(cursor, backend, table_name, column_name, db_name=db_name):
        cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_def};")


def _index_exists(cursor, backend: str, table_name: str, index_name: str, db_name: str = "") -> bool:
    if backend == "mysql":
        cursor.execute(
            "SELECT COUNT(*) AS cnt FROM information_schema.STATISTICS "
            "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s AND INDEX_NAME = %s;",
            (db_name, table_name, index_name),
        )
        return int(cursor.fetchone()["cnt"]) > 0
    cursor.execute(f"PRAGMA index_list({table_name});")
    return any(r["name"] == index_name for r in cursor.fetchall())


def _create_index_if_missing(cursor, backend: str, index_name: str, table_name: str, cols_expr: str, unique: bool = False, db_name: str = ""):
    if not _index_exists(cursor, backend, table_name, index_name, db_name=db_name):
        u_kw = "UNIQUE " if unique else ""
        cursor.execute(f"CREATE {u_kw}INDEX {index_name} ON {table_name} ({cols_expr});")


def migration_001_initial_schema(cursor, backend: str, db_name: str = ""):
    """Create the core 8 relational tables if they do not exist."""
    t = _dialect_types(backend)

    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS projects (
        id {t['auto_pk']},
        client_name {t['v255']} NOT NULL,
        project_name {t['v255']} NOT NULL,
        property_type {t['v255']} NOT NULL,
        location {t['v255']} NOT NULL,
        region_id {t['v64']} DEFAULT 'GAR',
        region_name {t['v128']} DEFAULT 'Greater Accra',
        mmda_id {t['v64']} DEFAULT 'AMA',
        mmda_name {t['v255']} DEFAULT 'Accra Metropolitan Assembly',
        gross_floor_area_m2 {t['flt_t']} DEFAULT 245.8,
        units_count {t['int_t']} DEFAULT 1,
        construction_start {t['v64']} DEFAULT '2026-11-30',
        construction_completion {t['v64']} DEFAULT '2027-05-30',
        construction_duration_months {t['int_t']} DEFAULT 6,
        holding_period_months {t['int_t']} DEFAULT 3,
        created_at {t['ts']},
        updated_at {t['ts']}
    ){t['suffix']};
    """)

    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS project_parameters (
        project_id {t['int_pk']},
        exchange_rate_ghs_usd {t['flt_t']} DEFAULT 16.00,
        budget_exchange_rate {t['flt_t']} DEFAULT 16.00,
        expected_selling_price_usd {t['flt_t']} DEFAULT 230000.0,
        construction_cost_ghs {t['flt_t']} DEFAULT 1529876.25,
        contingency_rate {t['flt_t']} DEFAULT 0.10,
        land_acquisition_cost_ghs {t['flt_t']},
        equity_contribution_ghs {t['flt_t']},
        loan_amount_ghs {t['flt_t']},
        loan_origination_fee_rate {t['flt_t']} DEFAULT 0.02,
        sales_commission_rate {t['flt_t']} DEFAULT 0.05,
        legal_and_closing_rate {t['flt_t']} DEFAULT 0.02,
        marketing_cost_ghs {t['flt_t']} DEFAULT 25000.0,
        statutory_permits_ghs {t['flt_t']} DEFAULT 45000.0,
        professional_fees_ghs {t['flt_t']} DEFAULT 75000.0,
        profit_tax_rate {t['flt_t']} DEFAULT 0.15,
        annual_borrowing_rate {t['flt_t']} DEFAULT 0.25,
        financing_structure {t['v64']} DEFAULT 'B',
        debt_financing_ratio {t['flt_t']} DEFAULT 0.65,
        china_sourcing_enabled {t['int_t']} DEFAULT 0,
        painting_specification {t['v64']} DEFAULT 'UPPER_MIDRANGE',
        painting_rate_per_m2_ghs {t['flt_t']} DEFAULT 65.0,
        utilities_specification {t['v64']} DEFAULT 'STANDARD',
        temporary_utilities_ghs {t['flt_t']} DEFAULT 25000.0,
        permanent_utilities_ghs {t['flt_t']} DEFAULT 80000.0,
        location_composite_factor {t['flt_t']} DEFAULT 1.000,
        updated_at {t['ts']},
        FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
    ){t['suffix']};
    """)

    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS boq_items (
        id {t['auto_pk']},
        project_id {t['int_t']},
        item_number {t['v64']} NOT NULL,
        phase {t['v255']} NOT NULL,
        description TEXT NOT NULL,
        material_spec TEXT,
        unit {t['v64']} NOT NULL,
        quantity {t['flt_t']} NOT NULL,
        material_unit_cost {t['flt_t']} DEFAULT 0.0,
        labour_unit_cost {t['flt_t']} DEFAULT 0.0,
        equipment_unit_cost {t['flt_t']} DEFAULT 0.0,
        transport_cost {t['flt_t']} DEFAULT 0.0,
        total_unit_rate {t['flt_t']} NOT NULL,
        total_cost_ghs {t['flt_t']} NOT NULL,
        total_cost_usd {t['flt_t']} NOT NULL,
        supplier {t['v255']},
        price_source {t['v255']},
        confidence {t['v64']} DEFAULT 'GREEN',
        procurement_status {t['v64']} DEFAULT 'UNCOMMITTED',
        actual_spent {t['flt_t']} DEFAULT 0.0,
        variance {t['flt_t']} DEFAULT 0.0,
        remarks TEXT,
        is_china_sourced {t['int_t']} DEFAULT 0,
        FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
    ){t['suffix']};
    """)

    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS plan_revisions (
        id {t['auto_pk']},
        project_id {t['int_t']},
        revision_tag {t['v128']} UNIQUE NOT NULL,
        plan_name {t['v255']} NOT NULL,
        file_type {t['v64']} DEFAULT 'PDF',
        gross_floor_area_m2 {t['flt_t']} NOT NULL,
        grand_total_budget_ghs {t['flt_t']} NOT NULL,
        grand_total_budget_usd {t['flt_t']} NOT NULL,
        cost_per_m2_ghs {t['flt_t']} NOT NULL,
        upload_timestamp {t['v64']} NOT NULL,
        is_active_baseline {t['int_t']} DEFAULT 0,
        notes TEXT,
        phase_subtotals_json {t['long_text']},
        boq_snapshot_json {t['long_text']},
        created_at {t['ts']},
        FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
    ){t['suffix']};
    """)

    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS market_prices (
        id {t['auto_pk']},
        material_name {t['v255']} NOT NULL,
        category {t['v128']} NOT NULL,
        specification TEXT,
        supplier {t['v255']} NOT NULL,
        location {t['v255']} NOT NULL,
        region_id {t['v64']} DEFAULT 'GAR',
        unit {t['v64']} NOT NULL,
        min_price {t['flt_t']} NOT NULL,
        median_price {t['flt_t']} NOT NULL,
        max_price {t['flt_t']} NOT NULL,
        selected_price {t['flt_t']} NOT NULL,
        transport_cost {t['flt_t']} DEFAULT 0.0,
        last_verified_date {t['v64']} NOT NULL,
        verification_status {t['v64']} DEFAULT 'ESTIMATED'
    ){t['suffix']};
    """)

    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS procurement_rfqs (
        id {t['auto_pk']},
        rfq_id {t['v128']} UNIQUE NOT NULL,
        material_category {t['v128']} NOT NULL,
        item_description TEXT NOT NULL,
        required_quantity {t['flt_t']} NOT NULL,
        unit {t['v64']} NOT NULL,
        recommended_supplier {t['v255']} NOT NULL,
        savings_ghs {t['flt_t']} DEFAULT 0.0,
        status {t['v64']} DEFAULT 'EVALUATED',
        suppliers_json {t['long_text']} NOT NULL
    ){t['suffix']};
    """)

    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS purchase_orders (
        id {t['auto_pk']},
        po_number {t['v128']} UNIQUE NOT NULL,
        supplier_name {t['v255']} NOT NULL,
        item_description TEXT NOT NULL,
        quantity {t['flt_t']} NOT NULL,
        unit {t['v64']} NOT NULL,
        unit_price_ghs {t['flt_t']} NOT NULL,
        total_amount_ghs {t['flt_t']} NOT NULL,
        total_amount_usd {t['flt_t']} NOT NULL,
        issue_date {t['v64']} NOT NULL,
        expected_delivery_date {t['v64']} NOT NULL,
        status {t['v64']} NOT NULL,
        payment_terms {t['v255']} NOT NULL
    ){t['suffix']};
    """)

    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS schedule_tasks (
        id {t['auto_pk']},
        task_id {t['v128']} UNIQUE NOT NULL,
        task_name {t['v255']} NOT NULL,
        wbs_code {t['v64']} NOT NULL,
        start_date {t['v64']} NOT NULL,
        end_date {t['v64']} NOT NULL,
        duration_days {t['int_t']} NOT NULL,
        progress_pct {t['flt_t']} DEFAULT 0.0,
        is_critical {t['int_t']} DEFAULT 0,
        assigned_contractor {t['v255']} NOT NULL,
        budget_ghs {t['flt_t']} NOT NULL
    ){t['suffix']};
    """)


def migration_002_operational_persistence(cursor, backend: str, db_name: str = ""):
    """
    Add missing operational columns to existing tables and create domain tables
    for inventory, GRNs, suppliers, drawings/annotations, locations, Monte Carlo,
    BOQ revisions, market price history, and audit logging.
    """
    t = _dialect_types(backend)

    # --- Extend existing tables without losing data ---
    _add_column_if_missing(cursor, backend, "projects", "is_demo", f"{t['int_t']} DEFAULT 0", db_name)

    _add_column_if_missing(cursor, backend, "project_parameters", "day_count_convention", f"{t['v32']} DEFAULT 'monthly'", db_name)
    _add_column_if_missing(cursor, backend, "project_parameters", "exchange_rate_source", f"{t['v255']} DEFAULT 'Project Baseline Reference'", db_name)
    _add_column_if_missing(cursor, backend, "project_parameters", "exchange_rate_effective_date", f"{t['v64']} DEFAULT '2026-11-20'", db_name)
    _add_column_if_missing(cursor, backend, "project_parameters", "input_quality_json", t["long_text"], db_name)

    _add_column_if_missing(cursor, backend, "boq_items", "item_code", t["v64"], db_name)
    _add_column_if_missing(cursor, backend, "boq_items", "source_status", f"{t['v64']} DEFAULT 'ESTIMATE'", db_name)
    _add_column_if_missing(cursor, backend, "boq_items", "is_optional", f"{t['int_t']} DEFAULT 0", db_name)
    _add_column_if_missing(cursor, backend, "boq_items", "is_provisional", f"{t['int_t']} DEFAULT 0", db_name)
    _add_column_if_missing(cursor, backend, "boq_items", "updated_at", t["v64"], db_name)

    _add_column_if_missing(cursor, backend, "plan_revisions", "revision_id", t["v128"], db_name)
    _add_column_if_missing(cursor, backend, "plan_revisions", "author", f"{t['v128']} DEFAULT 'Chartered Quantity Surveyor'", db_name)
    _add_column_if_missing(cursor, backend, "plan_revisions", "net_usable_floor_area_m2", f"{t['flt_t']} DEFAULT 0.0", db_name)
    _add_column_if_missing(cursor, backend, "plan_revisions", "external_wall_length_m", f"{t['flt_t']} DEFAULT 0.0", db_name)
    _add_column_if_missing(cursor, backend, "plan_revisions", "wall_thickness_mm", f"{t['flt_t']} DEFAULT 150.0", db_name)
    _add_column_if_missing(cursor, backend, "plan_revisions", "detected_spaces_count", f"{t['int_t']} DEFAULT 0", db_name)
    _add_column_if_missing(cursor, backend, "plan_revisions", "scale_label", f"{t['v32']} DEFAULT '1:100'", db_name)
    _add_column_if_missing(cursor, backend, "plan_revisions", "essential_direct_cost_ghs", f"{t['flt_t']} DEFAULT 0.0", db_name)
    _add_column_if_missing(cursor, backend, "plan_revisions", "essential_direct_cost_usd", f"{t['flt_t']} DEFAULT 0.0", db_name)
    _add_column_if_missing(cursor, backend, "plan_revisions", "contingency_10pct_ghs", f"{t['flt_t']} DEFAULT 0.0", db_name)
    _add_column_if_missing(cursor, backend, "plan_revisions", "contingency_10pct_usd", f"{t['flt_t']} DEFAULT 0.0", db_name)
    _add_column_if_missing(cursor, backend, "plan_revisions", "optional_upgrades_ghs", f"{t['flt_t']} DEFAULT 0.0", db_name)
    _add_column_if_missing(cursor, backend, "plan_revisions", "exchange_rate", f"{t['flt_t']} DEFAULT 16.0", db_name)
    _add_column_if_missing(cursor, backend, "plan_revisions", "cost_per_m2_usd", f"{t['flt_t']} DEFAULT 0.0", db_name)
    _add_column_if_missing(cursor, backend, "plan_revisions", "phase_subtotals_usd_json", t["long_text"], db_name)
    _add_column_if_missing(cursor, backend, "plan_revisions", "total_items_count", f"{t['int_t']} DEFAULT 0", db_name)

    _add_column_if_missing(cursor, backend, "market_prices", "project_id", f"{t['int_t']} DEFAULT 1", db_name)
    _add_column_if_missing(cursor, backend, "market_prices", "item_code", t["v64"], db_name)
    _add_column_if_missing(cursor, backend, "market_prices", "currency", f"{t['v32']} DEFAULT 'GHS'", db_name)
    _add_column_if_missing(cursor, backend, "market_prices", "labour_rate", f"{t['flt_t']} DEFAULT 0.0", db_name)
    _add_column_if_missing(cursor, backend, "market_prices", "equipment_rate", f"{t['flt_t']} DEFAULT 0.0", db_name)
    _add_column_if_missing(cursor, backend, "market_prices", "applicable_tax_rate", f"{t['flt_t']} DEFAULT 0.0", db_name)
    _add_column_if_missing(cursor, backend, "market_prices", "source_url_or_ref", t["v255"], db_name)
    _add_column_if_missing(cursor, backend, "market_prices", "updated_at", t["v64"], db_name)

    _add_column_if_missing(cursor, backend, "procurement_rfqs", "project_id", f"{t['int_t']} DEFAULT 1", db_name)
    _add_column_if_missing(cursor, backend, "procurement_rfqs", "updated_at", t["v64"], db_name)

    _add_column_if_missing(cursor, backend, "purchase_orders", "project_id", f"{t['int_t']} DEFAULT 1", db_name)
    _add_column_if_missing(cursor, backend, "purchase_orders", "item_code", t["v64"], db_name)
    _add_column_if_missing(cursor, backend, "purchase_orders", "currency", f"{t['v32']} DEFAULT 'GHS'", db_name)
    _add_column_if_missing(cursor, backend, "purchase_orders", "updated_at", t["v64"], db_name)

    _add_column_if_missing(cursor, backend, "schedule_tasks", "project_id", f"{t['int_t']} DEFAULT 1", db_name)
    _add_column_if_missing(cursor, backend, "schedule_tasks", "trade", f"{t['v128']} DEFAULT 'General'", db_name)
    _add_column_if_missing(cursor, backend, "schedule_tasks", "dependencies_json", t["long_text"], db_name)
    _add_column_if_missing(cursor, backend, "schedule_tasks", "earned_value_ghs", f"{t['flt_t']} DEFAULT 0.0", db_name)
    _add_column_if_missing(cursor, backend, "schedule_tasks", "actual_cost_ghs", f"{t['flt_t']} DEFAULT 0.0", db_name)
    _add_column_if_missing(cursor, backend, "schedule_tasks", "inspection_checkpoint", t["v255"], db_name)
    _add_column_if_missing(cursor, backend, "schedule_tasks", "milestone_tag", t["v255"], db_name)
    _add_column_if_missing(cursor, backend, "schedule_tasks", "actual_start_date", t["v64"], db_name)
    _add_column_if_missing(cursor, backend, "schedule_tasks", "actual_end_date", t["v64"], db_name)
    _add_column_if_missing(cursor, backend, "schedule_tasks", "updated_at", t["v64"], db_name)

    # --- New domain tables ---
    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS market_price_history (
        id {t['auto_pk']},
        project_id {t['int_t']} DEFAULT 1,
        month_label {t['v64']} NOT NULL,
        cement_bag_ghs {t['flt_t']} NOT NULL,
        steel_tonne_ghs {t['flt_t']} NOT NULL,
        labour_index {t['flt_t']} NOT NULL,
        fx_ghs_usd {t['flt_t']} NOT NULL,
        source_note {t['v255']},
        recorded_at {t['ts']}
    ){t['suffix']};
    """)

    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS boq_revisions (
        id {t['auto_pk']},
        project_id {t['int_t']} NOT NULL,
        item_number {t['v64']} NOT NULL,
        previous_json {t['long_text']},
        new_json {t['long_text']} NOT NULL,
        change_reason {t['v255']},
        changed_by {t['v128']} DEFAULT 'system',
        changed_at {t['ts']},
        FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
    ){t['suffix']};
    """)

    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS suppliers (
        id {t['auto_pk']},
        project_id {t['int_t']} DEFAULT 1,
        supplier_code {t['v64']} NOT NULL,
        name {t['v255']} NOT NULL,
        category {t['v128']},
        location {t['v255']},
        contact_info {t['v255']},
        payment_terms {t['v255']},
        verification_status {t['v64']} DEFAULT 'UNVERIFIED',
        created_at {t['ts']}
    ){t['suffix']};
    """)

    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS goods_received_notes (
        id {t['auto_pk']},
        project_id {t['int_t']} NOT NULL,
        grn_number {t['v128']} UNIQUE NOT NULL,
        po_number {t['v128']},
        item_code {t['v64']} NOT NULL,
        quantity_received {t['flt_t']} NOT NULL,
        unit {t['v64']} NOT NULL,
        received_date {t['v64']} NOT NULL,
        qa_status {t['v64']} DEFAULT 'PASSED',
        received_by {t['v128']} DEFAULT 'Site Storekeeper',
        notes TEXT,
        created_at {t['ts']},
        FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
    ){t['suffix']};
    """)

    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS inventory_items (
        id {t['auto_pk']},
        project_id {t['int_t']} NOT NULL,
        item_code {t['v64']} NOT NULL,
        material_name {t['v255']} NOT NULL,
        unit {t['v64']} NOT NULL,
        expected_consumption {t['flt_t']} DEFAULT 0.0,
        reorder_level {t['flt_t']} DEFAULT 0.0,
        updated_at {t['v64']},
        FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
    ){t['suffix']};
    """)

    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS inventory_transactions (
        id {t['auto_pk']},
        project_id {t['int_t']} NOT NULL,
        item_code {t['v64']} NOT NULL,
        tx_type {t['v32']} NOT NULL,
        quantity {t['flt_t']} NOT NULL,
        reference_no {t['v128']},
        actor {t['v128']} DEFAULT 'Site Storekeeper',
        notes TEXT,
        tx_date {t['v64']} NOT NULL,
        created_at {t['ts']},
        FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
    ){t['suffix']};
    """)

    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS schedule_milestones (
        id {t['auto_pk']},
        project_id {t['int_t']} NOT NULL,
        milestone_date {t['v64']} NOT NULL,
        title {t['v255']} NOT NULL,
        status {t['v64']} DEFAULT 'PLANNED',
        critical {t['int_t']} DEFAULT 1,
        FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
    ){t['suffix']};
    """)

    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS drawing_files (
        id {t['auto_pk']},
        project_id {t['int_t']} DEFAULT 1,
        file_name {t['v255']} NOT NULL,
        storage_key {t['v255']} NOT NULL,
        file_type {t['v32']} NOT NULL,
        file_size_bytes {t['int_t']} NOT NULL,
        total_pages {t['int_t']} DEFAULT 1,
        scale_label {t['v32']} DEFAULT '1:100',
        upload_date {t['v64']} NOT NULL,
        uploaded_by {t['v128']} DEFAULT 'Quantity Surveyor',
        is_baseline {t['int_t']} DEFAULT 0,
        created_at {t['ts']}
    ){t['suffix']};
    """)

    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS drawing_annotations (
        id {t['auto_pk']},
        project_id {t['int_t']} DEFAULT 1,
        file_name {t['v255']} NOT NULL,
        page_number {t['int_t']} NOT NULL,
        annotation_id {t['v128']} NOT NULL,
        sheet_reference {t['v255']} NOT NULL,
        element_category {t['v64']} NOT NULL,
        element_name {t['v255']} NOT NULL,
        dimension_string {t['v255']} NOT NULL,
        extracted_value {t['flt_t']} NOT NULL,
        unit {t['v32']} NOT NULL,
        measurement_method {t['v255']},
        confidence_score {t['flt_t']} DEFAULT 1.0,
        verification_status {t['v64']} DEFAULT 'USER_ENTERED',
        rag_status {t['v32']} DEFAULT 'GREEN',
        notes TEXT,
        polygon_coords_json {t['long_text']},
        updated_by {t['v128']} DEFAULT 'Quantity Surveyor',
        updated_at {t['v64']}
    ){t['suffix']};
    """)

    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS location_regions (
        region_id {t['v32']} PRIMARY KEY,
        name {t['v128']} NOT NULL,
        capital {t['v128']} NOT NULL,
        distance_from_tema_km {t['flt_t']} NOT NULL,
        distance_from_takoradi_km {t['flt_t']} NOT NULL,
        material_cost_index {t['flt_t']} NOT NULL,
        labour_wage_index {t['flt_t']} NOT NULL,
        equipment_hire_index {t['flt_t']} NOT NULL,
        default_selling_price_usd {t['flt_t']} NOT NULL,
        source_reference {t['v255']},
        effective_date {t['v64']},
        verification_status {t['v64']} DEFAULT 'BENCHMARK_ESTIMATE'
    ){t['suffix']};
    """)

    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS location_mmdas (
        mmda_id {t['v64']} PRIMARY KEY,
        region_id {t['v32']} NOT NULL,
        name {t['v255']} NOT NULL,
        category {t['v64']} NOT NULL,
        capital {t['v128']} NOT NULL,
        local_quarry_distance_km {t['flt_t']} DEFAULT 25.0,
        statutory_permit_fee_ghs {t['flt_t']} DEFAULT 35000.0,
        market_land_benchmark_ghs {t['flt_t']} DEFAULT 180000.0,
        haulage_surcharge_pct {t['flt_t']} DEFAULT 0.0,
        source_reference {t['v255']},
        effective_date {t['v64']},
        verification_status {t['v64']} DEFAULT 'BENCHMARK_ESTIMATE',
        FOREIGN KEY (region_id) REFERENCES location_regions(region_id) ON DELETE CASCADE
    ){t['suffix']};
    """)

    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS monte_carlo_configs (
        project_id {t['int_pk']},
        iterations {t['int_t']} DEFAULT 10000,
        random_seed {t['int_t']} DEFAULT 42,
        config_json {t['long_text']} NOT NULL,
        updated_at {t['v64']},
        FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
    ){t['suffix']};
    """)

    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS audit_logs (
        id {t['auto_pk']},
        project_id {t['int_t']},
        domain {t['v64']} NOT NULL,
        action {t['v64']} NOT NULL,
        entity_id {t['v128']},
        actor {t['v128']} DEFAULT 'system',
        details_json {t['long_text']},
        created_at {t['ts']}
    ){t['suffix']};
    """)

    # --- Indexes for query performance and uniqueness ---
    _create_index_if_missing(cursor, backend, "idx_boq_project", "boq_items", "project_id", db_name=db_name)
    _create_index_if_missing(cursor, backend, "idx_boq_proj_item", "boq_items", "project_id, item_number", unique=False, db_name=db_name)
    _create_index_if_missing(cursor, backend, "idx_plan_rev_project", "plan_revisions", "project_id", db_name=db_name)
    _create_index_if_missing(cursor, backend, "idx_market_proj_code", "market_prices", "project_id, item_code", db_name=db_name)
    _create_index_if_missing(cursor, backend, "idx_sched_project", "schedule_tasks", "project_id", db_name=db_name)
    _create_index_if_missing(cursor, backend, "idx_inv_proj_code", "inventory_items", "project_id, item_code", unique=True, db_name=db_name)
    _create_index_if_missing(cursor, backend, "idx_draw_ann_lookup", "drawing_annotations", "project_id, file_name, page_number, annotation_id", unique=True, db_name=db_name)
    _create_index_if_missing(cursor, backend, "idx_draw_file_proj", "drawing_files", "project_id, file_name", unique=True, db_name=db_name)


def migration_003_china_sourcing_table(cursor, backend: str, db_name: str = ""):
    """Add project-scoped table for China CIF vs local sourcing comparison packages."""
    t = _dialect_types(backend)
    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS china_sourcing_packages (
        id {t['auto_pk']},
        project_id {t['int_t']} NOT NULL,
        package_name {t['v255']} NOT NULL,
        origin_hub {t['v255']} NOT NULL,
        quantity_desc {t['v255']} NOT NULL,
        china_fob_usd {t['flt_t']} NOT NULL,
        sea_freight_usd {t['flt_t']} NOT NULL,
        customs_duty_ghs {t['flt_t']} NOT NULL,
        port_clearing_ghs {t['flt_t']} NOT NULL,
        local_haulage_ghs {t['flt_t']} NOT NULL,
        china_landed_total_ghs {t['flt_t']} NOT NULL,
        local_accra_total_ghs {t['flt_t']} NOT NULL,
        lead_time_days {t['int_t']} DEFAULT 50,
        procurement_window {t['v255']},
        risk_mitigation TEXT,
        quote_status {t['v64']} DEFAULT 'ESTIMATE',
        FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
    ){t['suffix']};
    """)
    _create_index_if_missing(cursor, backend, "idx_china_pkg_proj", "china_sourcing_packages", "project_id", db_name=db_name)


MIGRATIONS: List[Tuple[str, str, Callable]] = [
    ("001", "initial_schema", migration_001_initial_schema),
    ("002", "operational_persistence", migration_002_operational_persistence),
    ("003", "china_sourcing_table", migration_003_china_sourcing_table),
]


def apply_migrations(conn, backend: str, db_name: str = "") -> List[str]:
    """Ensure `schema_migrations` exists and apply all pending migrations transactionally."""
    t = _dialect_types(backend)
    cursor = conn.cursor()
    cursor.execute(f"""
    CREATE TABLE IF NOT EXISTS schema_migrations (
        version {t['v64']} PRIMARY KEY,
        name {t['v255']} NOT NULL,
        applied_at {t['ts']}
    ){t['suffix']};
    """)
    cursor.execute("SELECT version FROM schema_migrations;")
    applied = {r["version"] for r in cursor.fetchall()}

    newly_applied: List[str] = []
    ph = "%s" if backend == "mysql" else "?"
    for version, name, fn in MIGRATIONS:
        if version in applied:
            continue
        fn(cursor, backend, db_name=db_name)
        cursor.execute(
            f"INSERT INTO schema_migrations (version, name, applied_at) VALUES ({ph}, {ph}, {ph});",
            (version, name, datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        )
        newly_applied.append(f"{version}_{name}")
    return newly_applied
