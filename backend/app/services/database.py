"""
Database Management Service for ApataIQ
ApataIQ — Intelligent Construction QS & Real Estate Feasibility System
Project: Augustus Frimpong Residential Development — Greater Accra, Ghana

Provides persistent relational storage (SQLite 3 or MySQL via PyMySQL)
for project parameters, 20-column BOQ items, architectural plan revisions,
procurement RFQs, purchase orders, market prices, and construction schedule tasks.
"""

import os
import re
import json
import sqlite3
import datetime
from contextlib import contextmanager
from urllib.parse import urlparse, unquote
from typing import Dict, Any, List, Optional

try:
    import pymysql
    import pymysql.cursors
    HAS_PYMYSQL = True
except ImportError:
    pymysql = None
    HAS_PYMYSQL = False


def parse_mysql_url(url: str) -> Dict[str, Any]:
    """Parse a mysql:// or mysql+pymysql:// connection URL into config fields."""
    parsed = urlparse(url)
    if not parsed.scheme.startswith("mysql"):
        raise ValueError("Database URL must use a mysql:// or mysql+pymysql:// scheme.")
    return {
        "host": parsed.hostname or "127.0.0.1",
        "port": int(parsed.port or 3306),
        "user": unquote(parsed.username or "root"),
        "password": unquote(parsed.password or ""),
        "database": parsed.path.lstrip("/") or "apataiq",
    }


def _sanitize_identifier(name: str) -> str:
    """Validate SQL identifier (database or table name) to prevent injection."""
    if not name or not re.fullmatch(r"[A-Za-z0-9_]+", name):
        raise ValueError(f"Invalid SQL identifier: {name!r}")
    return name


class DatabaseEngine:
    TABLES = [
        "projects",
        "project_parameters",
        "boq_items",
        "plan_revisions",
        "market_prices",
        "procurement_rfqs",
        "purchase_orders",
        "schedule_tasks",
    ]

    def __init__(
        self,
        db_path: Optional[str] = None,
        mysql_config: Optional[Dict[str, Any]] = None,
        auto_init: bool = True,
    ):
        self.default_sqlite_path = self._resolve_default_sqlite_path()
        self.db_path = db_path or self.default_sqlite_path
        self.mysql_config: Optional[Dict[str, Any]] = None
        self.backend = "sqlite"

        if mysql_config is not None:
            self._set_mysql_config(mysql_config)
        elif db_path is None:
            env_mysql = self._load_mysql_config_from_env()
            if env_mysql is not None:
                self._set_mysql_config(env_mysql)

        if auto_init:
            self._init_database()

    @staticmethod
    def _resolve_default_sqlite_path() -> str:
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        data_dir = os.path.join(base_dir, "data")
        os.makedirs(data_dir, exist_ok=True)
        return os.path.join(data_dir, "apataiq.db")

    @staticmethod
    def _load_mysql_config_from_env() -> Optional[Dict[str, Any]]:
        """Read MySQL connection parameters from environment variables if configured."""
        db_backend = os.environ.get("DB_BACKEND", "").strip().lower()
        if db_backend == "sqlite":
            return None

        db_url = os.environ.get("MYSQL_URL") or os.environ.get("DATABASE_URL")
        if db_url and db_url.strip().lower().startswith("mysql"):
            return parse_mysql_url(db_url.strip())

        mysql_host = os.environ.get("MYSQL_HOST", "").strip()
        if mysql_host or db_backend == "mysql":
            return {
                "host": mysql_host or "127.0.0.1",
                "port": int(os.environ.get("MYSQL_PORT", "3306")),
                "user": os.environ.get("MYSQL_USER", "root"),
                "password": os.environ.get("MYSQL_PASSWORD", ""),
                "database": os.environ.get("MYSQL_DATABASE", "apataiq"),
            }
        return None

    def _set_mysql_config(self, cfg: Dict[str, Any]):
        if not HAS_PYMYSQL:
            raise RuntimeError("PyMySQL is not installed. Run `pip install pymysql`.")
        db_name = _sanitize_identifier(cfg.get("database") or "apataiq")
        self.mysql_config = {
            "host": cfg.get("host") or "127.0.0.1",
            "port": int(cfg.get("port") or 3306),
            "user": cfg.get("user") or "root",
            "password": cfg.get("password") or "",
            "database": db_name,
            "connect_timeout": int(cfg.get("connect_timeout") or 10),
        }
        self.backend = "mysql"

    @property
    def placeholder(self) -> str:
        return "%s" if self.backend == "mysql" else "?"

    def _sql(self, query: str) -> str:
        """Adapt `?` placeholders to `%s` when running against MySQL."""
        if self.backend == "mysql":
            return query.replace("?", "%s")
        return query

    def _execute(self, cursor, query: str, params: Any = ()):
        return cursor.execute(self._sql(query), params)

    @staticmethod
    def test_mysql_connection(cfg: Dict[str, Any]) -> Dict[str, Any]:
        """Verify MySQL server connectivity and check whether target database exists."""
        if not HAS_PYMYSQL:
            raise RuntimeError("PyMySQL is not installed. Run `pip install pymysql`.")
        host = cfg.get("host") or "127.0.0.1"
        port = int(cfg.get("port") or 3306)
        user = cfg.get("user") or "root"
        password = cfg.get("password") or ""
        database = _sanitize_identifier(cfg.get("database") or "apataiq")
        timeout = int(cfg.get("connect_timeout") or 10)

        conn = pymysql.connect(
            host=host,
            port=port,
            user=user,
            password=password,
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
            connect_timeout=timeout,
        )
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT VERSION() AS version;")
                version = cur.fetchone()["version"]
                cur.execute("SHOW DATABASES LIKE %s;", (database,))
                db_exists = cur.fetchone() is not None
            return {
                "connected": True,
                "host": host,
                "port": port,
                "user": user,
                "database": database,
                "database_exists": db_exists,
                "server_version": version,
            }
        finally:
            conn.close()

    @staticmethod
    def ensure_mysql_database_exists(cfg: Dict[str, Any]):
        """Create the MySQL schema if it does not already exist."""
        if not HAS_PYMYSQL:
            raise RuntimeError("PyMySQL is not installed. Run `pip install pymysql`.")
        database = _sanitize_identifier(cfg.get("database") or "apataiq")
        conn = pymysql.connect(
            host=cfg.get("host") or "127.0.0.1",
            port=int(cfg.get("port") or 3306),
            user=cfg.get("user") or "root",
            password=cfg.get("password") or "",
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
            connect_timeout=int(cfg.get("connect_timeout") or 10),
        )
        try:
            with conn.cursor() as cur:
                cur.execute(
                    f"CREATE DATABASE IF NOT EXISTS `{database}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
                )
            conn.commit()
        finally:
            conn.close()

    def connect_mysql(
        self,
        mysql_config: Dict[str, Any],
        create_database: bool = True,
        auto_seed: bool = True,
    ) -> Dict[str, Any]:
        """Switch active backend to MySQL, initialize schema, and optionally seed."""
        if create_database:
            self.ensure_mysql_database_exists(mysql_config)
        self._set_mysql_config(mysql_config)
        self._init_database(auto_seed=auto_seed)
        return self.get_database_status()

    def connect_sqlite(self, db_path: Optional[str] = None, auto_seed: bool = True) -> Dict[str, Any]:
        """Switch active backend back to SQLite and initialize schema."""
        self.mysql_config = None
        self.backend = "sqlite"
        self.db_path = db_path or self.default_sqlite_path
        db_dir = os.path.dirname(os.path.abspath(self.db_path))
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        self._init_database(auto_seed=auto_seed)
        return self.get_database_status()

    def get_connection_config(self) -> Dict[str, Any]:
        """Return active backend configuration with sensitive credentials masked."""
        if self.backend == "mysql" and self.mysql_config:
            return {
                "backend": "mysql",
                "host": self.mysql_config["host"],
                "port": self.mysql_config["port"],
                "user": self.mysql_config["user"],
                "database": self.mysql_config["database"],
                "password_configured": bool(self.mysql_config.get("password")),
                "pymysql_installed": HAS_PYMYSQL,
                "supported_env_vars": [
                    "DB_BACKEND",
                    "DATABASE_URL",
                    "MYSQL_URL",
                    "MYSQL_HOST",
                    "MYSQL_PORT",
                    "MYSQL_USER",
                    "MYSQL_PASSWORD",
                    "MYSQL_DATABASE",
                ],
            }
        return {
            "backend": "sqlite",
            "database_path": self.db_path,
            "pymysql_installed": HAS_PYMYSQL,
            "supported_env_vars": [
                "DB_BACKEND",
                "DATABASE_URL",
                "MYSQL_URL",
                "MYSQL_HOST",
                "MYSQL_PORT",
                "MYSQL_USER",
                "MYSQL_PASSWORD",
                "MYSQL_DATABASE",
            ],
        }

    @contextmanager
    def get_connection(self):
        """Yield a thread-safe database connection and commit/rollback cleanly."""
        if self.backend == "mysql":
            if not self.mysql_config:
                raise RuntimeError("MySQL backend selected without configuration.")
            conn = pymysql.connect(
                host=self.mysql_config["host"],
                port=self.mysql_config["port"],
                user=self.mysql_config["user"],
                password=self.mysql_config["password"],
                database=self.mysql_config["database"],
                charset="utf8mb4",
                cursorclass=pymysql.cursors.DictCursor,
                connect_timeout=self.mysql_config.get("connect_timeout", 10),
                autocommit=False,
            )
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()
        else:
            conn = sqlite3.connect(self.db_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA foreign_keys=ON;")
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def _init_database(self, auto_seed: bool = True):
        """Create all required tables if they do not exist."""
        is_mysql = self.backend == "mysql"
        auto_pk = "INT AUTO_INCREMENT PRIMARY KEY" if is_mysql else "INTEGER PRIMARY KEY AUTOINCREMENT"
        int_pk = "INT PRIMARY KEY" if is_mysql else "INTEGER PRIMARY KEY"
        int_t = "INT" if is_mysql else "INTEGER"
        flt_t = "DOUBLE" if is_mysql else "REAL"
        long_text = "LONGTEXT" if is_mysql else "TEXT"
        v64 = "VARCHAR(64)" if is_mysql else "TEXT"
        v128 = "VARCHAR(128)" if is_mysql else "TEXT"
        v255 = "VARCHAR(255)" if is_mysql else "TEXT"
        table_suffix = " ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci" if is_mysql else ""

        with self.get_connection() as conn:
            cursor = conn.cursor()

            # 1. Projects Table
            cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS projects (
                id {auto_pk},
                client_name {v255} NOT NULL,
                project_name {v255} NOT NULL,
                property_type {v255} NOT NULL,
                location {v255} NOT NULL,
                region_id {v64} DEFAULT 'GAR',
                region_name {v128} DEFAULT 'Greater Accra',
                mmda_id {v64} DEFAULT 'AMA',
                mmda_name {v255} DEFAULT 'Accra Metropolitan Assembly',
                gross_floor_area_m2 {flt_t} DEFAULT 245.8,
                units_count {int_t} DEFAULT 1,
                construction_start {v64} DEFAULT '2026-11-30',
                construction_completion {v64} DEFAULT '2027-05-30',
                construction_duration_months {int_t} DEFAULT 6,
                holding_period_months {int_t} DEFAULT 3,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ){table_suffix};
            """)

            # 2. Project Parameters Table
            cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS project_parameters (
                project_id {int_pk},
                exchange_rate_ghs_usd {flt_t} DEFAULT 16.00,
                budget_exchange_rate {flt_t} DEFAULT 16.00,
                expected_selling_price_usd {flt_t} DEFAULT 230000.0,
                construction_cost_ghs {flt_t} DEFAULT 1529876.25,
                contingency_rate {flt_t} DEFAULT 0.10,
                land_acquisition_cost_ghs {flt_t} DEFAULT 180000.0,
                equity_contribution_ghs {flt_t} DEFAULT 500000.0,
                loan_amount_ghs {flt_t} DEFAULT 845200.0,
                loan_origination_fee_rate {flt_t} DEFAULT 0.02,
                sales_commission_rate {flt_t} DEFAULT 0.05,
                legal_and_closing_rate {flt_t} DEFAULT 0.03,
                marketing_cost_ghs {flt_t} DEFAULT 25000.0,
                statutory_permits_ghs {flt_t} DEFAULT 45000.0,
                professional_fees_ghs {flt_t} DEFAULT 45000.0,
                profit_tax_rate {flt_t} DEFAULT 0.15,
                annual_borrowing_rate {flt_t} DEFAULT 0.25,
                financing_structure {v64} DEFAULT 'B',
                debt_financing_ratio {flt_t} DEFAULT 0.65,
                china_sourcing_enabled {int_t} DEFAULT 0,
                painting_specification {v64} DEFAULT 'UPPER_MIDRANGE',
                painting_rate_per_m2_ghs {flt_t} DEFAULT 65.0,
                utilities_specification {v64} DEFAULT 'STANDARD',
                temporary_utilities_ghs {flt_t} DEFAULT 25000.0,
                permanent_utilities_ghs {flt_t} DEFAULT 65000.0,
                location_composite_factor {flt_t} DEFAULT 1.000,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            ){table_suffix};
            """)

            # 3. BOQ Items Table (20 Columns)
            cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS boq_items (
                id {auto_pk},
                project_id {int_t},
                item_number {v64} NOT NULL,
                phase {v255} NOT NULL,
                description TEXT NOT NULL,
                material_spec TEXT,
                unit {v64} NOT NULL,
                quantity {flt_t} NOT NULL,
                material_unit_cost {flt_t} DEFAULT 0.0,
                labour_unit_cost {flt_t} DEFAULT 0.0,
                equipment_unit_cost {flt_t} DEFAULT 0.0,
                transport_cost {flt_t} DEFAULT 0.0,
                total_unit_rate {flt_t} NOT NULL,
                total_cost_ghs {flt_t} NOT NULL,
                total_cost_usd {flt_t} NOT NULL,
                supplier {v255},
                price_source {v255},
                confidence {v64} DEFAULT 'GREEN',
                procurement_status {v64} DEFAULT 'Uncommitted',
                actual_spent {flt_t} DEFAULT 0.0,
                variance {flt_t} DEFAULT 0.0,
                remarks TEXT,
                is_china_sourced {int_t} DEFAULT 0,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            ){table_suffix};
            """)

            # 4. Plan Revisions & History Snapshots Table
            cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS plan_revisions (
                id {auto_pk},
                project_id {int_t},
                revision_tag {v128} UNIQUE NOT NULL,
                plan_name {v255} NOT NULL,
                file_type {v64} DEFAULT 'PDF',
                gross_floor_area_m2 {flt_t} NOT NULL,
                grand_total_budget_ghs {flt_t} NOT NULL,
                grand_total_budget_usd {flt_t} NOT NULL,
                cost_per_m2_ghs {flt_t} NOT NULL,
                upload_timestamp {v64} NOT NULL,
                is_active_baseline {int_t} DEFAULT 0,
                notes TEXT,
                phase_subtotals_json {long_text},
                boq_snapshot_json {long_text},
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            ){table_suffix};
            """)

            # 5. Market Prices Historical Database
            cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS market_prices (
                id {auto_pk},
                material_name {v255} NOT NULL,
                category {v128} NOT NULL,
                specification TEXT,
                supplier {v255} NOT NULL,
                location {v255} NOT NULL,
                region_id {v64} DEFAULT 'GAR',
                unit {v64} NOT NULL,
                min_price {flt_t} NOT NULL,
                median_price {flt_t} NOT NULL,
                max_price {flt_t} NOT NULL,
                selected_price {flt_t} NOT NULL,
                transport_cost {flt_t} DEFAULT 0.0,
                last_verified_date {v64} NOT NULL,
                verification_status {v64} DEFAULT 'VERIFIED_QUOTATION'
            ){table_suffix};
            """)

            # 6. Procurement RFQs Table
            cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS procurement_rfqs (
                id {auto_pk},
                rfq_id {v128} UNIQUE NOT NULL,
                material_category {v128} NOT NULL,
                item_description TEXT NOT NULL,
                required_quantity {flt_t} NOT NULL,
                unit {v64} NOT NULL,
                recommended_supplier {v255} NOT NULL,
                savings_ghs {flt_t} DEFAULT 0.0,
                status {v64} DEFAULT 'EVALUATED',
                suppliers_json {long_text} NOT NULL
            ){table_suffix};
            """)

            # 7. Purchase Orders Table
            cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS purchase_orders (
                id {auto_pk},
                po_number {v128} UNIQUE NOT NULL,
                supplier_name {v255} NOT NULL,
                item_description TEXT NOT NULL,
                quantity {flt_t} NOT NULL,
                unit {v64} NOT NULL,
                unit_price_ghs {flt_t} NOT NULL,
                total_amount_ghs {flt_t} NOT NULL,
                total_amount_usd {flt_t} NOT NULL,
                issue_date {v64} NOT NULL,
                expected_delivery_date {v64} NOT NULL,
                status {v64} NOT NULL,
                payment_terms {v255} NOT NULL
            ){table_suffix};
            """)

            # 8. Schedule Tasks Table
            cursor.execute(f"""
            CREATE TABLE IF NOT EXISTS schedule_tasks (
                id {auto_pk},
                task_id {v128} UNIQUE NOT NULL,
                task_name {v255} NOT NULL,
                wbs_code {v64} NOT NULL,
                start_date {v64} NOT NULL,
                end_date {v64} NOT NULL,
                duration_days {int_t} NOT NULL,
                progress_pct {flt_t} DEFAULT 0.0,
                is_critical {int_t} DEFAULT 0,
                assigned_contractor {v255} NOT NULL,
                budget_ghs {flt_t} NOT NULL
            ){table_suffix};
            """)

        if auto_seed:
            self._seed_default_data_if_needed()

    def _seed_default_data_if_needed(self):
        """Seed default Augustus Frimpong development project and baseline parameters."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) as cnt FROM projects;")
            if cursor.fetchone()["cnt"] == 0:
                cursor.execute("""
                INSERT INTO projects (
                    id, client_name, project_name, property_type, location,
                    region_id, region_name, mmda_id, mmda_name, gross_floor_area_m2,
                    units_count, construction_start, construction_completion,
                    construction_duration_months, holding_period_months
                ) VALUES (
                    1, 'Augustus Frimpong', 'Augustus Frimpong Residential Development',
                    'Two-storey residential development', 'Accra Metropolitan Assembly (AMA), Greater Accra, Ghana',
                    'GAR', 'Greater Accra', 'AMA', 'Accra Metropolitan Assembly',
                    245.8, 1, '2026-11-30', '2027-05-30', 6, 3
                );
                """)

                cursor.execute("""
                INSERT INTO project_parameters (
                    project_id, exchange_rate_ghs_usd, budget_exchange_rate,
                    expected_selling_price_usd, construction_cost_ghs, contingency_rate,
                    land_acquisition_cost_ghs, equity_contribution_ghs, loan_amount_ghs,
                    annual_borrowing_rate, financing_structure, china_sourcing_enabled,
                    painting_specification, utilities_specification, location_composite_factor
                ) VALUES (
                    1, 16.00, 16.00, 230000.0, 1529876.25, 0.10,
                    180000.0, 500000.0, 845200.0, 0.25, 'B', 0,
                    'UPPER_MIDRANGE', 'STANDARD', 1.000
                );
                """)

            cursor.execute("SELECT COUNT(*) as cnt FROM boq_items;")
            need_seed = (cursor.fetchone()["cnt"] == 0)

        if need_seed:
            self.seed_all_modules(project_id=1)

    def seed_all_modules(self, project_id: int = 1):
        """Populate initial baseline dataset across BOQ, RFQs, POs, schedule and market prices."""
        try:
            from .qs_engine import QuantitySurveyingEngine
            from .market_price_engine import MarketPriceEngine
            from .procurement_engine import ProcurementEngine
            from .scheduling_engine import SchedulingEngine
            from .history_engine import HistoryEngine

            # Ensure project record exists
            with self.get_connection() as conn:
                cursor = conn.cursor()
                self._execute(cursor, "SELECT COUNT(*) as cnt FROM projects WHERE id = ?;", (project_id,))
                if cursor.fetchone()["cnt"] == 0:
                    self._execute(
                        cursor,
                        """
                        INSERT INTO projects (
                            id, client_name, project_name, property_type, location,
                            region_id, region_name, mmda_id, mmda_name, gross_floor_area_m2,
                            units_count, construction_start, construction_completion,
                            construction_duration_months, holding_period_months
                        ) VALUES (?, 'Augustus Frimpong', 'Augustus Frimpong Residential Development',
                            'Two-storey residential development', 'Accra Metropolitan Assembly (AMA), Greater Accra, Ghana',
                            'GAR', 'Greater Accra', 'AMA', 'Accra Metropolitan Assembly',
                            245.8, 1, '2026-11-30', '2027-05-30', 6, 3);
                        """,
                        (project_id,),
                    )
                    self._execute(
                        cursor,
                        """
                        INSERT INTO project_parameters (
                            project_id, exchange_rate_ghs_usd, budget_exchange_rate,
                            expected_selling_price_usd, construction_cost_ghs, contingency_rate,
                            land_acquisition_cost_ghs, equity_contribution_ghs, loan_amount_ghs,
                            annual_borrowing_rate, financing_structure, china_sourcing_enabled,
                            painting_specification, utilities_specification, location_composite_factor
                        ) VALUES (?, 16.00, 16.00, 230000.0, 1529876.25, 0.10,
                            180000.0, 500000.0, 845200.0, 0.25, 'B', 0,
                            'UPPER_MIDRANGE', 'STANDARD', 1.000);
                        """,
                        (project_id,),
                    )

            # 1. Seed BOQ
            qs = QuantitySurveyingEngine()
            boq = qs.generate_detailed_boq()
            self.save_boq_items(project_id, boq["items"])

            # 2. Seed Revisions
            hist = HistoryEngine()
            for snap in hist.list_snapshots():
                snap_dict = snap if isinstance(snap, dict) else snap.model_dump()
                self.save_plan_revision(project_id, snap_dict)

            # 3. Seed Market Prices
            mpe = MarketPriceEngine()
            with self.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("DELETE FROM market_prices WHERE id > 0;")
                for p in mpe.list_all_prices():
                    self._execute(
                        cursor,
                        """
                        INSERT INTO market_prices (
                            material_name, category, specification, supplier, location,
                            region_id, unit, min_price, median_price, max_price,
                            selected_price, transport_cost, last_verified_date, verification_status
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            p.get("material_name", ""),
                            p.get("category", ""),
                            p.get("specification", ""),
                            p.get("supplier", ""),
                            p.get("location", ""),
                            "GAR",
                            p.get("unit", ""),
                            float(p.get("min_market_price", 0.0)),
                            float(p.get("median_market_price", 0.0)),
                            float(p.get("max_market_price", 0.0)),
                            float(p.get("selected_price", 0.0)),
                            float(p.get("transportation_cost", 0.0)),
                            p.get("price_date", ""),
                            p.get("verification_status", "VERIFIED_QUOTATION"),
                        ),
                    )

                # 4. Seed RFQs & Purchase Orders
                pe = ProcurementEngine()
                cursor.execute("DELETE FROM procurement_rfqs WHERE id > 0;")
                for rfq in pe.get_rfq_comparisons():
                    self._execute(
                        cursor,
                        """
                        INSERT INTO procurement_rfqs (rfq_id, material_category, item_description, required_quantity, unit, recommended_supplier, savings_ghs, status, suppliers_json)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            rfq.rfq_id, rfq.material_category, rfq.item_description, rfq.required_quantity,
                            rfq.unit, rfq.recommended_supplier, rfq.savings_ghs, rfq.status,
                            json.dumps([s if isinstance(s, dict) else s.model_dump() for s in rfq.suppliers]),
                        ),
                    )

                cursor.execute("DELETE FROM purchase_orders WHERE id > 0;")
                for po in pe.get_purchase_orders():
                    self._execute(
                        cursor,
                        """
                        INSERT INTO purchase_orders (po_number, supplier_name, item_description, quantity, unit, unit_price_ghs, total_amount_ghs, total_amount_usd, issue_date, expected_delivery_date, status, payment_terms)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            po.po_number, po.supplier_name, po.item_description, po.quantity, po.unit,
                            po.unit_price_ghs, po.total_amount_ghs, po.total_amount_usd, po.issue_date,
                            po.expected_delivery_date, po.status, po.payment_terms,
                        ),
                    )

                # 5. Seed Schedule Tasks
                se = SchedulingEngine()
                full_sched = se.get_full_schedule()
                cursor.execute("DELETE FROM schedule_tasks WHERE id > 0;")
                for task in full_sched.get("tasks", []):
                    self._execute(
                        cursor,
                        """
                        INSERT INTO schedule_tasks (task_id, task_name, wbs_code, start_date, end_date, duration_days, progress_pct, is_critical, assigned_contractor, budget_ghs)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            task.get("task_id", ""), task.get("task_name", ""), task.get("wbs_code", ""),
                            task.get("start_date", ""), task.get("end_date", ""), task.get("duration_days", 0),
                            task.get("progress_pct", 0.0), 1 if task.get("is_critical") else 0,
                            task.get("contractor", ""), task.get("budget_ghs", 0.0),
                        ),
                    )
        except Exception as e:
            print(f"[DatabaseEngine] Warning during seed: {e}")

    # -------------------------------------------------------------
    # PROJECT & PARAMETERS CRUD
    # -------------------------------------------------------------
    def get_project_inputs(self, project_id: int = 1) -> Dict[str, Any]:
        """Fetch joined project and parameter record."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(
                cursor,
                """
                SELECT p.*, pp.*
                FROM projects p
                LEFT JOIN project_parameters pp ON p.id = pp.project_id
                WHERE p.id = ?;
                """,
                (project_id,),
            )
            row = cursor.fetchone()
            if row:
                d = dict(row)
                d["china_sourcing_enabled"] = bool(d.get("china_sourcing_enabled", 0))
                return d
            return {}

    def update_project_parameters(self, project_id: int, updates: Dict[str, Any]) -> bool:
        """Update fields in project or project_parameters tables."""
        if not updates:
            return True

        project_fields = {
            "client_name", "project_name", "property_type", "location",
            "region_id", "region_name", "mmda_id", "mmda_name",
            "gross_floor_area_m2", "units_count", "construction_start",
            "construction_completion", "construction_duration_months",
            "holding_period_months",
        }
        param_fields = {
            "exchange_rate_ghs_usd", "budget_exchange_rate", "expected_selling_price_usd",
            "construction_cost_ghs", "contingency_rate", "land_acquisition_cost_ghs",
            "equity_contribution_ghs", "loan_amount_ghs", "loan_origination_fee_rate",
            "sales_commission_rate", "legal_and_closing_rate", "marketing_cost_ghs",
            "statutory_permits_ghs", "professional_fees_ghs", "profit_tax_rate",
            "annual_borrowing_rate", "financing_structure", "debt_financing_ratio",
            "china_sourcing_enabled", "painting_specification", "painting_rate_per_m2_ghs",
            "utilities_specification", "temporary_utilities_ghs", "permanent_utilities_ghs",
            "location_composite_factor",
        }

        with self.get_connection() as conn:
            cursor = conn.cursor()
            p_updates = {k: v for k, v in updates.items() if k in project_fields}
            param_updates = {k: v for k, v in updates.items() if k in param_fields}

            if "china_sourcing_enabled" in param_updates:
                param_updates["china_sourcing_enabled"] = 1 if param_updates["china_sourcing_enabled"] else 0

            if p_updates:
                p_updates["updated_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                set_clause = ", ".join([f"{k} = ?" for k in p_updates.keys()])
                self._execute(cursor, f"UPDATE projects SET {set_clause} WHERE id = ?;", list(p_updates.values()) + [project_id])

            if param_updates:
                param_updates["updated_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                set_clause = ", ".join([f"{k} = ?" for k in param_updates.keys()])
                self._execute(cursor, f"UPDATE project_parameters SET {set_clause} WHERE project_id = ?;", list(param_updates.values()) + [project_id])

            return True

    # -------------------------------------------------------------
    # BOQ PERSISTENCE CRUD
    # -------------------------------------------------------------
    def save_boq_items(self, project_id: int, items: List[Dict[str, Any]]):
        """Replace all BOQ items for a given project."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(cursor, "DELETE FROM boq_items WHERE project_id = ?;", (project_id,))
            for item in items:
                self._execute(
                    cursor,
                    """
                    INSERT INTO boq_items (
                        project_id, item_number, phase, description, material_spec,
                        unit, quantity, material_unit_cost, labour_unit_cost, equipment_unit_cost,
                        transport_cost, total_unit_rate, total_cost_ghs, total_cost_usd,
                        supplier, price_source, confidence, procurement_status, actual_spent,
                        variance, remarks, is_china_sourced
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        project_id,
                        str(item.get("item_number", "")),
                        item.get("phase", ""),
                        item.get("description", ""),
                        item.get("material_spec", ""),
                        item.get("unit", ""),
                        float(item.get("quantity", 0.0)),
                        float(item.get("material_unit_cost", 0.0)),
                        float(item.get("labour_unit_cost", 0.0)),
                        float(item.get("equipment_unit_cost", 0.0)),
                        float(item.get("transport_cost", 0.0)),
                        float(item.get("total_unit_rate", 0.0)),
                        float(item.get("total_cost_ghs", 0.0)),
                        float(item.get("total_cost_usd", 0.0)),
                        item.get("supplier", ""),
                        item.get("price_source", ""),
                        item.get("confidence", "GREEN"),
                        item.get("procurement_status", "Uncommitted"),
                        float(item.get("actual_spent", 0.0)),
                        float(item.get("variance", 0.0)),
                        item.get("remarks", ""),
                        1 if item.get("is_china_sourced") else 0,
                    ),
                )

    def get_boq_items(self, project_id: int = 1) -> List[Dict[str, Any]]:
        """Retrieve stored BOQ line items."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(cursor, "SELECT * FROM boq_items WHERE project_id = ? ORDER BY id ASC;", (project_id,))
            return [dict(row) for row in cursor.fetchall()]

    # -------------------------------------------------------------
    # PLAN REVISIONS & AUDIT TRAIL CRUD
    # -------------------------------------------------------------
    def save_plan_revision(self, project_id: int, rev: Dict[str, Any]):
        """Insert or update a plan revision audit record."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if rev.get("is_active_baseline"):
                self._execute(cursor, "UPDATE plan_revisions SET is_active_baseline = 0 WHERE project_id = ?;", (project_id,))

            params = (
                project_id,
                rev.get("revision_tag"),
                rev.get("plan_name"),
                rev.get("file_type", "PDF"),
                float(rev.get("gross_floor_area_m2", 0.0)),
                float(rev.get("grand_total_budget_ghs", 0.0)),
                float(rev.get("grand_total_budget_usd", 0.0)),
                float(rev.get("cost_per_m2_ghs", 0.0)),
                rev.get("upload_timestamp", datetime.datetime.now().strftime("%Y-%m-%d %H:%M")),
                1 if rev.get("is_active_baseline") else 0,
                rev.get("notes", ""),
                json.dumps(rev.get("phase_subtotals_ghs", {})),
                json.dumps(rev.get("boq_data", {})),
            )

            if self.backend == "mysql":
                self._execute(
                    cursor,
                    """
                    INSERT INTO plan_revisions (
                        project_id, revision_tag, plan_name, file_type, gross_floor_area_m2,
                        grand_total_budget_ghs, grand_total_budget_usd, cost_per_m2_ghs,
                        upload_timestamp, is_active_baseline, notes, phase_subtotals_json, boq_snapshot_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON DUPLICATE KEY UPDATE
                        project_id = VALUES(project_id),
                        plan_name = VALUES(plan_name),
                        file_type = VALUES(file_type),
                        gross_floor_area_m2 = VALUES(gross_floor_area_m2),
                        grand_total_budget_ghs = VALUES(grand_total_budget_ghs),
                        grand_total_budget_usd = VALUES(grand_total_budget_usd),
                        cost_per_m2_ghs = VALUES(cost_per_m2_ghs),
                        upload_timestamp = VALUES(upload_timestamp),
                        is_active_baseline = VALUES(is_active_baseline),
                        notes = VALUES(notes),
                        phase_subtotals_json = VALUES(phase_subtotals_json),
                        boq_snapshot_json = VALUES(boq_snapshot_json);
                    """,
                    params,
                )
            else:
                self._execute(
                    cursor,
                    """
                    INSERT OR REPLACE INTO plan_revisions (
                        project_id, revision_tag, plan_name, file_type, gross_floor_area_m2,
                        grand_total_budget_ghs, grand_total_budget_usd, cost_per_m2_ghs,
                        upload_timestamp, is_active_baseline, notes, phase_subtotals_json, boq_snapshot_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    params,
                )

    def list_plan_revisions(self, project_id: int = 1) -> List[Dict[str, Any]]:
        """List all chronological plan revisions for a project."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(
                cursor,
                """
                SELECT id, project_id, revision_tag, plan_name, file_type, gross_floor_area_m2,
                       grand_total_budget_ghs, grand_total_budget_usd, cost_per_m2_ghs,
                       upload_timestamp, is_active_baseline, notes
                FROM plan_revisions
                WHERE project_id = ?
                ORDER BY id ASC;
                """,
                (project_id,),
            )
            revisions = []
            for row in cursor.fetchall():
                r = dict(row)
                r["is_active_baseline"] = bool(r["is_active_baseline"])
                revisions.append(r)
            return revisions

    # -------------------------------------------------------------
    # SQLITE <-> MYSQL MIGRATION
    # -------------------------------------------------------------
    def migrate_from_sqlite(self, source_db_path: Optional[str] = None, overwrite: bool = True) -> Dict[str, int]:
        """Copy all table records from a SQLite database into the active database."""
        src_path = source_db_path or self.db_path or self.default_sqlite_path
        if not os.path.exists(src_path):
            raise FileNotFoundError(f"Source SQLite database not found at: {src_path}")

        src_conn = sqlite3.connect(src_path)
        src_conn.row_factory = sqlite3.Row
        migrated_counts: Dict[str, int] = {}

        try:
            src_cur = src_conn.cursor()
            with self.get_connection() as dest_conn:
                dest_cur = dest_conn.cursor()
                if overwrite:
                    # Delete child tables before parent tables to satisfy FK constraints
                    for tbl in reversed(self.TABLES):
                        dest_cur.execute(f"DELETE FROM {tbl};")

                for tbl in self.TABLES:
                    src_cur.execute(f"SELECT * FROM {tbl};")
                    rows = [dict(r) for r in src_cur.fetchall()]
                    if not rows:
                        migrated_counts[tbl] = 0
                        continue

                    cols = list(rows[0].keys())
                    col_list = ", ".join(cols)
                    placeholders = ", ".join(["?" for _ in cols])
                    insert_sql = f"INSERT INTO {tbl} ({col_list}) VALUES ({placeholders});"
                    for row in rows:
                        self._execute(dest_cur, insert_sql, [row[c] for c in cols])
                    migrated_counts[tbl] = len(rows)
        finally:
            src_conn.close()

        return migrated_counts

    # -------------------------------------------------------------
    # DATABASE STATUS & BACKUP
    # -------------------------------------------------------------
    def get_database_status(self) -> Dict[str, Any]:
        """Return statistics on database tables, row counts, and size."""
        counts = {}
        size_kb = 0.0

        with self.get_connection() as conn:
            cursor = conn.cursor()
            for tbl in self.TABLES:
                try:
                    cursor.execute(f"SELECT COUNT(*) as c FROM {tbl};")
                    counts[tbl] = cursor.fetchone()["c"]
                except Exception:
                    counts[tbl] = 0

            if self.backend == "mysql" and self.mysql_config:
                try:
                    cursor.execute(
                        "SELECT COALESCE(SUM(DATA_LENGTH + INDEX_LENGTH), 0) AS bytes "
                        "FROM information_schema.TABLES WHERE TABLE_SCHEMA = %s;",
                        (self.mysql_config["database"],),
                    )
                    total_bytes = float(cursor.fetchone()["bytes"] or 0)
                    size_kb = round(total_bytes / 1024.0, 2)
                except Exception:
                    size_kb = 0.0
            else:
                file_size_bytes = os.path.getsize(self.db_path) if os.path.exists(self.db_path) else 0
                size_kb = round(file_size_bytes / 1024.0, 2)

        result = {
            "status": "ONLINE",
            "backend": self.backend,
            "engine": "MySQL (PyMySQL)" if self.backend == "mysql" else "SQLite 3 (WAL mode)",
            "database_size_kb": size_kb,
            "table_counts": counts,
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        if self.backend == "mysql" and self.mysql_config:
            result["mysql_host"] = self.mysql_config["host"]
            result["mysql_port"] = self.mysql_config["port"]
            result["mysql_database"] = self.mysql_config["database"]
        else:
            result["database_path"] = self.db_path
        return result

    def backup_database(self, backup_dir: Optional[str] = None) -> str:
        """Create a hot backup of the SQLite database or a JSON snapshot for MySQL."""
        if backup_dir is None:
            base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
            backup_dir = os.path.join(base_dir, "data", "cache")
        os.makedirs(backup_dir, exist_ok=True)
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

        if self.backend == "mysql":
            dest_path = os.path.join(backup_dir, f"apataiq_mysql_backup_{timestamp}.json")
            snapshot: Dict[str, Any] = {}
            with self.get_connection() as conn:
                cursor = conn.cursor()
                for tbl in self.TABLES:
                    cursor.execute(f"SELECT * FROM {tbl};")
                    rows = []
                    for r in cursor.fetchall():
                        row_dict = dict(r)
                        for k, v in row_dict.items():
                            if isinstance(v, (datetime.datetime, datetime.date)):
                                row_dict[k] = v.isoformat()
                        rows.append(row_dict)
                    snapshot[tbl] = rows
            with open(dest_path, "w", encoding="utf-8") as f:
                json.dump(snapshot, f, indent=2)
            return dest_path

        dest_path = os.path.join(backup_dir, f"apataiq_backup_{timestamp}.db")
        with self.get_connection() as src_conn:
            dest_conn = sqlite3.connect(dest_path)
            src_conn.backup(dest_conn)
            dest_conn.close()

        return dest_path
