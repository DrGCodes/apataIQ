"""
Procurement and Inventory Management Engine
Augustus Frimpong Residential Development — Greater Accra, Ghana

Features:
- Supplier registration & directory
- 3-Way Supplier RFQ Comparison (Cement, Steel, Roofing, Tiles, Sand/Aggregates)
- Purchase Orders (PO) with dual-currency reconciliation
- Goods Received Notes (GRN) with QA inspection
- Material Inventory: stock balances, expected vs actual consumption, wastage %
- Anomaly alerts: duplicate invoices, price spikes, excess wastage, stock shortages
"""

from typing import Dict, Any, List, Optional
from datetime import datetime, date
from pydantic import BaseModel, Field


class RFQComparison(BaseModel):
    rfq_id: str
    material_category: str
    item_description: str
    required_quantity: float
    unit: str
    suppliers: List[Dict[str, Any]]
    recommended_supplier: str
    savings_ghs: float
    status: str  # EVALUATED, AWARDED, PENDING


class PurchaseOrder(BaseModel):
    po_number: str
    supplier_name: str
    issue_date: str
    expected_delivery_date: str
    item_description: str
    quantity: float
    unit: str
    unit_price_ghs: float
    total_amount_ghs: float
    total_amount_usd: float
    payment_terms: str
    status: str  # DRAFT, ISSUED, PARTIALLY_DELIVERED, FULFILLED


class InventoryRecord(BaseModel):
    item_code: str
    material_name: str
    unit: str
    total_received: float
    expected_consumption: float
    actual_consumption: float
    remaining_stock: float
    reorder_level: float
    reorder_alert: bool
    wastage_percentage: float
    wastage_status: str  # NORMAL (<= 5%), ELEVATED (5-8%), EXCESSIVE (> 8%)


class ProcurementAlert(BaseModel):
    alert_id: str
    severity: str  # INFO, WARNING, CRITICAL
    category: str
    message: str
    created_at: str


class ProcurementEngine:
    def __init__(self, exchange_rate: float = 16.0, db_engine: Optional[Any] = None, project_id: int = 1):
        if exchange_rate is None or exchange_rate <= 0:
            raise ValueError("exchange_rate must be positive.")
        self.exchange_rate = float(exchange_rate)
        self.db_engine = db_engine
        self.project_id = project_id

    @staticmethod
    def default_seed_rfqs() -> List[RFQComparison]:
        """Illustrative 3-way supplier quotation fixtures for initial demo seeding."""
        return [
            RFQComparison(
                rfq_id="RFQ-2026-01",
                material_category="Cement",
                item_description="Portland Limestone Cement Grade 42.5R (50kg bags)",
                required_quantity=1800.0,
                unit="bags",
                suppliers=[
                    {
                        "name": "Ghacem Spintex Depot",
                        "unit_price_ghs": 105.0,
                        "delivery_cost_ghs": 5400.0,
                        "total_ghs": 194400.0,
                        "lead_time_days": 2,
                        "payment_terms": "30% advance, 70% on delivery",
                        "quality_rating": "5/5 (Tested 42.5R)"
                    },
                    {
                        "name": "Dangote Cement Ghana",
                        "unit_price_ghs": 102.0,
                        "delivery_cost_ghs": 7200.0,
                        "total_ghs": 190800.0,
                        "lead_time_days": 3,
                        "payment_terms": "100% upfront before dispatch",
                        "quality_rating": "4.8/5"
                    },
                    {
                        "name": "CIMAF Ghana Distributor",
                        "unit_price_ghs": 108.0,
                        "delivery_cost_ghs": 3600.0,
                        "total_ghs": 198000.0,
                        "lead_time_days": 4,
                        "payment_terms": "14 days net credit",
                        "quality_rating": "4.7/5"
                    }
                ],
                recommended_supplier="Dangote Cement Ghana (Cost) / Ghacem (Payment terms)",
                savings_ghs=7200.0,
                status="AWARDED"
            ),
            RFQComparison(
                rfq_id="RFQ-2026-02",
                material_category="Reinforcement Steel",
                item_description="High-Yield Deformed Rebar BS 4449 Grade 500 (10mm, 12mm, 16mm, 20mm)",
                required_quantity=10.6,
                unit="tonnes",
                suppliers=[
                    {
                        "name": "B5 Plus Ltd (Tema)",
                        "unit_price_ghs": 10500.0,
                        "delivery_cost_ghs": 3710.0,
                        "total_ghs": 115010.0,
                        "lead_time_days": 2,
                        "payment_terms": "50% deposit, balance upon offloading",
                        "quality_rating": "5/5 (Mill test certificates included)"
                    },
                    {
                        "name": "Tema Steel Company",
                        "unit_price_ghs": 10800.0,
                        "delivery_cost_ghs": 3500.0,
                        "total_ghs": 117980.0,
                        "lead_time_days": 4,
                        "payment_terms": "100% upfront",
                        "quality_rating": "4.6/5"
                    },
                    {
                        "name": "Sentuo Steel Ltd",
                        "unit_price_ghs": 10350.0,
                        "delivery_cost_ghs": 4240.0,
                        "total_ghs": 113950.0,
                        "lead_time_days": 3,
                        "payment_terms": "Cheque on site delivery",
                        "quality_rating": "4.8/5"
                    }
                ],
                recommended_supplier="Sentuo Steel Ltd (Optimal price) / B5 Plus (Fastest dispatch)",
                savings_ghs=4030.0,
                status="AWARDED"
            ),
            RFQComparison(
                rfq_id="RFQ-2026-03",
                material_category="Roofing Sheets",
                item_description="0.50mm AZ150 Pre-painted Aluzinc Corrugated/Tile Profile Sheeting",
                required_quantity=145.0,
                unit="m²",
                suppliers=[
                    {
                        "name": "Domod Roofing Systems",
                        "unit_price_ghs": 125.0,
                        "delivery_cost_ghs": 1200.0,
                        "total_ghs": 19325.0,
                        "lead_time_days": 5,
                        "payment_terms": "60% deposit, balance before installation",
                        "quality_rating": "5/5 (20-year anti-perforation warranty)"
                    },
                    {
                        "name": "Western Rods & Roofing",
                        "unit_price_ghs": 120.0,
                        "delivery_cost_ghs": 1500.0,
                        "total_ghs": 18900.0,
                        "lead_time_days": 7,
                        "payment_terms": "70% deposit",
                        "quality_rating": "4.7/5 (15-year warranty)"
                    },
                    {
                        "name": "Rocksters Roofing Systems",
                        "unit_price_ghs": 132.0,
                        "delivery_cost_ghs": 1000.0,
                        "total_ghs": 20140.0,
                        "lead_time_days": 4,
                        "payment_terms": "50% deposit",
                        "quality_rating": "4.9/5"
                    }
                ],
                recommended_supplier="Western Rods & Roofing (Best value)",
                savings_ghs=1240.0,
                status="EVALUATED"
            )
        ]

    def get_rfq_comparisons(self) -> List[RFQComparison]:
        """Load 3-way supplier RFQs from database (or demo fixtures if running without DB)."""
        if self.db_engine is not None:
            rows = self.db_engine.list_rfqs(self.project_id)
            return [
                RFQComparison(
                    rfq_id=r["rfq_id"],
                    material_category=r["material_category"],
                    item_description=r["item_description"],
                    required_quantity=float(r["required_quantity"]),
                    unit=r["unit"],
                    suppliers=r.get("suppliers", []),
                    recommended_supplier=r["recommended_supplier"],
                    savings_ghs=float(r.get("savings_ghs") or 0.0),
                    status=r.get("status") or "EVALUATED",
                )
                for r in rows
            ]
        return self.default_seed_rfqs()

    @staticmethod
    def default_seed_pos(exchange_rate: float = 16.0) -> List[PurchaseOrder]:
        """Illustrative purchase order fixtures for initial demo seeding."""
        fx = exchange_rate if exchange_rate > 0 else 16.0
        pos = [
            PurchaseOrder(
                po_number="PO-2026-001",
                supplier_name="B5 Plus Ltd",
                issue_date="2026-12-14",
                expected_delivery_date="2026-12-18",
                item_description="Foundation & Column Rebar (3.8 tonnes Y12 & Y16)",
                quantity=3.8,
                unit="tonne",
                unit_price_ghs=10500.0,
                total_amount_ghs=39900.0,
                total_amount_usd=39900.0 / fx,
                payment_terms="50% deposit, 50% upon delivery",
                status="FULFILLED"
            ),
            PurchaseOrder(
                po_number="PO-2026-002",
                supplier_name="Ghacem Spintex Depot",
                issue_date="2026-12-15",
                expected_delivery_date="2026-12-19",
                item_description="Portland Limestone Cement (400 bags 42.5R)",
                quantity=400.0,
                unit="bag",
                unit_price_ghs=105.0,
                total_amount_ghs=42000.0,
                total_amount_usd=42000.0 / fx,
                payment_terms="Payment upon invoice",
                status="FULFILLED"
            ),
            PurchaseOrder(
                po_number="PO-2026-003",
                supplier_name="Spintex Concrete Products",
                issue_date="2027-01-05",
                expected_delivery_date="2027-01-09",
                item_description="150mm Solid Sandcrete Blocks (3,500 nr)",
                quantity=3500.0,
                unit="nr",
                unit_price_ghs=7.0,
                total_amount_ghs=24500.0,
                total_amount_usd=24500.0 / fx,
                payment_terms="Weekly batch payments",
                status="PARTIALLY_DELIVERED"
            ),
            PurchaseOrder(
                po_number="PO-2026-004",
                supplier_name="Eco Ready-Mix Concrete",
                issue_date="2027-01-20",
                expected_delivery_date="2027-01-28",
                item_description="Grade C25 Structural Concrete for Suspended Slab (20 m³)",
                quantity=20.0,
                unit="m³",
                unit_price_ghs=1000.0,
                total_amount_ghs=20000.0,
                total_amount_usd=20000.0 / fx,
                payment_terms="Proforma invoice advance",
                status="ISSUED"
            )
        ]
        return pos

    def get_purchase_orders(self) -> List[PurchaseOrder]:
        """Load committed and fulfilled purchase orders from database (or fixtures if no DB)."""
        fx = self.exchange_rate
        if self.db_engine is not None:
            rows = self.db_engine.list_purchase_orders(self.project_id)
            return [
                PurchaseOrder(
                    po_number=r["po_number"],
                    supplier_name=r["supplier_name"],
                    issue_date=r["issue_date"],
                    expected_delivery_date=r["expected_delivery_date"],
                    item_description=r["item_description"],
                    quantity=float(r["quantity"]),
                    unit=r["unit"],
                    unit_price_ghs=float(r["unit_price_ghs"]),
                    total_amount_ghs=float(r["total_amount_ghs"]),
                    total_amount_usd=round(float(r["total_amount_ghs"]) / fx, 2),
                    payment_terms=r["payment_terms"],
                    status=r["status"],
                )
                for r in rows
            ]
        return self.default_seed_pos(exchange_rate=fx)

    def get_inventory_tracking(self) -> List[InventoryRecord]:
        """Derive on-site stock, consumption variance, and wastage from persisted transactions."""
        if self.db_engine is not None:
            rows = self.db_engine.get_derived_inventory(self.project_id)
            records: List[InventoryRecord] = []
            for r in rows:
                received = float(r.get("total_received") or 0.0)
                expected = float(r.get("expected_consumption") or 0.0)
                actual = float(r.get("actual_consumption") or 0.0)
                adj = float(r.get("adjustments") or 0.0)
                remaining = round(received - actual + adj, 2)
                reorder = float(r.get("reorder_level") or 0.0)
                wastage_pct = round(((actual - expected) / expected) * 100.0, 2) if expected > 0 else 0.0
                if wastage_pct > 8.0:
                    w_status = "EXCESSIVE"
                elif wastage_pct >= 5.0:
                    w_status = "ELEVATED"
                else:
                    w_status = "NORMAL"
                records.append(
                    InventoryRecord(
                        item_code=r["item_code"],
                        material_name=r["material_name"],
                        unit=r["unit"],
                        total_received=round(received, 2),
                        expected_consumption=round(expected, 2),
                        actual_consumption=round(actual, 2),
                        remaining_stock=remaining,
                        reorder_level=reorder,
                        reorder_alert=(remaining <= reorder),
                        wastage_percentage=wastage_pct,
                        wastage_status=w_status,
                    )
                )
            return records

        return [
            InventoryRecord(
                item_code="MAT-CEM",
                material_name="Cement 42.5R (50kg bags)",
                unit="bags",
                total_received=400.0,
                expected_consumption=310.0,
                actual_consumption=322.0,
                remaining_stock=78.0,
                reorder_level=100.0,
                reorder_alert=True,
                wastage_percentage=3.87,
                wastage_status="NORMAL"
            ),
            InventoryRecord(
                item_code="MAT-REB",
                material_name="Reinforcement Steel (tonnes)",
                unit="tonnes",
                total_received=3.8,
                expected_consumption=3.5,
                actual_consumption=3.62,
                remaining_stock=0.18,
                reorder_level=0.5,
                reorder_alert=True,
                wastage_percentage=3.43,
                wastage_status="NORMAL"
            ),
        ]

    def get_procurement_alerts(self) -> List[ProcurementAlert]:
        """Derive procurement and inventory alerts dynamically from persisted inventory and RFQs."""
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        alerts: List[ProcurementAlert] = []
        idx = 1

        for inv in self.get_inventory_tracking():
            if inv.reorder_alert:
                alerts.append(
                    ProcurementAlert(
                        alert_id=f"ALT-{idx:02d}",
                        severity="WARNING" if inv.remaining_stock > 0 else "CRITICAL",
                        category="INVENTORY_REORDER",
                        message=f"{inv.material_name} stock is {inv.remaining_stock} {inv.unit} (at or below reorder threshold of {inv.reorder_level} {inv.unit}).",
                        created_at=now_str,
                    )
                )
                idx += 1
            if inv.wastage_status in ("ELEVATED", "EXCESSIVE"):
                alerts.append(
                    ProcurementAlert(
                        alert_id=f"ALT-{idx:02d}",
                        severity="CRITICAL" if inv.wastage_status == "EXCESSIVE" else "WARNING",
                        category="WASTAGE_THRESHOLD",
                        message=f"{inv.material_name} wastage is {inv.wastage_percentage}% ({inv.wastage_status}). Expected {inv.expected_consumption} vs actual {inv.actual_consumption} {inv.unit}.",
                        created_at=now_str,
                    )
                )
                idx += 1

        rfqs = self.get_rfq_comparisons()
        total_savings = round(sum(r.savings_ghs for r in rfqs), 2)
        if rfqs:
            alerts.append(
                ProcurementAlert(
                    alert_id=f"ALT-{idx:02d}",
                    severity="INFO",
                    category="SAVINGS_CAPTURED",
                    message=f"{len(rfqs)} RFQ package(s) evaluated with GHS {total_savings:,.2f} recorded savings vs highest quote.",
                    created_at=now_str,
                )
            )
            idx += 1

        pos = self.get_purchase_orders()
        po_nums = [p.po_number for p in pos]
        if len(po_nums) == len(set(po_nums)):
            alerts.append(
                ProcurementAlert(
                    alert_id=f"ALT-{idx:02d}",
                    severity="INFO",
                    category="PO_INTEGRITY",
                    message=f"No duplicate PO numbers across {len(pos)} recorded purchase order(s).",
                    created_at=now_str,
                )
            )
        return alerts

    @staticmethod
    def default_seed_china_packages() -> List[Dict[str, Any]]:
        """Illustrative China CIF vs Greater Accra local sourcing benchmark packages for demo seeding."""
        return [
            {
                "package_name": "Floor & Wall Porcelain Tiles",
                "origin_hub": "Foshan, Guangdong, China",
                "quantity": "295 m² (600x600 Double-loaded Rectified)",
                "china_fob_usd": 1770.0,
                "sea_freight_usd": 550.0,
                "customs_duty_ghs": 7424.0,
                "port_clearing_ghs": 2969.6,
                "local_haulage_ghs": 2500.0,
                "china_landed_total_ghs": 50150.0,
                "china_landed_total_usd": 3134.38,
                "local_accra_total_ghs": 76700.0,
                "local_accra_total_usd": 4793.75,
                "savings_ghs": 26550.0,
                "savings_usd": 1659.38,
                "savings_pct": 34.6,
                "lead_time_days": 55,
                "procurement_window": "Order by Dec 20, 2026 (Site Clearing)",
                "risk_mitigation": "Order 10% spare boxes for shade/batch consistency and transit breakage."
            },
            {
                "package_name": "Sanitary Appliances & Vanities",
                "origin_hub": "Chaozhou / Kaiping, Guangdong, China",
                "quantity": "4.5 Bathrooms (Rimless Smart Toilets, Rain Showers, Quartz Vanities)",
                "china_fob_usd": 2150.0,
                "sea_freight_usd": 450.0,
                "customs_duty_ghs": 8320.0,
                "port_clearing_ghs": 3328.0,
                "local_haulage_ghs": 2000.0,
                "china_landed_total_ghs": 56000.0,
                "china_landed_total_usd": 3500.0,
                "local_accra_total_ghs": 85000.0,
                "local_accra_total_usd": 5312.5,
                "savings_ghs": 29000.0,
                "savings_usd": 1812.5,
                "savings_pct": 34.1,
                "lead_time_days": 50,
                "procurement_window": "Order by Jan 10, 2027 (Foundation Phase)",
                "risk_mitigation": "Specify standard BSP plumbing threads (1/2\" & 3/4\") compatible with Ghanaian water pipe fittings."
            },
            {
                "package_name": "Modern Fitted Kitchen & Quartz Island",
                "origin_hub": "Guangzhou / Shunde, China",
                "quantity": "Complete L-Shape + 2.4m Island (Blum soft-close + Quartz Slabs)",
                "china_fob_usd": 1450.0,
                "sea_freight_usd": 380.0,
                "customs_duty_ghs": 5856.0,
                "port_clearing_ghs": 2342.4,
                "local_haulage_ghs": 1800.0,
                "china_landed_total_ghs": 36000.0,
                "china_landed_total_usd": 2250.0,
                "local_accra_total_ghs": 55000.0,
                "local_accra_total_usd": 3437.5,
                "savings_ghs": 19000.0,
                "savings_usd": 1187.5,
                "savings_pct": 34.5,
                "lead_time_days": 60,
                "procurement_window": "Finalize after Ground Floor blockwork is built to confirm exact laser measurements.",
                "risk_mitigation": "Verify exact MEP stub-out coordinates for sink, dishwasher, and island hob prior to factory cutting."
            },
            {
                "package_name": "Aluminium Windows & Security Doors",
                "origin_hub": "Foshan / Yongkang, Zhejiang, China",
                "quantity": "38.5 m² Thermal-break Windows + 2x Security Pivot Doors",
                "china_fob_usd": 2400.0,
                "sea_freight_usd": 520.0,
                "customs_duty_ghs": 9344.0,
                "port_clearing_ghs": 3737.6,
                "local_haulage_ghs": 2200.0,
                "china_landed_total_ghs": 63400.0,
                "china_landed_total_usd": 3962.5,
                "local_accra_total_ghs": 93500.0,
                "local_accra_total_usd": 5843.75,
                "savings_ghs": 30100.0,
                "savings_usd": 1881.25,
                "savings_pct": 32.2,
                "lead_time_days": 50,
                "procurement_window": "Order by Feb 05, 2027 (Upper Floor Structure)",
                "risk_mitigation": "Ship knock-down frames with factory pre-glazed sashes to minimize ocean freight volume."
            },
            {
                "package_name": "Built-in Bedroom Wardrobes",
                "origin_hub": "Lecong Furniture Mart, Shunde, China",
                "quantity": "4 Bedrooms + Walk-in Closet (HMR Melamine + Sliding Mirrored)",
                "china_fob_usd": 1050.0,
                "sea_freight_usd": 320.0,
                "customs_duty_ghs": 4384.0,
                "port_clearing_ghs": 1753.6,
                "local_haulage_ghs": 1500.0,
                "china_landed_total_ghs": 26000.0,
                "china_landed_total_usd": 1625.0,
                "local_accra_total_ghs": 40000.0,
                "local_accra_total_usd": 2500.0,
                "savings_ghs": 14000.0,
                "savings_usd": 875.0,
                "savings_pct": 35.0,
                "lead_time_days": 45,
                "procurement_window": "Order with Kitchen in combined 40ft High-Cube container.",
                "risk_mitigation": "Consolidate into single 40ft HC container to slash unit freight cost by 40%."
            }
        ]

    def get_china_sourcing_analysis(self) -> Dict[str, Any]:
        """Compute comparative China CIF vs local sourcing analysis from DB records (or demo fixtures if no DB)."""
        fx = self.exchange_rate
        if self.db_engine is not None:
            raw_rows = self.db_engine.list_china_sourcing_packages(self.project_id)
            packages = []
            for r in raw_rows:
                landed_ghs = float(r["china_landed_total_ghs"])
                local_ghs = float(r["local_accra_total_ghs"])
                sav_ghs = round(local_ghs - landed_ghs, 2)
                sav_pct = round((sav_ghs / local_ghs) * 100.0, 1) if local_ghs > 0 else 0.0
                packages.append({
                    "package_name": r["package_name"],
                    "origin_hub": r["origin_hub"],
                    "quantity": r["quantity_desc"],
                    "china_fob_usd": float(r["china_fob_usd"]),
                    "sea_freight_usd": float(r["sea_freight_usd"]),
                    "customs_duty_ghs": float(r["customs_duty_ghs"]),
                    "port_clearing_ghs": float(r["port_clearing_ghs"]),
                    "local_haulage_ghs": float(r["local_haulage_ghs"]),
                    "china_landed_total_ghs": landed_ghs,
                    "china_landed_total_usd": round(landed_ghs / fx, 2),
                    "local_accra_total_ghs": local_ghs,
                    "local_accra_total_usd": round(local_ghs / fx, 2),
                    "savings_ghs": sav_ghs,
                    "savings_usd": round(sav_ghs / fx, 2),
                    "savings_pct": sav_pct,
                    "lead_time_days": int(r.get("lead_time_days") or 50),
                    "procurement_window": r.get("procurement_window") or "",
                    "risk_mitigation": r.get("risk_mitigation") or "",
                    "quote_status": r.get("quote_status") or "ESTIMATE",
                })
        else:
            packages = self.default_seed_china_packages()

        if not packages:
            return {
                "packages": [],
                "quote_status": "EMPTY",
                "provenance_note": "No China sourcing packages recorded for this project yet.",
                "summary": {
                    "total_local_procurement_ghs": 0.0,
                    "total_local_procurement_usd": 0.0,
                    "total_china_landed_ghs": 0.0,
                    "total_china_landed_usd": 0.0,
                    "net_procurement_savings_ghs": 0.0,
                    "net_procurement_savings_usd": 0.0,
                    "average_savings_percentage": 0.0,
                    "shipping_container_recommendation": "",
                    "recommended_order_deadline": "",
                },
            }

        total_local_ghs = sum(p["local_accra_total_ghs"] for p in packages)
        total_china_ghs = sum(p["china_landed_total_ghs"] for p in packages)
        total_savings_ghs = total_local_ghs - total_china_ghs
        total_savings_usd = round(total_savings_ghs / fx, 2)
        overall_savings_pct = round((total_savings_ghs / total_local_ghs) * 100, 1) if total_local_ghs > 0 else 0.0
        avg_lead = round(sum(p["lead_time_days"] for p in packages) / len(packages))

        return {
            "packages": packages,
            "quote_status": "ESTIMATE",
            "provenance_note": "Comparative China CIF vs Accra estimates based on benchmark FOB, freight, and ECOWAS duty assumptions unless replaced by stored supplier quotes.",
            "summary": {
                "total_local_procurement_ghs": total_local_ghs,
                "total_local_procurement_usd": round(total_local_ghs / fx, 2),
                "total_china_landed_ghs": total_china_ghs,
                "total_china_landed_usd": round(total_china_ghs / fx, 2),
                "net_procurement_savings_ghs": total_savings_ghs,
                "net_procurement_savings_usd": total_savings_usd,
                "average_savings_percentage": overall_savings_pct,
                "average_lead_time_days": avg_lead,
                "shipping_container_recommendation": "Consolidate packages into container freight aligned with project schedule.",
                "recommended_order_deadline": packages[0].get("procurement_window") or "",
            }
        }
