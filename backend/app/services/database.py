"""
Database Management & Persistence Service for ApataIQ
Supports SQLite 3 (WAL mode) and MySQL (via PyMySQL).

Separates:
- Connection management & SQL dialect adaptation (`?` <-> `%s`)
- Versioned, idempotent schema migrations (`apply_migrations`)
- Explicit, non-destructive demo/benchmark seeding (`seed_demo_data`)
- Transactional CRUD & audit logging across all operational domains
"""

import os
import re
import json
import sqlite3
import datetime
import tempfile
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

from .migrations import apply_migrations
from .seed_data import (
    DEMO_PROJECT_DEFAULT,
    DEMO_PROJECT_PARAMETERS,
    DEMO_SUPPLIERS,
    DEMO_INVENTORY_ITEMS,
    DEMO_GRNS,
    DEMO_INVENTORY_TRANSACTIONS,
    DEFAULT_MONTE_CARLO_CONFIG,
)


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
    """Relational persistence manager supporting SQLite and MySQL backends."""

    TABLES = [
        "projects",
        "project_parameters",
        "boq_items",
        "boq_revisions",
        "plan_revisions",
        "market_prices",
        "market_price_history",
        "suppliers",
        "procurement_rfqs",
        "purchase_orders",
        "goods_received_notes",
        "inventory_items",
        "inventory_transactions",
        "china_sourcing_packages",
        "schedule_tasks",
        "schedule_milestones",
        "drawing_files",
        "drawing_annotations",
        "location_regions",
        "location_mmdas",
        "monte_carlo_configs",
        "audit_logs",
    ]

    # Parent-before-child ordering for FK-safe migration
    MIGRATION_ORDER = [
        "location_regions",
        "location_mmdas",
        "projects",
        "project_parameters",
        "boq_items",
        "boq_revisions",
        "plan_revisions",
        "market_prices",
        "market_price_history",
        "suppliers",
        "procurement_rfqs",
        "purchase_orders",
        "goods_received_notes",
        "inventory_items",
        "inventory_transactions",
        "china_sourcing_packages",
        "schedule_tasks",
        "schedule_milestones",
        "drawing_files",
        "drawing_annotations",
        "monte_carlo_configs",
        "audit_logs",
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
            self.apply_migrations()
            self.seed_location_reference_data()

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
        create_database: bool = False,
        auto_seed: bool = False,
    ) -> Dict[str, Any]:
        """Switch active backend to MySQL, apply migrations, and optionally seed demo data."""
        if create_database:
            self.ensure_mysql_database_exists(mysql_config)
        self._set_mysql_config(mysql_config)
        self.apply_migrations()
        self.seed_location_reference_data()
        if auto_seed:
            self.seed_demo_data(project_id=1)
        return self.get_database_status()

    def connect_sqlite(self, db_path: Optional[str] = None, auto_seed: bool = False) -> Dict[str, Any]:
        """Switch active backend back to SQLite and apply migrations."""
        self.mysql_config = None
        self.backend = "sqlite"
        self.db_path = db_path or self.default_sqlite_path
        db_dir = os.path.dirname(os.path.abspath(self.db_path))
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        self.apply_migrations()
        self.seed_location_reference_data()
        if auto_seed:
            self.seed_demo_data(project_id=1)
        return self.get_database_status()

    def get_connection_config(self, include_paths: bool = False) -> Dict[str, Any]:
        """Return active backend configuration with sensitive credentials masked."""
        base: Dict[str, Any] = {
            "backend": self.backend,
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
        if self.backend == "mysql" and self.mysql_config:
            base.update({
                "host": self.mysql_config["host"],
                "port": self.mysql_config["port"],
                "user": self.mysql_config["user"],
                "database": self.mysql_config["database"],
                "password_configured": bool(self.mysql_config.get("password")),
            })
        elif include_paths:
            base["database_path"] = self.db_path
        return base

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
        else:
            db_dir = os.path.dirname(os.path.abspath(self.db_path))
            if db_dir:
                os.makedirs(db_dir, exist_ok=True)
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

    # -------------------------------------------------------------
    # MIGRATIONS & NON-DESTRUCTIVE SEEDING
    # -------------------------------------------------------------
    def apply_migrations(self) -> List[str]:
        """Run pending versioned schema migrations without modifying existing operational data."""
        db_name = self.mysql_config["database"] if (self.backend == "mysql" and self.mysql_config) else ""
        with self.get_connection() as conn:
            return apply_migrations(conn, self.backend, db_name=db_name)

    def seed_location_reference_data(self) -> int:
        """Idempotently populate reviewed Ghana location reference tables if empty."""
        from .location_engine import LocationEngine

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) AS cnt FROM location_regions;")
            if int(cursor.fetchone()["cnt"]) > 0:
                return 0

            regions = LocationEngine.build_reference_regions()
            inserted = 0
            for reg in regions.values():
                self._execute(
                    cursor,
                    """
                    INSERT INTO location_regions (
                        region_id, name, capital, distance_from_tema_km, distance_from_takoradi_km,
                        material_cost_index, labour_wage_index, equipment_hire_index,
                        default_selling_price_usd, source_reference, effective_date, verification_status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        reg.region_id, reg.name, reg.capital, reg.distance_from_tema_km,
                        reg.distance_from_takoradi_km, reg.material_cost_index, reg.labour_wage_index,
                        reg.equipment_hire_index, reg.default_selling_price_usd,
                        reg.source_reference, reg.effective_date, reg.verification_status,
                    ),
                )
                for mmda in reg.mmdas:
                    self._execute(
                        cursor,
                        """
                        INSERT INTO location_mmdas (
                            mmda_id, region_id, name, category, capital, local_quarry_distance_km,
                            statutory_permit_fee_ghs, market_land_benchmark_ghs, haulage_surcharge_pct,
                            source_reference, effective_date, verification_status
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            mmda.mmda_id, reg.region_id, mmda.name, mmda.category, mmda.capital,
                            mmda.local_quarry_distance_km, mmda.statutory_permit_fee_ghs,
                            mmda.market_land_benchmark_ghs, mmda.haulage_surcharge_pct,
                            mmda.source_reference, mmda.effective_date, mmda.verification_status,
                        ),
                    )
                    inserted += 1
            return inserted

    def seed_demo_data(self, project_id: int = 1) -> Dict[str, int]:
        """
        Idempotently seed baseline demo project and illustrative records ONLY where
        missing. Never deletes or overwrites existing operational records.
        """
        from .qs_engine import QuantitySurveyingEngine
        from .market_price_engine import MarketPriceEngine
        from .procurement_engine import ProcurementEngine
        from .scheduling_engine import SchedulingEngine
        from .history_engine import HistoryEngine

        seeded: Dict[str, int] = {}
        self.seed_location_reference_data()

        with self.get_connection() as conn:
            cursor = conn.cursor()

            # 1. Project & parameters
            self._execute(cursor, "SELECT COUNT(*) AS cnt FROM projects WHERE id = ?;", (project_id,))
            if int(cursor.fetchone()["cnt"]) == 0:
                proj = dict(DEMO_PROJECT_DEFAULT)
                proj["id"] = project_id
                self._execute(
                    cursor,
                    """
                    INSERT INTO projects (
                        id, client_name, project_name, property_type, location,
                        region_id, region_name, mmda_id, mmda_name, gross_floor_area_m2,
                        units_count, construction_start, construction_completion,
                        construction_duration_months, holding_period_months, is_demo
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        proj["id"], proj["client_name"], proj["project_name"], proj["property_type"],
                        proj["location"], proj["region_id"], proj["region_name"], proj["mmda_id"],
                        proj["mmda_name"], proj["gross_floor_area_m2"], proj["units_count"],
                        proj["construction_start"], proj["construction_completion"],
                        proj["construction_duration_months"], proj["holding_period_months"],
                        proj["is_demo"],
                    ),
                )
                seeded["projects"] = 1
            else:
                seeded["projects"] = 0

            self._execute(cursor, "SELECT COUNT(*) AS cnt FROM project_parameters WHERE project_id = ?;", (project_id,))
            if int(cursor.fetchone()["cnt"]) == 0:
                pp = dict(DEMO_PROJECT_PARAMETERS)
                self._execute(
                    cursor,
                    """
                    INSERT INTO project_parameters (
                        project_id, exchange_rate_ghs_usd, budget_exchange_rate,
                        expected_selling_price_usd, construction_cost_ghs, contingency_rate,
                        land_acquisition_cost_ghs, equity_contribution_ghs, loan_amount_ghs,
                        loan_origination_fee_rate, sales_commission_rate, legal_and_closing_rate,
                        marketing_cost_ghs, statutory_permits_ghs, professional_fees_ghs,
                        profit_tax_rate, annual_borrowing_rate, financing_structure,
                        day_count_convention, debt_financing_ratio, china_sourcing_enabled,
                        painting_specification, painting_rate_per_m2_ghs, utilities_specification,
                        temporary_utilities_ghs, permanent_utilities_ghs, location_composite_factor,
                        exchange_rate_source, exchange_rate_effective_date, input_quality_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        project_id, pp["exchange_rate_ghs_usd"], pp["budget_exchange_rate"],
                        pp["expected_selling_price_usd"], pp["construction_cost_ghs"], pp["contingency_rate"],
                        pp["land_acquisition_cost_ghs"], pp["equity_contribution_ghs"], pp["loan_amount_ghs"],
                        pp["loan_origination_fee_rate"], pp["sales_commission_rate"], pp["legal_and_closing_rate"],
                        pp["marketing_cost_ghs"], pp["statutory_permits_ghs"], pp["professional_fees_ghs"],
                        pp["profit_tax_rate"], pp["annual_borrowing_rate"], pp["financing_structure"],
                        pp["day_count_convention"], pp["debt_financing_ratio"], pp["china_sourcing_enabled"],
                        pp["painting_specification"], pp["painting_rate_per_m2_ghs"], pp["utilities_specification"],
                        pp["temporary_utilities_ghs"], pp["permanent_utilities_ghs"], pp["location_composite_factor"],
                        pp["exchange_rate_source"], pp["exchange_rate_effective_date"],
                        json.dumps(pp["input_quality_json"]),
                    ),
                )
                seeded["project_parameters"] = 1
            else:
                seeded["project_parameters"] = 0

            # 2. Monte Carlo default config
            self._execute(cursor, "SELECT COUNT(*) AS cnt FROM monte_carlo_configs WHERE project_id = ?;", (project_id,))
            if int(cursor.fetchone()["cnt"]) == 0:
                now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self._execute(
                    cursor,
                    "INSERT INTO monte_carlo_configs (project_id, iterations, random_seed, config_json, updated_at) VALUES (?, ?, ?, ?, ?);",
                    (
                        project_id,
                        DEFAULT_MONTE_CARLO_CONFIG["iterations"],
                        DEFAULT_MONTE_CARLO_CONFIG["random_seed"],
                        json.dumps(DEFAULT_MONTE_CARLO_CONFIG),
                        now_str,
                    ),
                )
                seeded["monte_carlo_configs"] = 1
            else:
                seeded["monte_carlo_configs"] = 0

            # 3. Market prices & history (idempotent)
            self._execute(cursor, "SELECT COUNT(*) AS cnt FROM market_prices WHERE project_id = ?;", (project_id,))
            if int(cursor.fetchone()["cnt"]) == 0:
                mpe_rows = MarketPriceEngine.default_seed_records()
                now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                for p in mpe_rows:
                    selected = p.get("selected_procurement_price", p.get("selected_price", 0.0))
                    self._execute(
                        cursor,
                        """
                        INSERT INTO market_prices (
                            project_id, item_code, material_name, category, specification,
                            supplier, location, region_id, unit, currency,
                            min_price, median_price, max_price, selected_price,
                            labour_rate, equipment_rate, transport_cost, applicable_tax_rate,
                            last_verified_date, source_url_or_ref, verification_status, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            project_id,
                            p["item_code"],
                            p["material_name"],
                            p["category"],
                            p.get("specification", ""),
                            p["supplier"],
                            p["location"],
                            "GAR",
                            p["unit"],
                            "GHS",
                            float(p["min_market_price"]),
                            float(p["median_market_price"]),
                            float(p["max_market_price"]),
                            float(selected),
                            float(p.get("labour_rate", 0.0)),
                            float(p.get("equipment_rate", 0.0)),
                            float(p.get("transportation_cost", 0.0)),
                            float(p.get("applicable_tax_rate", 0.0)),
                            p.get("price_date", "2026-11-15"),
                            p.get("source_url_or_ref", "Demo Seed Benchmark"),
                            "ESTIMATED",  # Never mark seed fixtures VERIFIED solely because they are seeded
                            now_str,
                        ),
                    )
                seeded["market_prices"] = len(mpe_rows)
            else:
                seeded["market_prices"] = 0

            self._execute(cursor, "SELECT COUNT(*) AS cnt FROM market_price_history WHERE project_id = ?;", (project_id,))
            if int(cursor.fetchone()["cnt"]) == 0:
                trends = MarketPriceEngine.default_seed_trends()
                for tr in trends:
                    self._execute(
                        cursor,
                        """
                        INSERT INTO market_price_history (
                            project_id, month_label, cement_bag_ghs, steel_tonne_ghs,
                            labour_index, fx_ghs_usd, source_note
                        ) VALUES (?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            project_id, tr["month"], tr["cement_bag_ghs"],
                            tr["steel_tonne_ghs"], tr["labour_index"], tr["fx_ghs_usd"],
                            "Seeded 2026 market barometer benchmark",
                        ),
                    )
                seeded["market_price_history"] = len(trends)
            else:
                seeded["market_price_history"] = 0

            # 4. BOQ items (idempotent)
            self._execute(cursor, "SELECT COUNT(*) AS cnt FROM boq_items WHERE project_id = ?;", (project_id,))
            if int(cursor.fetchone()["cnt"]) == 0:
                qs = QuantitySurveyingEngine()
                boq = qs.generate_detailed_boq()
                for item in boq["items"]:
                    self._insert_boq_row(cursor, project_id, item)
                seeded["boq_items"] = len(boq["items"])
            else:
                seeded["boq_items"] = 0

            # 5. Plan revisions (idempotent)
            self._execute(cursor, "SELECT COUNT(*) AS cnt FROM plan_revisions WHERE project_id = ?;", (project_id,))
            if int(cursor.fetchone()["cnt"]) == 0:
                snaps = HistoryEngine.default_seed_snapshots()
                for snap in snaps:
                    self._insert_plan_revision_row(cursor, project_id, snap)
                seeded["plan_revisions"] = len(snaps)
            else:
                seeded["plan_revisions"] = 0

            # 6. Suppliers, RFQs, POs, GRNs, Inventory (idempotent)
            self._execute(cursor, "SELECT COUNT(*) AS cnt FROM suppliers WHERE project_id = ?;", (project_id,))
            if int(cursor.fetchone()["cnt"]) == 0:
                for sup in DEMO_SUPPLIERS:
                    self._execute(
                        cursor,
                        """
                        INSERT INTO suppliers (project_id, supplier_code, name, category, location, payment_terms, verification_status)
                        VALUES (?, ?, ?, ?, ?, ?, ?);
                        """,
                        (project_id, sup["supplier_code"], sup["name"], sup["category"], sup["location"], sup["payment_terms"], sup["verification_status"]),
                    )
                seeded["suppliers"] = len(DEMO_SUPPLIERS)
            else:
                seeded["suppliers"] = 0

            self._execute(cursor, "SELECT COUNT(*) AS cnt FROM procurement_rfqs WHERE project_id = ?;", (project_id,))
            if int(cursor.fetchone()["cnt"]) == 0:
                rfqs = ProcurementEngine.default_seed_rfqs()
                now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                for rfq in rfqs:
                    self._execute(
                        cursor,
                        """
                        INSERT INTO procurement_rfqs (
                            project_id, rfq_id, material_category, item_description,
                            required_quantity, unit, recommended_supplier, savings_ghs,
                            status, suppliers_json, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            project_id, rfq.rfq_id, rfq.material_category, rfq.item_description,
                            rfq.required_quantity, rfq.unit, rfq.recommended_supplier, rfq.savings_ghs,
                            rfq.status, json.dumps(rfq.suppliers), now_str,
                        ),
                    )
                seeded["procurement_rfqs"] = len(rfqs)
            else:
                seeded["procurement_rfqs"] = 0

            self._execute(cursor, "SELECT COUNT(*) AS cnt FROM purchase_orders WHERE project_id = ?;", (project_id,))
            if int(cursor.fetchone()["cnt"]) == 0:
                pos = ProcurementEngine.default_seed_pos(exchange_rate=16.0)
                now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                for po in pos:
                    self._execute(
                        cursor,
                        """
                        INSERT INTO purchase_orders (
                            project_id, po_number, supplier_name, item_description,
                            quantity, unit, unit_price_ghs, total_amount_ghs, total_amount_usd,
                            issue_date, expected_delivery_date, status, payment_terms, currency, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            project_id, po.po_number, po.supplier_name, po.item_description,
                            po.quantity, po.unit, po.unit_price_ghs, po.total_amount_ghs,
                            po.total_amount_usd, po.issue_date, po.expected_delivery_date,
                            po.status, po.payment_terms, "GHS", now_str,
                        ),
                    )
                seeded["purchase_orders"] = len(pos)
            else:
                seeded["purchase_orders"] = 0

            self._execute(cursor, "SELECT COUNT(*) AS cnt FROM inventory_items WHERE project_id = ?;", (project_id,))
            if int(cursor.fetchone()["cnt"]) == 0:
                now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                for inv in DEMO_INVENTORY_ITEMS:
                    self._execute(
                        cursor,
                        """
                        INSERT INTO inventory_items (project_id, item_code, material_name, unit, expected_consumption, reorder_level, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?);
                        """,
                        (project_id, inv["item_code"], inv["material_name"], inv["unit"], inv["expected_consumption"], inv["reorder_level"], now_str),
                    )
                for grn in DEMO_GRNS:
                    self._execute(
                        cursor,
                        """
                        INSERT INTO goods_received_notes (project_id, grn_number, po_number, item_code, quantity_received, unit, received_date, qa_status, received_by, notes)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (project_id, grn["grn_number"], grn["po_number"], grn["item_code"], grn["quantity_received"], grn["unit"], grn["received_date"], grn["qa_status"], grn["received_by"], grn["notes"]),
                    )
                for tx in DEMO_INVENTORY_TRANSACTIONS:
                    self._execute(
                        cursor,
                        """
                        INSERT INTO inventory_transactions (project_id, item_code, tx_type, quantity, reference_no, actor, notes, tx_date)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (project_id, tx["item_code"], tx["tx_type"], tx["quantity"], tx["reference_no"], tx["actor"], tx["notes"], tx["tx_date"]),
                    )
                seeded["inventory_items"] = len(DEMO_INVENTORY_ITEMS)
            else:
                seeded["inventory_items"] = 0

            # 7. Schedule tasks & milestones (idempotent)
            self._execute(cursor, "SELECT COUNT(*) AS cnt FROM schedule_tasks WHERE project_id = ?;", (project_id,))
            if int(cursor.fetchone()["cnt"]) == 0:
                tasks = SchedulingEngine.default_seed_tasks()
                now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                for t in tasks:
                    self._execute(
                        cursor,
                        """
                        INSERT INTO schedule_tasks (
                            project_id, task_id, task_name, wbs_code, trade,
                            start_date, end_date, duration_days, progress_pct, is_critical,
                            assigned_contractor, budget_ghs, earned_value_ghs, actual_cost_ghs,
                            dependencies_json, inspection_checkpoint, milestone_tag, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            project_id, t.task_id, t.task_name, t.wbs_code, t.trade,
                            t.start_date, t.end_date, t.duration_days, t.progress_pct,
                            1 if t.is_critical_path else 0, t.contractor, t.planned_value_ghs,
                            t.earned_value_ghs, t.actual_cost_ghs, json.dumps(t.dependencies),
                            t.inspection_checkpoint, t.milestone_tag, now_str,
                        ),
                    )
                seeded["schedule_tasks"] = len(tasks)
            else:
                seeded["schedule_tasks"] = 0

            self._execute(cursor, "SELECT COUNT(*) AS cnt FROM schedule_milestones WHERE project_id = ?;", (project_id,))
            if int(cursor.fetchone()["cnt"]) == 0:
                milestones = SchedulingEngine.default_seed_milestones()
                for ms in milestones:
                    self._execute(
                        cursor,
                        """
                        INSERT INTO schedule_milestones (project_id, milestone_date, title, status, critical)
                        VALUES (?, ?, ?, ?, ?);
                        """,
                        (project_id, ms["date"], ms["title"], ms["status"], 1 if ms["critical"] else 0),
                    )
                seeded["schedule_milestones"] = len(milestones)
            else:
                seeded["schedule_milestones"] = 0

            # 8. China sourcing benchmark packages (idempotent)
            self._execute(cursor, "SELECT COUNT(*) AS cnt FROM china_sourcing_packages WHERE project_id = ?;", (project_id,))
            if int(cursor.fetchone()["cnt"]) == 0:
                china_pkgs = ProcurementEngine.default_seed_china_packages()
                for pkg in china_pkgs:
                    self._execute(
                        cursor,
                        """
                        INSERT INTO china_sourcing_packages (
                            project_id, package_name, origin_hub, quantity_desc,
                            china_fob_usd, sea_freight_usd, customs_duty_ghs,
                            port_clearing_ghs, local_haulage_ghs, china_landed_total_ghs,
                            local_accra_total_ghs, lead_time_days, procurement_window,
                            risk_mitigation, quote_status
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                        """,
                        (
                            project_id, pkg["package_name"], pkg["origin_hub"], pkg["quantity"],
                            float(pkg["china_fob_usd"]), float(pkg["sea_freight_usd"]),
                            float(pkg["customs_duty_ghs"]), float(pkg["port_clearing_ghs"]),
                            float(pkg["local_haulage_ghs"]), float(pkg["china_landed_total_ghs"]),
                            float(pkg["local_accra_total_ghs"]), int(pkg["lead_time_days"]),
                            pkg["procurement_window"], pkg["risk_mitigation"], "ESTIMATE",
                        ),
                    )
                seeded["china_sourcing_packages"] = len(china_pkgs)
            else:
                seeded["china_sourcing_packages"] = 0

            # 9. Demo drawing files registration (idempotent, only if files exist on disk)
            self._execute(cursor, "SELECT COUNT(*) AS cnt FROM drawing_files WHERE project_id = ?;", (project_id,))
            if int(cursor.fetchone()["cnt"]) == 0:
                import pymupdf
                drawings_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "data", "drawings"))
                demo_drawings = ["Augustus_Architectural.pdf", "Augustus_Structural.pdf"]
                reg_count = 0
                for idx_d, fname in enumerate(demo_drawings):
                    fpath = os.path.join(drawings_root, fname)
                    if os.path.isfile(fpath):
                        try:
                            doc = pymupdf.open(fpath)
                            pages = len(doc)
                            doc.close()
                        except Exception:
                            pages = 1
                        self._execute(
                            cursor,
                            """
                            INSERT INTO drawing_files (
                                project_id, file_name, storage_key, file_type, file_size_bytes,
                                total_pages, scale_label, upload_date, uploaded_by, is_baseline
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            (
                                project_id, fname, fname, "PDF", os.path.getsize(fpath),
                                pages, "1:100", "2023-09-15 14:30", "Demo Seed", 1 if idx_d == 0 else 0,
                            ),
                        )
                        reg_count += 1
                seeded["drawing_files"] = reg_count
            else:
                seeded["drawing_files"] = 0

        return seeded

    def seed_all_modules(self, project_id: int = 1) -> Dict[str, int]:
        """Idempotent alias for seed_demo_data."""
        return self.seed_demo_data(project_id=project_id)

    def reset_test_database(self, confirm_disposable: bool = False) -> Dict[str, int]:
        """
        Destructively clear all operational tables. Allowed ONLY when `confirm_disposable=True`
        and the configured database is clearly a test or temporary database.
        """
        if not confirm_disposable:
            raise PermissionError("Refusing destructive reset without confirm_disposable=True.")

        if self.backend == "sqlite":
            norm = os.path.abspath(self.db_path).lower()
            temp_dir = os.path.abspath(tempfile.gettempdir()).lower()
            is_disposable = norm.startswith(temp_dir) or "test" in os.path.basename(norm)
            if not is_disposable:
                raise PermissionError("Refusing to reset a non-test SQLite database.")
        elif self.mysql_config:
            if "test" not in self.mysql_config["database"].lower():
                raise PermissionError("Refusing to reset a MySQL database whose name does not contain 'test'.")

        deleted: Dict[str, int] = {}
        with self.get_connection() as conn:
            cursor = conn.cursor()
            for tbl in reversed(self.MIGRATION_ORDER):
                if tbl in ("location_regions", "location_mmdas"):
                    continue
                cursor.execute(f"DELETE FROM {tbl};")
                deleted[tbl] = cursor.rowcount
        return deleted

    def record_audit_log(
        self,
        project_id: Optional[int],
        domain: str,
        action: str,
        entity_id: str,
        actor: str = "system",
        details: Optional[Dict[str, Any]] = None,
    ):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(
                cursor,
                """
                INSERT INTO audit_logs (project_id, domain, action, entity_id, actor, details_json)
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                (project_id, domain, action, entity_id, actor, json.dumps(details or {})),
            )

    # -------------------------------------------------------------
    # PROJECTS & PARAMETERS CRUD
    # -------------------------------------------------------------
    def list_projects(self) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM projects ORDER BY id ASC;")
            return [dict(r) for r in cursor.fetchall()]

    def project_exists(self, project_id: int) -> bool:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(cursor, "SELECT 1 AS ok FROM projects WHERE id = ?;", (project_id,))
            return cursor.fetchone() is not None

    def create_project(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new project and its parameter record transactionally."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(
                cursor,
                """
                INSERT INTO projects (
                    client_name, project_name, property_type, location,
                    region_id, region_name, mmda_id, mmda_name,
                    gross_floor_area_m2, units_count, construction_start,
                    construction_completion, construction_duration_months,
                    holding_period_months, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    data["client_name"],
                    data["project_name"],
                    data.get("property_type", "Residential development"),
                    data.get("location", "Greater Accra, Ghana"),
                    data.get("region_id", "GAR"),
                    data.get("region_name", "Greater Accra"),
                    data.get("mmda_id", "AMA"),
                    data.get("mmda_name", "Accra Metropolitan Assembly (AMA)"),
                    float(data.get("gross_floor_area_m2", 245.8)),
                    int(data.get("units_count", 1)),
                    data.get("construction_start", "2026-11-30"),
                    data.get("construction_completion", "2027-05-30"),
                    int(data.get("construction_duration_months", 6)),
                    int(data.get("holding_period_months", 3)),
                    int(data.get("is_demo", 0)),
                ),
            )
            new_id = cursor.lastrowid
            self._execute(
                cursor,
                """
                INSERT INTO project_parameters (
                    project_id, exchange_rate_ghs_usd, budget_exchange_rate,
                    expected_selling_price_usd, construction_cost_ghs, contingency_rate,
                    land_acquisition_cost_ghs, equity_contribution_ghs, loan_amount_ghs,
                    annual_borrowing_rate, financing_structure, china_sourcing_enabled,
                    painting_specification, utilities_specification
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    new_id,
                    float(data.get("exchange_rate_ghs_usd", 16.0)),
                    float(data.get("budget_exchange_rate", 16.0)),
                    float(data.get("expected_selling_price_usd", 230000.0)),
                    float(data.get("construction_cost_ghs", 1529876.25)),
                    float(data.get("contingency_rate", 0.10)),
                    data.get("land_acquisition_cost_ghs"),
                    data.get("equity_contribution_ghs"),
                    data.get("loan_amount_ghs"),
                    float(data.get("annual_borrowing_rate", 0.25)),
                    data.get("financing_structure", "B"),
                    1 if data.get("china_sourcing_enabled") else 0,
                    data.get("painting_specification", "UPPER_MIDRANGE"),
                    data.get("utilities_specification", "STANDARD"),
                ),
            )
        return self.get_project_inputs(new_id)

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
            if not row:
                return {}
            d = dict(row)
            d["china_sourcing_enabled"] = bool(d.get("china_sourcing_enabled", 0))
            if d.get("input_quality_json"):
                try:
                    d["input_quality"] = json.loads(d["input_quality_json"])
                except Exception:
                    d["input_quality"] = {}
            else:
                d["input_quality"] = {}
            return d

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
            "annual_borrowing_rate", "financing_structure", "day_count_convention",
            "debt_financing_ratio", "china_sourcing_enabled", "painting_specification",
            "painting_rate_per_m2_ghs", "utilities_specification",
            "temporary_utilities_ghs", "permanent_utilities_ghs",
            "location_composite_factor", "exchange_rate_source",
            "exchange_rate_effective_date", "input_quality_json",
        }

        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(cursor, "SELECT 1 AS ok FROM projects WHERE id = ?;", (project_id,))
            if cursor.fetchone() is None:
                raise ValueError(f"Project {project_id} not found.")

            p_updates = {k: v for k, v in updates.items() if k in project_fields}
            param_updates = {k: v for k, v in updates.items() if k in param_fields}

            if "china_sourcing_enabled" in param_updates:
                param_updates["china_sourcing_enabled"] = 1 if param_updates["china_sourcing_enabled"] else 0
            if "input_quality_json" in param_updates and isinstance(param_updates["input_quality_json"], dict):
                param_updates["input_quality_json"] = json.dumps(param_updates["input_quality_json"])

            now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            if p_updates:
                p_updates["updated_at"] = now_str
                set_clause = ", ".join([f"{k} = ?" for k in p_updates.keys()])
                self._execute(cursor, f"UPDATE projects SET {set_clause} WHERE id = ?;", list(p_updates.values()) + [project_id])

            if param_updates:
                param_updates["updated_at"] = now_str
                set_clause = ", ".join([f"{k} = ?" for k in param_updates.keys()])
                self._execute(cursor, f"UPDATE project_parameters SET {set_clause} WHERE project_id = ?;", list(param_updates.values()) + [project_id])

            return True

    # -------------------------------------------------------------
    # MARKET PRICES REPOSITORY
    # -------------------------------------------------------------
    def list_market_prices(self, project_id: int = 1) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(
                cursor,
                "SELECT * FROM market_prices WHERE project_id = ? ORDER BY id ASC;",
                (project_id,),
            )
            return [dict(r) for r in cursor.fetchall()]

    def get_market_price(self, project_id: int, item_code: str) -> Optional[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(
                cursor,
                "SELECT * FROM market_prices WHERE project_id = ? AND item_code = ?;",
                (project_id, item_code),
            )
            row = cursor.fetchone()
            return dict(row) if row else None

    def upsert_market_price(self, project_id: int, record: Dict[str, Any]) -> Dict[str, Any]:
        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(
                cursor,
                "SELECT id FROM market_prices WHERE project_id = ? AND item_code = ?;",
                (project_id, record["item_code"]),
            )
            existing = cursor.fetchone()
            if existing:
                self._execute(
                    cursor,
                    """
                    UPDATE market_prices SET
                        material_name = ?, category = ?, specification = ?, supplier = ?,
                        location = ?, region_id = ?, unit = ?, currency = ?,
                        min_price = ?, median_price = ?, max_price = ?, selected_price = ?,
                        labour_rate = ?, equipment_rate = ?, transport_cost = ?,
                        applicable_tax_rate = ?, last_verified_date = ?,
                        source_url_or_ref = ?, verification_status = ?, updated_at = ?
                    WHERE id = ?;
                    """,
                    (
                        record["material_name"], record["category"], record.get("specification", ""),
                        record["supplier"], record["location"], record.get("region_id", "GAR"),
                        record["unit"], record.get("currency", "GHS"),
                        float(record["min_price"]), float(record["median_price"]),
                        float(record["max_price"]), float(record["selected_price"]),
                        float(record.get("labour_rate", 0.0)), float(record.get("equipment_rate", 0.0)),
                        float(record.get("transport_cost", 0.0)), float(record.get("applicable_tax_rate", 0.0)),
                        record["last_verified_date"], record.get("source_url_or_ref", ""),
                        record["verification_status"], now_str, existing["id"],
                    ),
                )
            else:
                self._execute(
                    cursor,
                    """
                    INSERT INTO market_prices (
                        project_id, item_code, material_name, category, specification,
                        supplier, location, region_id, unit, currency,
                        min_price, median_price, max_price, selected_price,
                        labour_rate, equipment_rate, transport_cost, applicable_tax_rate,
                        last_verified_date, source_url_or_ref, verification_status, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        project_id, record["item_code"], record["material_name"], record["category"],
                        record.get("specification", ""), record["supplier"], record["location"],
                        record.get("region_id", "GAR"), record["unit"], record.get("currency", "GHS"),
                        float(record["min_price"]), float(record["median_price"]),
                        float(record["max_price"]), float(record["selected_price"]),
                        float(record.get("labour_rate", 0.0)), float(record.get("equipment_rate", 0.0)),
                        float(record.get("transport_cost", 0.0)), float(record.get("applicable_tax_rate", 0.0)),
                        record["last_verified_date"], record.get("source_url_or_ref", ""),
                        record["verification_status"], now_str,
                    ),
                )
        return self.get_market_price(project_id, record["item_code"]) or {}

    def list_market_price_history(self, project_id: int = 1) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(
                cursor,
                "SELECT month_label AS month, cement_bag_ghs, steel_tonne_ghs, labour_index, fx_ghs_usd, source_note "
                "FROM market_price_history WHERE project_id = ? ORDER BY id ASC;",
                (project_id,),
            )
            return [dict(r) for r in cursor.fetchall()]

    # -------------------------------------------------------------
    # BOQ PERSISTENCE CRUD & REVISION AUDIT
    # -------------------------------------------------------------
    def _insert_boq_row(self, cursor, project_id: int, item: Dict[str, Any]):
        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._execute(
            cursor,
            """
            INSERT INTO boq_items (
                project_id, item_number, item_code, phase, description, material_spec,
                unit, quantity, material_unit_cost, labour_unit_cost, equipment_unit_cost,
                transport_cost, total_unit_rate, total_cost_ghs, total_cost_usd,
                supplier, price_source, confidence, source_status, procurement_status,
                actual_spent, variance, remarks, is_china_sourced, is_optional, is_provisional, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            (
                project_id,
                str(item.get("item_number", "")),
                item.get("item_code") or item.get("code"),
                item.get("phase", ""),
                item.get("work_description", item.get("description", "")),
                item.get("material_specification", item.get("material_spec", "")),
                item.get("unit", ""),
                float(item.get("quantity", 0.0)),
                float(item.get("material_unit_cost", 0.0)),
                float(item.get("labour_unit_cost", 0.0)),
                float(item.get("equipment_unit_cost", 0.0)),
                float(item.get("transportation_cost", item.get("transport_cost", 0.0))),
                float(item.get("total_unit_rate", 0.0)),
                float(item.get("total_cost_ghs", 0.0)),
                float(item.get("total_cost_usd", 0.0)),
                item.get("supplier", ""),
                item.get("price_source", ""),
                item.get("measurement_confidence", item.get("confidence", "GREEN")),
                item.get("source_status", "PROVISIONAL" if item.get("is_provisional") else "ESTIMATE"),
                item.get("procurement_status", "UNCOMMITTED"),
                float(item.get("actual_expenditure_ghs", item.get("actual_spent", 0.0))),
                float(item.get("cost_variance_ghs", item.get("variance", 0.0))),
                item.get("remarks", ""),
                1 if item.get("is_china_sourced") else 0,
                1 if item.get("is_optional") else 0,
                1 if item.get("is_provisional") else 0,
                now_str,
            ),
        )

    def save_boq_items(self, project_id: int, items: List[Dict[str, Any]]):
        """Replace all BOQ items for a given project transactionally."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(cursor, "DELETE FROM boq_items WHERE project_id = ?;", (project_id,))
            for item in items:
                self._insert_boq_row(cursor, project_id, item)

    def get_boq_items(self, project_id: int = 1) -> List[Dict[str, Any]]:
        """Retrieve stored BOQ line items."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(cursor, "SELECT * FROM boq_items WHERE project_id = ? ORDER BY id ASC;", (project_id,))
            return [dict(row) for row in cursor.fetchall()]

    def update_boq_item(
        self,
        project_id: int,
        item_number: str,
        updates: Dict[str, Any],
        exchange_rate: float = 16.0,
        change_reason: str = "User BOQ edit",
        actor: str = "Quantity Surveyor",
    ) -> Dict[str, Any]:
        """Update a persisted BOQ item, recalculate line totals, and store a revision audit entry."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(
                cursor,
                "SELECT * FROM boq_items WHERE project_id = ? AND item_number = ?;",
                (project_id, item_number),
            )
            row = cursor.fetchone()
            if not row:
                raise ValueError(f"BOQ item {item_number!r} not found for project {project_id}.")

            prev = dict(row)
            merged = dict(prev)
            field_map = {
                "work_description": "description",
                "material_specification": "material_spec",
                "transportation_cost": "transport_cost",
                "measurement_confidence": "confidence",
                "actual_expenditure_ghs": "actual_spent",
            }
            for k, v in updates.items():
                if v is None:
                    continue
                col = field_map.get(k, k)
                if col in merged:
                    merged[col] = v

            qty = float(merged["quantity"])
            mat = float(merged["material_unit_cost"])
            lab = float(merged["labour_unit_cost"])
            eq = float(merged["equipment_unit_cost"])
            tr = float(merged["transport_cost"])
            total_rate = round(mat + lab + eq + tr, 2)
            total_ghs = round(qty * total_rate, 2)
            total_usd = round(total_ghs / exchange_rate, 2) if exchange_rate > 0 else 0.0
            actual = float(merged["actual_spent"])
            variance = round(actual - total_ghs, 2) if actual > 0 else 0.0
            now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            self._execute(
                cursor,
                """
                UPDATE boq_items SET
                    description = ?, material_spec = ?, unit = ?, quantity = ?,
                    material_unit_cost = ?, labour_unit_cost = ?, equipment_unit_cost = ?,
                    transport_cost = ?, total_unit_rate = ?, total_cost_ghs = ?, total_cost_usd = ?,
                    supplier = ?, price_source = ?, confidence = ?, source_status = ?,
                    procurement_status = ?, actual_spent = ?, variance = ?, remarks = ?,
                    is_optional = ?, is_provisional = ?, updated_at = ?
                WHERE id = ?;
                """,
                (
                    merged["description"], merged.get("material_spec", ""), merged["unit"], qty,
                    mat, lab, eq, tr, total_rate, total_ghs, total_usd,
                    merged.get("supplier", ""), merged.get("price_source", ""),
                    merged.get("confidence", "GREEN"),
                    merged.get("source_status", "USER_ENTERED"),
                    merged.get("procurement_status", "UNCOMMITTED"),
                    actual, variance, merged.get("remarks", ""),
                    1 if merged.get("is_optional") else 0,
                    1 if merged.get("is_provisional") else 0,
                    now_str, prev["id"],
                ),
            )
            self._execute(cursor, "SELECT * FROM boq_items WHERE id = ?;", (prev["id"],))
            updated = dict(cursor.fetchone())
            self._execute(
                cursor,
                """
                INSERT INTO boq_revisions (project_id, item_number, previous_json, new_json, change_reason, changed_by)
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                (project_id, item_number, json.dumps(prev, default=str), json.dumps(updated, default=str), change_reason, actor),
            )
            return updated

    def list_boq_revisions(self, project_id: int = 1, item_number: Optional[str] = None) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if item_number:
                self._execute(
                    cursor,
                    "SELECT * FROM boq_revisions WHERE project_id = ? AND item_number = ? ORDER BY id DESC;",
                    (project_id, item_number),
                )
            else:
                self._execute(
                    cursor,
                    "SELECT * FROM boq_revisions WHERE project_id = ? ORDER BY id DESC;",
                    (project_id,),
                )
            return [dict(r) for r in cursor.fetchall()]

    # -------------------------------------------------------------
    # PROCUREMENT, GRNs & INVENTORY REPOSITORY
    # -------------------------------------------------------------
    def list_suppliers(self, project_id: int = 1) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(cursor, "SELECT * FROM suppliers WHERE project_id = ? ORDER BY id ASC;", (project_id,))
            return [dict(r) for r in cursor.fetchall()]

    def list_rfqs(self, project_id: int = 1) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(cursor, "SELECT * FROM procurement_rfqs WHERE project_id = ? ORDER BY id ASC;", (project_id,))
            rows = []
            for r in cursor.fetchall():
                d = dict(r)
                d["suppliers"] = json.loads(d.get("suppliers_json") or "[]")
                rows.append(d)
            return rows

    def upsert_rfq(self, project_id: int, rfq: Dict[str, Any]) -> Dict[str, Any]:
        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(cursor, "SELECT id FROM procurement_rfqs WHERE project_id = ? AND rfq_id = ?;", (project_id, rfq["rfq_id"]))
            existing = cursor.fetchone()
            sup_json = json.dumps(rfq.get("suppliers", []))
            if existing:
                self._execute(
                    cursor,
                    """
                    UPDATE procurement_rfqs SET
                        material_category = ?, item_description = ?, required_quantity = ?,
                        unit = ?, recommended_supplier = ?, savings_ghs = ?, status = ?,
                        suppliers_json = ?, updated_at = ?
                    WHERE id = ?;
                    """,
                    (
                        rfq["material_category"], rfq["item_description"], float(rfq["required_quantity"]),
                        rfq["unit"], rfq["recommended_supplier"], float(rfq.get("savings_ghs", 0.0)),
                        rfq.get("status", "EVALUATED"), sup_json, now_str, existing["id"],
                    ),
                )
            else:
                self._execute(
                    cursor,
                    """
                    INSERT INTO procurement_rfqs (
                        project_id, rfq_id, material_category, item_description,
                        required_quantity, unit, recommended_supplier, savings_ghs,
                        status, suppliers_json, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        project_id, rfq["rfq_id"], rfq["material_category"], rfq["item_description"],
                        float(rfq["required_quantity"]), rfq["unit"], rfq["recommended_supplier"],
                        float(rfq.get("savings_ghs", 0.0)), rfq.get("status", "EVALUATED"), sup_json, now_str,
                    ),
                )
        return [r for r in self.list_rfqs(project_id) if r["rfq_id"] == rfq["rfq_id"]][0]

    def list_purchase_orders(self, project_id: int = 1) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(cursor, "SELECT * FROM purchase_orders WHERE project_id = ? ORDER BY id ASC;", (project_id,))
            return [dict(r) for r in cursor.fetchall()]

    def create_or_update_purchase_order(self, project_id: int, po: Dict[str, Any]) -> Dict[str, Any]:
        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(cursor, "SELECT id FROM purchase_orders WHERE project_id = ? AND po_number = ?;", (project_id, po["po_number"]))
            existing = cursor.fetchone()
            if existing:
                self._execute(
                    cursor,
                    """
                    UPDATE purchase_orders SET
                        supplier_name = ?, item_description = ?, quantity = ?, unit = ?,
                        unit_price_ghs = ?, total_amount_ghs = ?, total_amount_usd = ?,
                        issue_date = ?, expected_delivery_date = ?, status = ?,
                        payment_terms = ?, item_code = ?, currency = ?, updated_at = ?
                    WHERE id = ?;
                    """,
                    (
                        po["supplier_name"], po["item_description"], float(po["quantity"]),
                        po["unit"], float(po["unit_price_ghs"]), float(po["total_amount_ghs"]),
                        float(po["total_amount_usd"]), po["issue_date"], po["expected_delivery_date"],
                        po["status"], po["payment_terms"], po.get("item_code"), po.get("currency", "GHS"),
                        now_str, existing["id"],
                    ),
                )
            else:
                self._execute(
                    cursor,
                    """
                    INSERT INTO purchase_orders (
                        project_id, po_number, supplier_name, item_description,
                        quantity, unit, unit_price_ghs, total_amount_ghs, total_amount_usd,
                        issue_date, expected_delivery_date, status, payment_terms, item_code, currency, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        project_id, po["po_number"], po["supplier_name"], po["item_description"],
                        float(po["quantity"]), po["unit"], float(po["unit_price_ghs"]),
                        float(po["total_amount_ghs"]), float(po["total_amount_usd"]),
                        po["issue_date"], po["expected_delivery_date"], po["status"],
                        po["payment_terms"], po.get("item_code"), po.get("currency", "GHS"), now_str,
                    ),
                )
        return [p for p in self.list_purchase_orders(project_id) if p["po_number"] == po["po_number"]][0]

    def list_grns(self, project_id: int = 1) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(cursor, "SELECT * FROM goods_received_notes WHERE project_id = ? ORDER BY id ASC;", (project_id,))
            return [dict(r) for r in cursor.fetchall()]

    def record_grn_receipt(self, project_id: int, grn: Dict[str, Any]) -> Dict[str, Any]:
        """Record a Goods Received Note and corresponding RECEIPT inventory transaction atomically."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(
                cursor,
                "SELECT 1 AS ok FROM inventory_items WHERE project_id = ? AND item_code = ?;",
                (project_id, grn["item_code"]),
            )
            if cursor.fetchone() is None:
                now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self._execute(
                    cursor,
                    """
                    INSERT INTO inventory_items (project_id, item_code, material_name, unit, expected_consumption, reorder_level, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        project_id, grn["item_code"],
                        grn.get("material_name", grn["item_code"]),
                        grn["unit"],
                        float(grn.get("expected_consumption", 0.0)),
                        float(grn.get("reorder_level", 0.0)),
                        now_str,
                    ),
                )

            self._execute(
                cursor,
                """
                INSERT INTO goods_received_notes (
                    project_id, grn_number, po_number, item_code, quantity_received,
                    unit, received_date, qa_status, received_by, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    project_id, grn["grn_number"], grn.get("po_number"), grn["item_code"],
                    float(grn["quantity_received"]), grn["unit"], grn["received_date"],
                    grn.get("qa_status", "PASSED"), grn.get("received_by", "Site Storekeeper"),
                    grn.get("notes", ""),
                ),
            )
            self._execute(
                cursor,
                """
                INSERT INTO inventory_transactions (
                    project_id, item_code, tx_type, quantity, reference_no, actor, notes, tx_date
                ) VALUES (?, ?, 'RECEIPT', ?, ?, ?, ?, ?);
                """,
                (
                    project_id, grn["item_code"], float(grn["quantity_received"]),
                    grn["grn_number"], grn.get("received_by", "Site Storekeeper"),
                    grn.get("notes", ""), grn["received_date"],
                ),
            )
        return [g for g in self.list_grns(project_id) if g["grn_number"] == grn["grn_number"]][0]

    def record_inventory_transaction(self, project_id: int, tx: Dict[str, Any]) -> Dict[str, Any]:
        """Record an inventory ISSUE, RECEIPT, or ADJUSTMENT transaction."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(
                cursor,
                "SELECT 1 AS ok FROM inventory_items WHERE project_id = ? AND item_code = ?;",
                (project_id, tx["item_code"]),
            )
            if cursor.fetchone() is None:
                raise ValueError(f"Inventory item {tx['item_code']!r} does not exist for project {project_id}.")
            self._execute(
                cursor,
                """
                INSERT INTO inventory_transactions (
                    project_id, item_code, tx_type, quantity, reference_no, actor, notes, tx_date
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    project_id, tx["item_code"], tx["tx_type"], float(tx["quantity"]),
                    tx.get("reference_no", ""), tx.get("actor", "Site Storekeeper"),
                    tx.get("notes", ""), tx["tx_date"],
                ),
            )
        return tx

    def get_derived_inventory(self, project_id: int = 1) -> List[Dict[str, Any]]:
        """Compute inventory stock balances directly from persisted receipts and usage transactions."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(
                cursor,
                """
                SELECT
                    i.item_code,
                    i.material_name,
                    i.unit,
                    i.expected_consumption,
                    i.reorder_level,
                    COALESCE(SUM(CASE WHEN t.tx_type = 'RECEIPT' THEN t.quantity ELSE 0 END), 0.0) AS total_received,
                    COALESCE(SUM(CASE WHEN t.tx_type = 'ISSUE' THEN t.quantity ELSE 0 END), 0.0) AS actual_consumption,
                    COALESCE(SUM(CASE WHEN t.tx_type = 'ADJUSTMENT' THEN t.quantity ELSE 0 END), 0.0) AS adjustments
                FROM inventory_items i
                LEFT JOIN inventory_transactions t
                    ON i.project_id = t.project_id AND i.item_code = t.item_code
                WHERE i.project_id = ?
                GROUP BY i.id, i.item_code, i.material_name, i.unit, i.expected_consumption, i.reorder_level
                ORDER BY i.id ASC;
                """,
                (project_id,),
            )
            return [dict(r) for r in cursor.fetchall()]

    def list_china_sourcing_packages(self, project_id: int = 1) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(
                cursor,
                "SELECT * FROM china_sourcing_packages WHERE project_id = ? ORDER BY id ASC;",
                (project_id,),
            )
            return [dict(r) for r in cursor.fetchall()]

    def upsert_china_sourcing_package(self, project_id: int, pkg: Dict[str, Any]) -> Dict[str, Any]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(
                cursor,
                "SELECT id FROM china_sourcing_packages WHERE project_id = ? AND package_name = ?;",
                (project_id, pkg["package_name"]),
            )
            existing = cursor.fetchone()
            vals = (
                pkg["origin_hub"], pkg.get("quantity_desc", pkg.get("quantity", "")),
                float(pkg["china_fob_usd"]), float(pkg["sea_freight_usd"]),
                float(pkg["customs_duty_ghs"]), float(pkg["port_clearing_ghs"]),
                float(pkg["local_haulage_ghs"]), float(pkg["china_landed_total_ghs"]),
                float(pkg["local_accra_total_ghs"]), int(pkg.get("lead_time_days", 50)),
                pkg.get("procurement_window", ""), pkg.get("risk_mitigation", ""),
                pkg.get("quote_status", "ESTIMATE"),
            )
            if existing:
                self._execute(
                    cursor,
                    """
                    UPDATE china_sourcing_packages SET
                        origin_hub = ?, quantity_desc = ?, china_fob_usd = ?, sea_freight_usd = ?,
                        customs_duty_ghs = ?, port_clearing_ghs = ?, local_haulage_ghs = ?,
                        china_landed_total_ghs = ?, local_accra_total_ghs = ?, lead_time_days = ?,
                        procurement_window = ?, risk_mitigation = ?, quote_status = ?
                    WHERE id = ?;
                    """,
                    vals + (existing["id"],),
                )
            else:
                self._execute(
                    cursor,
                    """
                    INSERT INTO china_sourcing_packages (
                        project_id, package_name, origin_hub, quantity_desc,
                        china_fob_usd, sea_freight_usd, customs_duty_ghs,
                        port_clearing_ghs, local_haulage_ghs, china_landed_total_ghs,
                        local_accra_total_ghs, lead_time_days, procurement_window,
                        risk_mitigation, quote_status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (project_id, pkg["package_name"]) + vals,
                )
        return [p for p in self.list_china_sourcing_packages(project_id) if p["package_name"] == pkg["package_name"]][0]

    # -------------------------------------------------------------
    # SCHEDULE & MILESTONES REPOSITORY
    # -------------------------------------------------------------
    def list_schedule_tasks(self, project_id: int = 1) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(cursor, "SELECT * FROM schedule_tasks WHERE project_id = ? ORDER BY id ASC;", (project_id,))
            rows = []
            for r in cursor.fetchall():
                d = dict(r)
                d["dependencies"] = json.loads(d.get("dependencies_json") or "[]")
                d["is_critical_path"] = bool(d.get("is_critical", 0))
                rows.append(d)
            return rows

    def update_schedule_task(self, project_id: int, task_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(
                cursor,
                "SELECT * FROM schedule_tasks WHERE project_id = ? AND task_id = ?;",
                (project_id, task_id),
            )
            row = cursor.fetchone()
            if not row:
                raise ValueError(f"Schedule task {task_id!r} not found for project {project_id}.")
            cur = dict(row)
            progress = float(updates.get("progress_pct", cur["progress_pct"]))
            planned = float(updates.get("planned_value_ghs", cur["budget_ghs"]))
            earned = float(updates.get("earned_value_ghs", round(planned * (progress / 100.0), 2)))
            actual_cost = float(updates.get("actual_cost_ghs", cur.get("actual_cost_ghs", 0.0)))
            start_d = updates.get("start_date", cur["start_date"])
            end_d = updates.get("end_date", cur["end_date"])
            s_dt = datetime.datetime.strptime(start_d, "%Y-%m-%d").date()
            e_dt = datetime.datetime.strptime(end_d, "%Y-%m-%d").date()
            if e_dt < s_dt:
                raise ValueError("end_date cannot be earlier than start_date.")
            duration_days = (e_dt - s_dt).days + 1
            now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            self._execute(
                cursor,
                """
                UPDATE schedule_tasks SET
                    start_date = ?, end_date = ?, duration_days = ?, progress_pct = ?,
                    budget_ghs = ?, earned_value_ghs = ?, actual_cost_ghs = ?,
                    assigned_contractor = ?, actual_start_date = ?, actual_end_date = ?, updated_at = ?
                WHERE id = ?;
                """,
                (
                    start_d, end_d, duration_days, progress,
                    planned, earned, actual_cost,
                    updates.get("contractor", cur["assigned_contractor"]),
                    updates.get("actual_start_date", cur.get("actual_start_date")),
                    updates.get("actual_end_date", cur.get("actual_end_date")),
                    now_str, cur["id"],
                ),
            )
        return [t for t in self.list_schedule_tasks(project_id) if t["task_id"] == task_id][0]

    def list_schedule_milestones(self, project_id: int = 1) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(cursor, "SELECT * FROM schedule_milestones WHERE project_id = ? ORDER BY id ASC;", (project_id,))
            return [
                {
                    "date": r["milestone_date"],
                    "title": r["title"],
                    "status": r["status"],
                    "critical": bool(r["critical"]),
                }
                for r in cursor.fetchall()
            ]

    # -------------------------------------------------------------
    # DRAWINGS & ANNOTATIONS REPOSITORY
    # -------------------------------------------------------------
    def list_drawing_files(self, project_id: int = 1) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(cursor, "SELECT * FROM drawing_files WHERE project_id = ? ORDER BY file_name ASC;", (project_id,))
            return [dict(r) for r in cursor.fetchall()]

    def get_drawing_file(self, project_id: int, file_name: str) -> Optional[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(cursor, "SELECT * FROM drawing_files WHERE project_id = ? AND file_name = ?;", (project_id, file_name))
            row = cursor.fetchone()
            return dict(row) if row else None

    def upsert_drawing_file(self, project_id: int, info: Dict[str, Any]) -> Dict[str, Any]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(
                cursor,
                "SELECT id FROM drawing_files WHERE project_id = ? AND file_name = ?;",
                (project_id, info["file_name"]),
            )
            existing = cursor.fetchone()
            if existing:
                self._execute(
                    cursor,
                    """
                    UPDATE drawing_files SET
                        storage_key = ?, file_type = ?, file_size_bytes = ?,
                        total_pages = ?, scale_label = ?, upload_date = ?, uploaded_by = ?
                    WHERE id = ?;
                    """,
                    (
                        info["storage_key"], info["file_type"], int(info["file_size_bytes"]),
                        int(info["total_pages"]), info.get("scale_label", "1:100"),
                        info["upload_date"], info.get("uploaded_by", "Quantity Surveyor"),
                        existing["id"],
                    ),
                )
            else:
                self._execute(
                    cursor,
                    """
                    INSERT INTO drawing_files (
                        project_id, file_name, storage_key, file_type, file_size_bytes,
                        total_pages, scale_label, upload_date, uploaded_by, is_baseline
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        project_id, info["file_name"], info["storage_key"], info["file_type"],
                        int(info["file_size_bytes"]), int(info["total_pages"]),
                        info.get("scale_label", "1:100"), info["upload_date"],
                        info.get("uploaded_by", "Quantity Surveyor"), int(info.get("is_baseline", 0)),
                    ),
                )
        return self.get_drawing_file(project_id, info["file_name"]) or {}

    def list_drawing_annotations(self, project_id: int, file_name: str, page_number: int) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(
                cursor,
                """
                SELECT * FROM drawing_annotations
                WHERE project_id = ? AND file_name = ? AND page_number = ?
                ORDER BY id ASC;
                """,
                (project_id, file_name, page_number),
            )
            rows = []
            for r in cursor.fetchall():
                d = dict(r)
                d["polygon_coords"] = json.loads(d.get("polygon_coords_json") or "[]")
                rows.append(d)
            return rows

    def upsert_drawing_annotation(self, project_id: int, file_name: str, page_number: int, anno: Dict[str, Any]):
        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        poly_json = json.dumps(anno.get("polygon_coords", []))
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(
                cursor,
                """
                SELECT id FROM drawing_annotations
                WHERE project_id = ? AND file_name = ? AND page_number = ? AND annotation_id = ?;
                """,
                (project_id, file_name, page_number, anno["annotation_id"]),
            )
            existing = cursor.fetchone()
            if existing:
                self._execute(
                    cursor,
                    """
                    UPDATE drawing_annotations SET
                        sheet_reference = ?, element_category = ?, element_name = ?,
                        dimension_string = ?, extracted_value = ?, unit = ?,
                        measurement_method = ?, confidence_score = ?, verification_status = ?,
                        rag_status = ?, notes = ?, polygon_coords_json = ?,
                        updated_by = ?, updated_at = ?
                    WHERE id = ?;
                    """,
                    (
                        anno["sheet_reference"], anno["element_category"], anno["element_name"],
                        anno["dimension_string"], float(anno["extracted_value"]), anno["unit"],
                        anno.get("measurement_method", "User manual verification"),
                        float(anno.get("confidence_score", 1.0)),
                        anno.get("verification_status", "USER_ENTERED"),
                        anno.get("rag_status", "GREEN"),
                        anno.get("notes", ""), poly_json,
                        anno.get("updated_by", "Quantity Surveyor"), now_str, existing["id"],
                    ),
                )
            else:
                self._execute(
                    cursor,
                    """
                    INSERT INTO drawing_annotations (
                        project_id, file_name, page_number, annotation_id, sheet_reference,
                        element_category, element_name, dimension_string, extracted_value, unit,
                        measurement_method, confidence_score, verification_status, rag_status,
                        notes, polygon_coords_json, updated_by, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        project_id, file_name, page_number, anno["annotation_id"], anno["sheet_reference"],
                        anno["element_category"], anno["element_name"], anno["dimension_string"],
                        float(anno["extracted_value"]), anno["unit"],
                        anno.get("measurement_method", "User manual verification"),
                        float(anno.get("confidence_score", 1.0)),
                        anno.get("verification_status", "USER_ENTERED"),
                        anno.get("rag_status", "GREEN"),
                        anno.get("notes", ""), poly_json,
                        anno.get("updated_by", "Quantity Surveyor"), now_str,
                    ),
                )

    # -------------------------------------------------------------
    # PLAN REVISIONS & AUDIT TRAIL CRUD
    # -------------------------------------------------------------
    def _insert_plan_revision_row(self, cursor, project_id: int, rev: Dict[str, Any]):
        rev_tag = rev.get("revision_tag")
        rev_id = rev.get("revision_id") or rev_tag
        params = (
            project_id,
            rev_id,
            rev_tag,
            rev.get("plan_name"),
            rev.get("file_type", "PDF"),
            float(rev.get("gross_floor_area_m2", 0.0)),
            float(rev.get("net_usable_floor_area_m2", 0.0)),
            float(rev.get("external_wall_length_m", 0.0)),
            float(rev.get("wall_thickness_mm", 150.0)),
            int(rev.get("detected_spaces_count", 0)),
            rev.get("scale_label", "1:100"),
            float(rev.get("essential_direct_cost_ghs", 0.0)),
            float(rev.get("essential_direct_cost_usd", 0.0)),
            float(rev.get("contingency_10pct_ghs", 0.0)),
            float(rev.get("contingency_10pct_usd", 0.0)),
            float(rev.get("grand_total_budget_ghs", 0.0)),
            float(rev.get("grand_total_budget_usd", 0.0)),
            float(rev.get("optional_upgrades_ghs", 0.0)),
            float(rev.get("exchange_rate", 16.0)),
            float(rev.get("cost_per_m2_ghs", 0.0)),
            float(rev.get("cost_per_m2_usd", 0.0)),
            rev.get("upload_timestamp", datetime.datetime.now().strftime("%Y-%m-%d %H:%M")),
            rev.get("author", "Quantity Surveyor"),
            1 if rev.get("is_active_baseline") else 0,
            rev.get("revision_notes", rev.get("notes", "")),
            json.dumps(rev.get("phase_subtotals_ghs", {})),
            json.dumps(rev.get("phase_subtotals_usd", {})),
            json.dumps(rev.get("boq_data", {})),
            int(rev.get("total_items_count", 0)),
        )
        if self.backend == "mysql":
            self._execute(
                cursor,
                """
                INSERT INTO plan_revisions (
                    project_id, revision_id, revision_tag, plan_name, file_type,
                    gross_floor_area_m2, net_usable_floor_area_m2, external_wall_length_m,
                    wall_thickness_mm, detected_spaces_count, scale_label,
                    essential_direct_cost_ghs, essential_direct_cost_usd,
                    contingency_10pct_ghs, contingency_10pct_usd,
                    grand_total_budget_ghs, grand_total_budget_usd,
                    optional_upgrades_ghs, exchange_rate, cost_per_m2_ghs, cost_per_m2_usd,
                    upload_timestamp, author, is_active_baseline, notes,
                    phase_subtotals_json, phase_subtotals_usd_json, boq_snapshot_json, total_items_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON DUPLICATE KEY UPDATE
                    project_id = VALUES(project_id),
                    revision_id = VALUES(revision_id),
                    plan_name = VALUES(plan_name),
                    gross_floor_area_m2 = VALUES(gross_floor_area_m2),
                    grand_total_budget_ghs = VALUES(grand_total_budget_ghs),
                    grand_total_budget_usd = VALUES(grand_total_budget_usd),
                    cost_per_m2_ghs = VALUES(cost_per_m2_ghs),
                    is_active_baseline = VALUES(is_active_baseline),
                    notes = VALUES(notes),
                    phase_subtotals_json = VALUES(phase_subtotals_json),
                    phase_subtotals_usd_json = VALUES(phase_subtotals_usd_json),
                    boq_snapshot_json = VALUES(boq_snapshot_json),
                    total_items_count = VALUES(total_items_count);
                """,
                params,
            )
        else:
            self._execute(
                cursor,
                """
                INSERT OR REPLACE INTO plan_revisions (
                    project_id, revision_id, revision_tag, plan_name, file_type,
                    gross_floor_area_m2, net_usable_floor_area_m2, external_wall_length_m,
                    wall_thickness_mm, detected_spaces_count, scale_label,
                    essential_direct_cost_ghs, essential_direct_cost_usd,
                    contingency_10pct_ghs, contingency_10pct_usd,
                    grand_total_budget_ghs, grand_total_budget_usd,
                    optional_upgrades_ghs, exchange_rate, cost_per_m2_ghs, cost_per_m2_usd,
                    upload_timestamp, author, is_active_baseline, notes,
                    phase_subtotals_json, phase_subtotals_usd_json, boq_snapshot_json, total_items_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                params,
            )

    def save_plan_revision(self, project_id: int, rev: Dict[str, Any]):
        """Insert or update a plan revision audit record transactionally."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if rev.get("is_active_baseline"):
                self._execute(cursor, "UPDATE plan_revisions SET is_active_baseline = 0 WHERE project_id = ?;", (project_id,))
            self._insert_plan_revision_row(cursor, project_id, rev)

    def list_plan_revisions(self, project_id: int = 1) -> List[Dict[str, Any]]:
        """List all chronological plan revisions for a project."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(
                cursor,
                "SELECT * FROM plan_revisions WHERE project_id = ? ORDER BY id ASC;",
                (project_id,),
            )
            revisions = []
            for row in cursor.fetchall():
                r = dict(row)
                r["is_active_baseline"] = bool(r.get("is_active_baseline", 0))
                r["revision_id"] = r.get("revision_id") or r.get("revision_tag")
                r["revision_notes"] = r.get("notes") or ""
                r["phase_subtotals_ghs"] = json.loads(r.get("phase_subtotals_json") or "{}")
                r["phase_subtotals_usd"] = json.loads(r.get("phase_subtotals_usd_json") or "{}")
                revisions.append(r)
            return revisions

    def activate_plan_revision(self, project_id: int, revision_key: str) -> Optional[Dict[str, Any]]:
        """Transactionally mark a revision as the active baseline for a project."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(
                cursor,
                """
                SELECT id FROM plan_revisions
                WHERE project_id = ? AND (revision_id = ? OR revision_tag = ?);
                """,
                (project_id, revision_key, revision_key),
            )
            target = cursor.fetchone()
            if not target:
                return None
            self._execute(cursor, "UPDATE plan_revisions SET is_active_baseline = 0 WHERE project_id = ?;", (project_id,))
            self._execute(cursor, "UPDATE plan_revisions SET is_active_baseline = 1 WHERE id = ?;", (target["id"],))
        for r in self.list_plan_revisions(project_id):
            if r["revision_id"] == revision_key or r["revision_tag"] == revision_key:
                return r
        return None

    def import_legacy_history_json(self, json_path: str, project_id: int = 1) -> int:
        """Idempotently import revisions from a legacy plan_boq_history.json file."""
        if not os.path.exists(json_path):
            raise FileNotFoundError(f"Legacy history file not found: {json_path}")
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            raise ValueError("Legacy history JSON must be a list of revision snapshots.")

        imported = 0
        with self.get_connection() as conn:
            cursor = conn.cursor()
            for item in data:
                tag = item.get("revision_tag")
                if not tag:
                    continue
                self._execute(
                    cursor,
                    "SELECT 1 AS ok FROM plan_revisions WHERE revision_tag = ?;",
                    (tag,),
                )
                if cursor.fetchone() is not None:
                    continue
                self._insert_plan_revision_row(cursor, project_id, item)
                imported += 1
        return imported

    # -------------------------------------------------------------
    # LOCATIONS & MONTE CARLO CONFIG REPOSITORY
    # -------------------------------------------------------------
    def list_location_regions(self) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT r.*, COUNT(m.mmda_id) AS mmdas_count
                FROM location_regions r
                LEFT JOIN location_mmdas m ON r.region_id = m.region_id
                GROUP BY r.region_id
                ORDER BY r.name ASC;
                """
            )
            return [dict(r) for r in cursor.fetchall()]

    def list_location_mmdas(self, region_id: Optional[str] = None) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if region_id:
                self._execute(
                    cursor,
                    "SELECT * FROM location_mmdas WHERE region_id = ? ORDER BY name ASC;",
                    (region_id.upper(),),
                )
            else:
                cursor.execute("SELECT * FROM location_mmdas ORDER BY region_id ASC, name ASC;")
            return [dict(r) for r in cursor.fetchall()]

    def get_monte_carlo_config(self, project_id: int = 1) -> Dict[str, Any]:
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(cursor, "SELECT * FROM monte_carlo_configs WHERE project_id = ?;", (project_id,))
            row = cursor.fetchone()
            if not row:
                return dict(DEFAULT_MONTE_CARLO_CONFIG)
            cfg = json.loads(row["config_json"])
            cfg["iterations"] = int(row["iterations"])
            cfg["random_seed"] = int(row["random_seed"])
            return cfg

    def save_monte_carlo_config(self, project_id: int, cfg: Dict[str, Any]) -> Dict[str, Any]:
        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.get_connection() as conn:
            cursor = conn.cursor()
            self._execute(cursor, "SELECT 1 AS ok FROM monte_carlo_configs WHERE project_id = ?;", (project_id,))
            exists = cursor.fetchone() is not None
            if exists:
                self._execute(
                    cursor,
                    "UPDATE monte_carlo_configs SET iterations = ?, random_seed = ?, config_json = ?, updated_at = ? WHERE project_id = ?;",
                    (int(cfg["iterations"]), int(cfg["random_seed"]), json.dumps(cfg), now_str, project_id),
                )
            else:
                self._execute(
                    cursor,
                    "INSERT INTO monte_carlo_configs (project_id, iterations, random_seed, config_json, updated_at) VALUES (?, ?, ?, ?, ?);",
                    (project_id, int(cfg["iterations"]), int(cfg["random_seed"]), json.dumps(cfg), now_str),
                )
        return self.get_monte_carlo_config(project_id)

    # -------------------------------------------------------------
    # SQLITE -> ACTIVE DATABASE MIGRATION
    # -------------------------------------------------------------
    def migrate_from_sqlite(self, source_db_path: Optional[str] = None, overwrite: bool = False) -> Dict[str, int]:
        """
        Copy all table records from a SQLite database into the active database.
        By default (`overwrite=False`), refuses to overwrite non-empty target operational tables.
        """
        src_path = source_db_path or self.db_path or self.default_sqlite_path
        if not os.path.exists(src_path):
            raise FileNotFoundError(f"Source SQLite database not found at: {src_path}")

        src_conn = sqlite3.connect(src_path)
        src_conn.row_factory = sqlite3.Row
        migrated_counts: Dict[str, int] = {}

        try:
            src_cur = src_conn.cursor()
            src_tables = {
                r[0]
                for r in src_cur.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
            }

            with self.get_connection() as dest_conn:
                dest_cur = dest_conn.cursor()
                if not overwrite:
                    dest_cur.execute("SELECT COUNT(*) AS cnt FROM projects;")
                    if int(dest_cur.fetchone()["cnt"]) > 0:
                        raise RuntimeError(
                            "Target database already contains project records. "
                            "Pass overwrite=True only on a verified disposable target or after taking a backup."
                        )
                else:
                    for tbl in reversed(self.MIGRATION_ORDER):
                        dest_cur.execute(f"DELETE FROM {tbl};")

                for tbl in self.MIGRATION_ORDER:
                    if tbl not in src_tables:
                        migrated_counts[tbl] = 0
                        continue
                    src_cur.execute(f"SELECT * FROM {tbl};")
                    rows = [dict(r) for r in src_cur.fetchall()]
                    if not rows:
                        migrated_counts[tbl] = 0
                        continue

                    if tbl in ("location_regions", "location_mmdas") and not overwrite:
                        dest_cur.execute(f"SELECT COUNT(*) AS cnt FROM {tbl};")
                        if int(dest_cur.fetchone()["cnt"]) > 0:
                            migrated_counts[tbl] = 0
                            continue

                    # Only migrate columns present in destination schema
                    if self.backend == "mysql":
                        dest_cur.execute(
                            "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
                            "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s;",
                            (self.mysql_config["database"], tbl),
                        )
                        dest_cols = {r["COLUMN_NAME"] for r in dest_cur.fetchall()}
                    else:
                        dest_cur.execute(f"PRAGMA table_info({tbl});")
                        dest_cols = {r["name"] for r in dest_cur.fetchall()}

                    cols = [c for c in rows[0].keys() if c in dest_cols]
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
    def get_database_status(self, include_paths: bool = False) -> Dict[str, Any]:
        """Return statistics on database tables, row counts, and size."""
        counts = {}
        size_kb = 0.0

        with self.get_connection() as conn:
            cursor = conn.cursor()
            for tbl in self.TABLES:
                cursor.execute(f"SELECT COUNT(*) AS c FROM {tbl};")
                counts[tbl] = int(cursor.fetchone()["c"])

            if self.backend == "mysql" and self.mysql_config:
                cursor.execute(
                    "SELECT COALESCE(SUM(DATA_LENGTH + INDEX_LENGTH), 0) AS bytes "
                    "FROM information_schema.TABLES WHERE TABLE_SCHEMA = %s;",
                    (self.mysql_config["database"],),
                )
                total_bytes = float(cursor.fetchone()["bytes"] or 0)
                size_kb = round(total_bytes / 1024.0, 2)
            else:
                file_size_bytes = os.path.getsize(self.db_path) if os.path.exists(self.db_path) else 0
                size_kb = round(file_size_bytes / 1024.0, 2)

        result: Dict[str, Any] = {
            "status": "ONLINE",
            "backend": self.backend,
            "engine": "MySQL (PyMySQL)" if self.backend == "mysql" else "SQLite 3 (WAL mode)",
            "database_size_kb": size_kb,
            "table_counts": counts,
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        if include_paths:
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
            try:
                src_conn.backup(dest_conn)
            finally:
                dest_conn.close()

        return dest_path
