"""
Demo / Benchmark Seed Fixtures for ApataIQ

Contains illustrative Ghanaian construction benchmark fixtures used ONLY when
explicitly seeding a new development/demo database or running the explicit
seed CLI/command. Seed records are clearly tagged as `SEED_BENCHMARK` or
`ESTIMATED` and are NEVER labeled as confirmed project measurements or verified
live supplier quotations solely because they appear in this module.
"""

from typing import Dict, Any, List


DEMO_PROJECT_DEFAULT: Dict[str, Any] = {
    "id": 1,
    "client_name": "Augustus Frimpong",
    "project_name": "Augustus Frimpong Residential Development",
    "property_type": "Two-storey residential development",
    "location": "Accra Metropolitan Assembly (AMA), Greater Accra, Ghana",
    "region_id": "GAR",
    "region_name": "Greater Accra",
    "mmda_id": "AMA",
    "mmda_name": "Accra Metropolitan Assembly (AMA)",
    "gross_floor_area_m2": 245.8,
    "units_count": 1,
    "construction_start": "2026-11-30",
    "construction_completion": "2027-05-30",
    "construction_duration_months": 6,
    "holding_period_months": 3,
    "is_demo": 1,
}

DEMO_PROJECT_PARAMETERS: Dict[str, Any] = {
    "project_id": 1,
    "exchange_rate_ghs_usd": 16.00,
    "budget_exchange_rate": 16.00,
    "expected_selling_price_usd": 230000.0,
    "construction_cost_ghs": 1529876.25,
    "contingency_rate": 0.10,
    "land_acquisition_cost_ghs": 180000.0,
    "equity_contribution_ghs": 500000.0,
    "loan_amount_ghs": 845200.0,
    "loan_origination_fee_rate": 0.02,
    "sales_commission_rate": 0.05,
    "legal_and_closing_rate": 0.02,
    "marketing_cost_ghs": 25000.0,
    "statutory_permits_ghs": 45000.0,
    "professional_fees_ghs": 75000.0,
    "profit_tax_rate": 0.15,
    "annual_borrowing_rate": 0.25,
    "financing_structure": "B",
    "day_count_convention": "monthly",
    "debt_financing_ratio": 0.65,
    "china_sourcing_enabled": 0,
    "painting_specification": "UPPER_MIDRANGE",
    "painting_rate_per_m2_ghs": 65.0,
    "utilities_specification": "STANDARD",
    "temporary_utilities_ghs": 25000.0,
    "permanent_utilities_ghs": 80000.0,
    "location_composite_factor": 1.000,
    "exchange_rate_source": "Demo Baseline Reference (2026-11-20)",
    "exchange_rate_effective_date": "2026-11-20",
    "input_quality_json": {
        "exchange_rate_ghs_usd": "ESTIMATED",
        "expected_selling_price_usd": "ESTIMATED",
        "construction_cost_ghs": "ESTIMATED",
        "land_acquisition_cost_ghs": "ESTIMATED",
        "equity_contribution_ghs": "ESTIMATED",
        "loan_amount_ghs": "ESTIMATED",
        "statutory_permits_ghs": "ESTIMATED",
        "professional_fees_ghs": "ESTIMATED",
    },
}

DEMO_SUPPLIERS: List[Dict[str, Any]] = [
    {"supplier_code": "SUP-GHACEM", "name": "Ghacem Distributor Spintex", "category": "Cement", "location": "Spintex Road, Accra", "payment_terms": "30% advance, 70% on delivery", "verification_status": "SEED_BENCHMARK"},
    {"supplier_code": "SUP-DANGOTE", "name": "Dangote Cement Ghana", "category": "Cement", "location": "Tema / Spintex", "payment_terms": "100% upfront before dispatch", "verification_status": "SEED_BENCHMARK"},
    {"supplier_code": "SUP-CIMAF", "name": "CIMAF Ghana Distributor", "category": "Cement", "location": "Tema", "payment_terms": "14 days net credit", "verification_status": "SEED_BENCHMARK"},
    {"supplier_code": "SUP-B5PLUS", "name": "B5 Plus Ltd", "category": "Reinforcement Steel", "location": "Tema Heavy Industrial Area", "payment_terms": "50% deposit, balance upon offloading", "verification_status": "SEED_BENCHMARK"},
    {"supplier_code": "SUP-SPINTEXBLK", "name": "Spintex Concrete Products", "category": "Blocks & Concrete", "location": "Spintex / Baatsona, Accra", "payment_terms": "Weekly batch payments", "verification_status": "SEED_BENCHMARK"},
    {"supplier_code": "SUP-ECORMX", "name": "Eco Ready-Mix Concrete", "category": "Ready-Mix Concrete", "location": "Accra North / Dawhenya", "payment_terms": "Proforma invoice advance", "verification_status": "SEED_BENCHMARK"},
    {"supplier_code": "SUP-DOMOD", "name": "Domod Roofing Systems", "category": "Roofing", "location": "Graphic Road / Tema", "payment_terms": "60% deposit, balance before installation", "verification_status": "SEED_BENCHMARK"},
]

DEMO_INVENTORY_ITEMS: List[Dict[str, Any]] = [
    {"item_code": "MAT-CEM", "material_name": "Cement 42.5R (50kg bags)", "unit": "bags", "expected_consumption": 310.0, "reorder_level": 100.0},
    {"item_code": "MAT-REB", "material_name": "Reinforcement Steel (tonnes)", "unit": "tonnes", "expected_consumption": 3.5, "reorder_level": 0.5},
    {"item_code": "MAT-BLK", "material_name": "150mm Sandcrete Blocks", "unit": "nr", "expected_consumption": 1800.0, "reorder_level": 500.0},
    {"item_code": "MAT-SAND", "material_name": "Sharp River Sand", "unit": "m³", "expected_consumption": 42.0, "reorder_level": 15.0},
    {"item_code": "MAT-AGG", "material_name": "Granite Chippings (3/4-inch)", "unit": "m³", "expected_consumption": 32.0, "reorder_level": 10.0},
]

DEMO_GRNS: List[Dict[str, Any]] = [
    {"grn_number": "GRN-2026-001", "po_number": "PO-2026-001", "item_code": "MAT-REB", "quantity_received": 3.8, "unit": "tonnes", "received_date": "2026-12-18", "qa_status": "PASSED", "received_by": "Demo Seed", "notes": "Mill test certificate noted (demo fixture)"},
    {"grn_number": "GRN-2026-002", "po_number": "PO-2026-002", "item_code": "MAT-CEM", "quantity_received": 400.0, "unit": "bags", "received_date": "2026-12-19", "qa_status": "PASSED", "received_by": "Demo Seed", "notes": "Initial 400-bag cement delivery (demo fixture)"},
    {"grn_number": "GRN-2027-003", "po_number": "PO-2026-003", "item_code": "MAT-BLK", "quantity_received": 2500.0, "unit": "nr", "received_date": "2027-01-08", "qa_status": "PASSED", "received_by": "Demo Seed", "notes": "Partial block batch delivery (demo fixture)"},
    {"grn_number": "GRN-2026-004", "po_number": None, "item_code": "MAT-SAND", "quantity_received": 60.0, "unit": "m³", "received_date": "2026-12-16", "qa_status": "PASSED", "received_by": "Demo Seed", "notes": "River sand tipper deliveries (demo fixture)"},
    {"grn_number": "GRN-2026-005", "po_number": None, "item_code": "MAT-AGG", "quantity_received": 45.0, "unit": "m³", "received_date": "2026-12-16", "qa_status": "PASSED", "received_by": "Demo Seed", "notes": "Quarry granite aggregate deliveries (demo fixture)"},
]

DEMO_INVENTORY_TRANSACTIONS: List[Dict[str, Any]] = [
    {"item_code": "MAT-CEM", "tx_type": "RECEIPT", "quantity": 400.0, "reference_no": "GRN-2026-002", "actor": "Demo Seed", "notes": "Goods receipt from PO-2026-002", "tx_date": "2026-12-19"},
    {"item_code": "MAT-CEM", "tx_type": "ISSUE", "quantity": 322.0, "reference_no": "ISS-2027-001", "actor": "Demo Seed", "notes": "Substructure & ground floor works (demo fixture)", "tx_date": "2027-01-12"},
    {"item_code": "MAT-REB", "tx_type": "RECEIPT", "quantity": 3.8, "reference_no": "GRN-2026-001", "actor": "Demo Seed", "notes": "Goods receipt from PO-2026-001", "tx_date": "2026-12-18"},
    {"item_code": "MAT-REB", "tx_type": "ISSUE", "quantity": 3.62, "reference_no": "ISS-2027-002", "actor": "Demo Seed", "notes": "Pad footings & ground beams (demo fixture)", "tx_date": "2026-12-23"},
    {"item_code": "MAT-BLK", "tx_type": "RECEIPT", "quantity": 2500.0, "reference_no": "GRN-2027-003", "actor": "Demo Seed", "notes": "Goods receipt from PO-2026-003", "tx_date": "2027-01-08"},
    {"item_code": "MAT-BLK", "tx_type": "ISSUE", "quantity": 1890.0, "reference_no": "ISS-2027-003", "actor": "Demo Seed", "notes": "Foundation & ground floor blockwork (demo fixture)", "tx_date": "2027-01-18"},
    {"item_code": "MAT-SAND", "tx_type": "RECEIPT", "quantity": 60.0, "reference_no": "GRN-2026-004", "actor": "Demo Seed", "notes": "Tipper deliveries", "tx_date": "2026-12-16"},
    {"item_code": "MAT-SAND", "tx_type": "ISSUE", "quantity": 44.5, "reference_no": "ISS-2027-004", "actor": "Demo Seed", "notes": "Concrete & mortar mixing (demo fixture)", "tx_date": "2027-01-18"},
    {"item_code": "MAT-AGG", "tx_type": "RECEIPT", "quantity": 45.0, "reference_no": "GRN-2026-005", "actor": "Demo Seed", "notes": "Quarry deliveries", "tx_date": "2026-12-16"},
    {"item_code": "MAT-AGG", "tx_type": "ISSUE", "quantity": 33.0, "reference_no": "ISS-2027-005", "actor": "Demo Seed", "notes": "Substructure concrete (demo fixture)", "tx_date": "2027-01-14"},
]

DEFAULT_MONTE_CARLO_CONFIG: Dict[str, Any] = {
    "iterations": 10000,
    "random_seed": 42,
    "material_cost_share": 0.60,
    "labour_cost_share": 0.35,
    "equipment_cost_share": 0.05,
    "material_shock_min": 0.95,
    "material_shock_mode": 1.08,
    "material_shock_max": 1.25,
    "labour_shock_min": 0.98,
    "labour_shock_mode": 1.06,
    "labour_shock_max": 1.18,
    "equipment_shock_min": 0.95,
    "equipment_shock_mode": 1.05,
    "equipment_shock_max": 1.20,
    "fx_std_dev": 1.2,
    "fx_min": 13.5,
    "fx_max": 22.0,
    "delay_months_min": 0.0,
    "delay_months_mode": 0.5,
    "delay_months_max": 4.0,
    "holding_months_min": 1.0,
    "holding_months_max": 6.0,
    "interest_rate_min": 0.18,
    "interest_rate_max": 0.32,
    "monthly_delay_overhead_ghs": 12000.0,
    "selling_price_min_usd": 190000.0,
    "selling_price_max_usd": 265000.0,
}
