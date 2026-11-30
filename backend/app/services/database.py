"""
Database Management Service for ApataIQ
ApataIQ — Intelligent Construction QS & Real Estate Feasibility System
Project: Augustus Frimpong Residential Development — Greater Accra, Ghana

Provides persistent relational storage (SQLite with PostgreSQL compatibility)
for project parameters, 20-column BOQ items, architectural plan revisions,
procurement RFQs, purchase orders, market prices, and construction schedule tasks.
"""

import os
import json
import sqlite3
import datetime
from typing import Dict, Any, List, Optional


class DatabaseEngine:
    def __init__(self, db_path: Optional[str] = None):
        if db_path is None:
            # Set default SQLite path in backend/data/apataiq.db
            base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
            data_dir = os.path.join(base_dir, "data")
            os.makedirs(data_dir, exist_ok=True)
            self.db_path = os.path.join(data_dir, "apataiq.db")
        else:
            self.db_path = db_path

        self._init_database()

    def get_connection(self) -> sqlite3.Connection:
        """Create a thread-safe connection with Row factory enabled."""
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _init_database(self):
        """Create all required tables if they do not exist."""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # 1. Projects Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS projects (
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

            # 2. Project Parameters Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS project_parameters (
                project_id INTEGER PRIMARY KEY,
                exchange_rate_ghs_usd REAL DEFAULT 16.00,
                budget_exchange_rate REAL DEFAULT 16.00,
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
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            );
            """)

            # 3. BOQ Items Table (20 Columns)
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS boq_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER,
                item_number TEXT NOT NULL,
                phase TEXT NOT NULL,
                description TEXT NOT NULL,
                material_spec TEXT,
                unit TEXT NOT NULL,
                quantity REAL NOT NULL,
                material_unit_cost REAL DEFAULT 0.0,
                labour_unit_cost REAL DEFAULT 0.0,
                equipment_unit_cost REAL DEFAULT 0.0,
                transport_cost REAL DEFAULT 0.0,
                total_unit_rate REAL NOT NULL,
                total_cost_ghs REAL NOT NULL,
                total_cost_usd REAL NOT NULL,
                supplier TEXT,
                price_source TEXT,
                confidence TEXT DEFAULT 'GREEN',
                procurement_status TEXT DEFAULT 'Uncommitted',
                actual_spent REAL DEFAULT 0.0,
                variance REAL DEFAULT 0.0,
                remarks TEXT,
                is_china_sourced INTEGER DEFAULT 0,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            );
            """)

            # 4. Plan Revisions & History Snapshots Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS plan_revisions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER,
                revision_tag TEXT UNIQUE NOT NULL,
                plan_name TEXT NOT NULL,
                file_type TEXT DEFAULT 'PDF',
                gross_floor_area_m2 REAL NOT NULL,
                grand_total_budget_ghs REAL NOT NULL,
                grand_total_budget_usd REAL NOT NULL,
                cost_per_m2_ghs REAL NOT NULL,
                upload_timestamp TEXT NOT NULL,
                is_active_baseline INTEGER DEFAULT 0,
                notes TEXT,
                phase_subtotals_json TEXT,
                boq_snapshot_json TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            );
            """)

            # 5. Market Prices Historical Database
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS market_prices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                material_name TEXT NOT NULL,
                category TEXT NOT NULL,
                specification TEXT,
                supplier TEXT NOT NULL,
                location TEXT NOT NULL,
                region_id TEXT DEFAULT 'GAR',
                unit TEXT NOT NULL,
                min_price REAL NOT NULL,
                median_price REAL NOT NULL,
                max_price REAL NOT NULL,
                selected_price REAL NOT NULL,
                transport_cost REAL DEFAULT 0.0,
                last_verified_date TEXT NOT NULL,
                verification_status TEXT DEFAULT 'VERIFIED_QUOTATION'
            );
            """)

            # 6. Procurement RFQs Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS procurement_rfqs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                rfq_id TEXT UNIQUE NOT NULL,
                material_category TEXT NOT NULL,
                item_description TEXT NOT NULL,
                required_quantity REAL NOT NULL,
                unit TEXT NOT NULL,
                recommended_supplier TEXT NOT NULL,
                savings_ghs REAL DEFAULT 0.0,
                status TEXT DEFAULT 'EVALUATED',
                suppliers_json TEXT NOT NULL
            );
            """)

            # 7. Purchase Orders Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS purchase_orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                po_number TEXT UNIQUE NOT NULL,
                supplier_name TEXT NOT NULL,
                item_description TEXT NOT NULL,
                quantity REAL NOT NULL,
                unit TEXT NOT NULL,
                unit_price_ghs REAL NOT NULL,
                total_amount_ghs REAL NOT NULL,
                total_amount_usd REAL NOT NULL,
                issue_date TEXT NOT NULL,
                expected_delivery_date TEXT NOT NULL,
                status TEXT NOT NULL,
                payment_terms TEXT NOT NULL
            );
            """)

            # 8. Schedule Tasks Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS schedule_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id TEXT UNIQUE NOT NULL,
                task_name TEXT NOT NULL,
                wbs_code TEXT NOT NULL,
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                duration_days INTEGER NOT NULL,
                progress_pct REAL DEFAULT 0.0,
                is_critical INTEGER DEFAULT 0,
                assigned_contractor TEXT NOT NULL,
                budget_ghs REAL NOT NULL
            );
            """)

            conn.commit()

        # Seed initial project if empty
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
                conn.commit()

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
                cursor.execute("DELETE FROM market_prices;")
                for p in mpe.list_all_prices():
                    cursor.execute("""
                    INSERT INTO market_prices (
                        material_name, category, specification, supplier, location,
                        region_id, unit, min_price, median_price, max_price,
                        selected_price, transport_cost, last_verified_date, verification_status
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """, (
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
                        p.get("verification_status", "VERIFIED_QUOTATION")
                    ))

                # 4. Seed RFQs & Purchase Orders
                pe = ProcurementEngine()
                cursor.execute("DELETE FROM procurement_rfqs;")
                for rfq in pe.get_rfq_comparisons():
                    cursor.execute("""
                    INSERT INTO procurement_rfqs (rfq_id, material_category, item_description, required_quantity, unit, recommended_supplier, savings_ghs, status, suppliers_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """, (
                        rfq.rfq_id, rfq.material_category, rfq.item_description, rfq.required_quantity,
                        rfq.unit, rfq.recommended_supplier, rfq.savings_ghs, rfq.status,
                        json.dumps([s if isinstance(s, dict) else s.model_dump() for s in rfq.suppliers])
                    ))

                cursor.execute("DELETE FROM purchase_orders;")
                for po in pe.get_purchase_orders():
                    cursor.execute("""
                    INSERT INTO purchase_orders (po_number, supplier_name, item_description, quantity, unit, unit_price_ghs, total_amount_ghs, total_amount_usd, issue_date, expected_delivery_date, status, payment_terms)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """, (
                        po.po_number, po.supplier_name, po.item_description, po.quantity, po.unit,
                        po.unit_price_ghs, po.total_amount_ghs, po.total_amount_usd, po.issue_date,
                        po.expected_delivery_date, po.status, po.payment_terms
                    ))

                # 5. Seed Schedule Tasks
                se = SchedulingEngine()
                full_sched = se.get_full_schedule()
                cursor.execute("DELETE FROM schedule_tasks;")
                for task in full_sched.get("tasks", []):
                    cursor.execute("""
                    INSERT INTO schedule_tasks (task_id, task_name, wbs_code, start_date, end_date, duration_days, progress_pct, is_critical, assigned_contractor, budget_ghs)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """, (
                        task.get("task_id", ""), task.get("task_name", ""), task.get("wbs_code", ""),
                        task.get("start_date", ""), task.get("end_date", ""), task.get("duration_days", 0),
                        task.get("progress_pct", 0.0), 1 if task.get("is_critical") else 0,
                        task.get("contractor", ""), task.get("budget_ghs", 0.0)
                    ))

                conn.commit()
        except Exception as e:
            print(f"[DatabaseEngine] Warning during seed: {e}")

    # -------------------------------------------------------------
    # PROJECT & PARAMETERS CRUD
    # -------------------------------------------------------------
    def get_project_inputs(self, project_id: int = 1) -> Dict[str, Any]:
        """Fetch joined project and parameter record."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT p.*, pp.*
            FROM projects p
            LEFT JOIN project_parameters pp ON p.id = pp.project_id
            WHERE p.id = ?;
            """, (project_id,))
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
            "holding_period_months"
        }

        with self.get_connection() as conn:
            cursor = conn.cursor()
            p_updates = {k: v for k, v in updates.items() if k in project_fields}
            param_updates = {k: v for k, v in updates.items() if k not in project_fields}

            if "china_sourcing_enabled" in param_updates:
                param_updates["china_sourcing_enabled"] = 1 if param_updates["china_sourcing_enabled"] else 0

            if p_updates:
                p_updates["updated_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                set_clause = ", ".join([f"{k} = ?" for k in p_updates.keys()])
                cursor.execute(f"UPDATE projects SET {set_clause} WHERE id = ?;", list(p_updates.values()) + [project_id])

            if param_updates:
                param_updates["updated_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                set_clause = ", ".join([f"{k} = ?" for k in param_updates.keys()])
                cursor.execute(f"UPDATE project_parameters SET {set_clause} WHERE project_id = ?;", list(param_updates.values()) + [project_id])

            conn.commit()
            return True

    # -------------------------------------------------------------
    # BOQ PERSISTENCE CRUD
    # -------------------------------------------------------------
    def save_boq_items(self, project_id: int, items: List[Dict[str, Any]]):
        """Replace all BOQ items for a given project."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM boq_items WHERE project_id = ?;", (project_id,))
            for item in items:
                cursor.execute("""
                INSERT INTO boq_items (
                    project_id, item_number, phase, description, material_spec,
                    unit, quantity, material_unit_cost, labour_unit_cost, equipment_unit_cost,
                    transport_cost, total_unit_rate, total_cost_ghs, total_cost_usd,
                    supplier, price_source, confidence, procurement_status, actual_spent,
                    variance, remarks, is_china_sourced
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """, (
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
                    1 if item.get("is_china_sourced") else 0
                ))
            conn.commit()

    def get_boq_items(self, project_id: int = 1) -> List[Dict[str, Any]]:
        """Retrieve stored BOQ line items."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM boq_items WHERE project_id = ? ORDER BY id ASC;", (project_id,))
            return [dict(row) for row in cursor.fetchall()]

    # -------------------------------------------------------------
    # PLAN REVISIONS & AUDIT TRAIL CRUD
    # -------------------------------------------------------------
    def save_plan_revision(self, project_id: int, rev: Dict[str, Any]):
        """Insert or update a plan revision audit record."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if rev.get("is_active_baseline"):
                cursor.execute("UPDATE plan_revisions SET is_active_baseline = 0 WHERE project_id = ?;", (project_id,))

            cursor.execute("""
            INSERT OR REPLACE INTO plan_revisions (
                project_id, revision_tag, plan_name, file_type, gross_floor_area_m2,
                grand_total_budget_ghs, grand_total_budget_usd, cost_per_m2_ghs,
                upload_timestamp, is_active_baseline, notes, phase_subtotals_json, boq_snapshot_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
            """, (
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
                json.dumps(rev.get("boq_data", {}))
            ))
            conn.commit()

    def list_plan_revisions(self, project_id: int = 1) -> List[Dict[str, Any]]:
        """List all chronological plan revisions for a project."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT id, project_id, revision_tag, plan_name, file_type, gross_floor_area_m2,
                   grand_total_budget_ghs, grand_total_budget_usd, cost_per_m2_ghs,
                   upload_timestamp, is_active_baseline, notes
            FROM plan_revisions
            WHERE project_id = ?
            ORDER BY id ASC;
            """, (project_id,))
            revisions = []
            for row in cursor.fetchall():
                r = dict(row)
                r["is_active_baseline"] = bool(r["is_active_baseline"])
                revisions.append(r)
            return revisions

    # -------------------------------------------------------------
    # DATABASE STATUS & BACKUP
    # -------------------------------------------------------------
    def get_database_status(self) -> Dict[str, Any]:
        """Return statistics on database tables, row counts, and file size."""
        file_size_bytes = os.path.getsize(self.db_path) if os.path.exists(self.db_path) else 0
        counts = {}
        with self.get_connection() as conn:
            cursor = conn.cursor()
            for tbl in ["projects", "project_parameters", "boq_items", "plan_revisions", "market_prices", "procurement_rfqs", "purchase_orders", "schedule_tasks"]:
                try:
                    cursor.execute(f"SELECT COUNT(*) as c FROM {tbl};")
                    counts[tbl] = cursor.fetchone()["c"]
                except Exception:
                    counts[tbl] = 0

        return {
            "status": "ONLINE",
            "engine": "SQLite 3 (WAL mode)",
            "database_path": self.db_path,
            "database_size_kb": round(file_size_bytes / 1024.0, 2),
            "table_counts": counts,
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

    def backup_database(self, backup_dir: Optional[str] = None) -> str:
        """Create a hot backup of the SQLite database."""
        if backup_dir is None:
            base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
            backup_dir = os.path.join(base_dir, "data", "cache")
        os.makedirs(backup_dir, exist_ok=True)
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        dest_path = os.path.join(backup_dir, f"apataiq_backup_{timestamp}.db")
        
        with self.get_connection() as src_conn:
            dest_conn = sqlite3.connect(dest_path)
            src_conn.backup(dest_conn)
            dest_conn.close()

        return dest_path
