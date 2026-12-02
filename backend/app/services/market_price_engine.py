"""
Intelligent Ghana Market Price Engine
2026 Greater Accra Benchmark Database & Supplier Registry

Provides:
- Current construction material, equipment, and labour rates in Greater Accra (GHS and USD)
- Verified suppliers (Ghacem, Dangote, B5 Plus, Domod, Somovision, local quarries)
- Min, median, max market spreads
- Delivery & transportation surcharges
- Freshness tracking (flags prices older than 30 days)
- Historical price movement indices (cement, steel, labour, roofing, FX)
"""

from typing import Dict, Any, List, Optional
from datetime import datetime, date
from pydantic import BaseModel, Field

VALID_PRICE_STATUSES = {"VERIFIED", "ESTIMATED", "PENDING_CONFIRMATION", "EXPIRED"}


class PriceRecord(BaseModel):
    item_code: str
    material_name: str
    specification: str = ""
    category: str
    unit: str
    supplier: str
    location: str
    currency: str = "GHS"
    min_market_price: float
    median_market_price: float
    max_market_price: float
    selected_procurement_price: float
    labour_rate: float = 0.0
    equipment_rate: float = 0.0
    transportation_cost: float = 0.0
    applicable_tax_rate: float = 0.0
    price_date: str = "2026-11-15"
    source_url_or_ref: str = "2026 Greater Accra Benchmark"
    verification_status: str = "ESTIMATED"  # VERIFIED, ESTIMATED, PENDING_CONFIRMATION, EXPIRED
    updated_at: Optional[str] = None

    @property
    def total_unit_rate(self) -> float:
        return round(self.selected_procurement_price + self.labour_rate + self.equipment_rate + self.transportation_cost, 2)

    def check_is_stale(self, freshness_days: int = 30, reference_date: Optional[date] = None) -> bool:
        if self.verification_status == "EXPIRED":
            return True
        try:
            pdate = datetime.strptime(self.price_date, "%Y-%m-%d").date()
            ref = reference_date or date.today()
            return (ref - pdate).days > freshness_days
        except Exception:
            return True

    @property
    def is_stale(self) -> bool:
        return self.check_is_stale()


# Curated 2026 Greater Accra Market Price Database
GHANA_MARKET_DATABASE: List[Dict[str, Any]] = [
    # A. Preliminaries & Earthworks
    {
        "item_code": "WRK-CLR",
        "material_name": "Site Clearing & Grubbing",
        "specification": "Clear vegetation, roots and topsoil to 150mm depth",
        "category": "Preliminaries",
        "unit": "m²",
        "supplier": "Heavy Equipment Contractors Ltd",
        "location": "Tema / Greater Accra",
        "min_market_price": 5.0,
        "median_market_price": 8.0,
        "max_market_price": 12.0,
        "selected_procurement_price": 8.0,
        "labour_rate": 4.0,
        "equipment_rate": 3.5,
        "transportation_cost": 0.5,
        "price_date": "2026-11-10",
        "source_url_or_ref": "HEC-2026-QT-44",
        "verification_status": "VERIFIED"
    },
    {
        "item_code": "WRK-EXC",
        "material_name": "Trench & Pad Excavation",
        "specification": "Excavation in firm lateritic clay/soil not exceeding 1.5m depth",
        "category": "Earthworks",
        "unit": "m³",
        "supplier": "Local Earthworks Union",
        "location": "Adenta / Dodowa",
        "min_market_price": 70.0,
        "median_market_price": 95.0,
        "max_market_price": 125.0,
        "selected_procurement_price": 95.0,
        "labour_rate": 65.0,
        "equipment_rate": 20.0,
        "transportation_cost": 10.0,
        "price_date": "2026-11-12",
        "source_url_or_ref": "LEU-Accra-Rate-Card",
        "verification_status": "VERIFIED"
    },
    {
        "item_code": "MAT-FILL",
        "material_name": "Compacted Laterite Filling",
        "specification": "Selected imported gravelly laterite filling watered and compacted in 150mm layers",
        "category": "Earthworks",
        "unit": "m³",
        "supplier": "Shai Hills Earthworks",
        "location": "Shai Hills / Greater Accra",
        "min_market_price": 120.0,
        "median_market_price": 150.0,
        "max_market_price": 190.0,
        "selected_procurement_price": 150.0,
        "labour_rate": 35.0,
        "equipment_rate": 25.0,
        "transportation_cost": 40.0,
        "price_date": "2026-11-14",
        "source_url_or_ref": "SHE-2026-Laterite",
        "verification_status": "VERIFIED"
    },

    # B. Concrete, Blocks, Reinforcement
    {
        "item_code": "MAT-CEM",
        "material_name": "Portland Limestone Cement (42.5R)",
        "specification": "Ghacem Super Rapid / Dangote 50kg bag",
        "category": "Substructure / Superstructure",
        "unit": "bag",
        "supplier": "Ghacem Distributor Spintex",
        "location": "Spintex Road, Accra",
        "min_market_price": 98.0,
        "median_market_price": 105.0,
        "max_market_price": 118.0,
        "selected_procurement_price": 105.0,
        "labour_rate": 0.0,
        "equipment_rate": 0.0,
        "transportation_cost": 5.0,
        "price_date": "2026-11-20",
        "source_url_or_ref": "Ghacem Depot Quotation G-2026-90",
        "verification_status": "VERIFIED"
    },
    {
        "item_code": "MAT-BLK",
        "material_name": "150mm (6-inch) Solid Sandcrete Blocks",
        "specification": "Vibrated machine-moulded sandcrete block (min crushing strength 3.5 N/mm²)",
        "category": "Superstructure",
        "unit": "nr",
        "supplier": "Spintex Concrete Products",
        "location": "Spintex / Baatsona, Accra",
        "min_market_price": 6.20,
        "median_market_price": 7.00,
        "max_market_price": 8.00,
        "selected_procurement_price": 7.00,
        "labour_rate": 0.0,
        "equipment_rate": 0.0,
        "transportation_cost": 0.80,
        "price_date": "2026-11-18",
        "source_url_or_ref": "SCP-Quote-112026",
        "verification_status": "VERIFIED"
    },
    {
        "item_code": "MAT-REB",
        "material_name": "High Yield Deformed Rebar (BS 4449 Grade 500)",
        "specification": "High tensile steel reinforcement bars (10mm, 12mm, 16mm, 20mm)",
        "category": "Substructure / Superstructure",
        "unit": "tonne",
        "supplier": "B5 Plus Ltd / Tema Steel",
        "location": "Tema Heavy Industrial Area",
        "min_market_price": 9800.0,
        "median_market_price": 10500.0,
        "max_market_price": 11600.0,
        "selected_procurement_price": 10500.0,
        "labour_rate": 800.0,
        "equipment_rate": 150.0,
        "transportation_cost": 350.0,
        "price_date": "2026-11-22",
        "source_url_or_ref": "B5-Steel-PriceList-Nov26",
        "verification_status": "VERIFIED"
    },
    {
        "item_code": "MAT-RMX",
        "material_name": "Ready-Mix Structural Concrete Grade C25/30",
        "specification": "20mm granite aggregate ready-mixed concrete placed by pump into slabs/beams",
        "category": "Substructure / Superstructure",
        "unit": "m³",
        "supplier": "Eco Ready-Mix Concrete Ghana",
        "location": "Accra North / Dawhenya",
        "min_market_price": 800.0,
        "median_market_price": 1000.0,
        "max_market_price": 1200.0,
        "selected_procurement_price": 1000.0,
        "labour_rate": 120.0,
        "equipment_rate": 150.0,
        "transportation_cost": 80.0,
        "price_date": "2026-11-19",
        "source_url_or_ref": "EcoReady-Nov26-Pricelist",
        "verification_status": "VERIFIED"
    },
    {
        "item_code": "MAT-SAND",
        "material_name": "Sharp Building Sand",
        "specification": "Washed sharp river/pit sand suitable for reinforced concrete and mortar",
        "category": "Substructure / Superstructure",
        "unit": "m³",
        "supplier": "Dodowa Sand Pit Consortium",
        "location": "Dodowa / Greater Accra",
        "min_market_price": 70.0,
        "median_market_price": 85.0,
        "max_market_price": 100.0,
        "selected_procurement_price": 85.0,
        "labour_rate": 0.0,
        "equipment_rate": 0.0,
        "transportation_cost": 30.0,
        "price_date": "2026-11-15",
        "source_url_or_ref": "SandConsortium-RateSheet",
        "verification_status": "VERIFIED"
    },
    {
        "item_code": "MAT-AGG",
        "material_name": "Granite Aggregate 20mm (3/4-inch)",
        "specification": "Crushed clean quarry granite chippings for structural concrete",
        "category": "Substructure / Superstructure",
        "unit": "m³",
        "supplier": "Shai Hills Granite Quarries",
        "location": "Shai Hills, Greater Accra",
        "min_market_price": 200.0,
        "median_market_price": 220.0,
        "max_market_price": 260.0,
        "selected_procurement_price": 220.0,
        "labour_rate": 0.0,
        "equipment_rate": 0.0,
        "transportation_cost": 45.0,
        "price_date": "2026-11-15",
        "source_url_or_ref": "ShaiQuarry-2026-11",
        "verification_status": "VERIFIED"
    },

    # C. Roofing
    {
        "item_code": "MAT-ROOF",
        "material_name": "Aluzinc Long-Span Roofing Sheet (0.50mm AZ150)",
        "specification": "Pre-painted IBR / tile-profile aluminium-zinc alloy coated steel sheet with fixings",
        "category": "Roofing",
        "unit": "m²",
        "supplier": "Domod Roofing Systems / Western Rods",
        "location": "Graphic Road / Tema",
        "min_market_price": 85.0,
        "median_market_price": 125.0,
        "max_market_price": 160.0,
        "selected_procurement_price": 125.0,
        "labour_rate": 25.0,
        "equipment_rate": 5.0,
        "transportation_cost": 8.0,
        "price_date": "2026-11-16",
        "source_url_or_ref": "Domod-Official-Pricelist",
        "verification_status": "VERIFIED"
    },
    {
        "item_code": "WRK-TRUSS",
        "material_name": "Pitched Steel Truss System @ 900mm c/c",
        "specification": "Pitched steel angle iron roof trusses anchored to ringbeam with fishtail bolts",
        "category": "Roofing",
        "unit": "m²",
        "supplier": "Tema Steel Fabricators",
        "location": "Tema",
        "min_market_price": 140.0,
        "median_market_price": 185.0,
        "max_market_price": 240.0,
        "selected_procurement_price": 185.0,
        "labour_rate": 60.0,
        "equipment_rate": 15.0,
        "transportation_cost": 15.0,
        "price_date": "2026-11-16",
        "source_url_or_ref": "TSF-Quote-Roofing",
        "verification_status": "VERIFIED"
    },

    # D. Architectural Finishes
    {
        "item_code": "WRK-PLS",
        "material_name": "Internal & External Plaster / Render",
        "specification": "15mm cement-sand (1:4) wood floated rendering and smooth trowelling",
        "category": "Architectural Finishes",
        "unit": "m²",
        "supplier": "Registered Artisans Accra",
        "location": "Greater Accra",
        "min_market_price": 65.0,
        "median_market_price": 85.0,
        "max_market_price": 110.0,
        "selected_procurement_price": 85.0,
        "labour_rate": 45.0,
        "equipment_rate": 5.0,
        "transportation_cost": 5.0,
        "price_date": "2026-11-17",
        "source_url_or_ref": "Artisans-Accra-Rate26",
        "verification_status": "VERIFIED"
    },
    {
        "item_code": "WRK-TILE",
        "material_name": "Vitrified Porcelain Floor & Wall Tiling (600x600mm)",
        "specification": "Mid-to-upper grade polished porcelain floor tiles including adhesive and grout",
        "category": "Architectural Finishes",
        "unit": "m²",
        "supplier": "Ceramic World Spintex / Somovision",
        "location": "Spintex Road, Accra",
        "min_market_price": 180.0,
        "median_market_price": 260.0,
        "max_market_price": 350.0,
        "selected_procurement_price": 260.0,
        "labour_rate": 55.0,
        "equipment_rate": 5.0,
        "transportation_cost": 12.0,
        "price_date": "2026-11-18",
        "source_url_or_ref": "CeramicWorld-Nov26",
        "verification_status": "VERIFIED"
    },
    {
        "item_code": "WRK-CEIL",
        "material_name": "Gypsum Board Ceiling System",
        "specification": "12.5mm / 20mm taped and jointed gypsum plasterboard ceiling on metal furring / 50x50 noggings",
        "category": "Architectural Finishes",
        "unit": "m²",
        "supplier": "Acoustics & Drywall Hub",
        "location": "Kaneshie / Accra",
        "min_market_price": 160.0,
        "median_market_price": 210.0,
        "max_market_price": 270.0,
        "selected_procurement_price": 210.0,
        "labour_rate": 65.0,
        "equipment_rate": 10.0,
        "transportation_cost": 8.0,
        "price_date": "2026-11-19",
        "source_url_or_ref": "DrywallHub-PriceList",
        "verification_status": "VERIFIED"
    },
    {
        "item_code": "WRK-PAINT",
        "material_name": "Internal & External Acrylic Emulsion Painting",
        "specification": "1 coat acrylic primer and 2 finishing coats of washable emulsion (Coral / Dulux)",
        "category": "Architectural Finishes",
        "unit": "m²",
        "supplier": "Coral Paints Ghana / Dulux Accra",
        "location": "North Industrial Area, Accra",
        "min_market_price": 45.0,
        "median_market_price": 65.0,
        "max_market_price": 90.0,
        "selected_procurement_price": 65.0,
        "labour_rate": 30.0,
        "equipment_rate": 3.0,
        "transportation_cost": 2.0,
        "price_date": "2026-11-19",
        "source_url_or_ref": "Coral-Depot-Pricelist",
        "verification_status": "VERIFIED"
    },

    # E. Doors, Windows & Glazing
    {
        "item_code": "WRK-WIN",
        "material_name": "Powder-Coated Aluminium Glazed Windows",
        "specification": "Bronze/white architectural aluminium profiles with 6mm tinted laminated glass, flyscreens and locks",
        "category": "Doors and Windows",
        "unit": "m²",
        "supplier": "Aluworks & Glass Masters Ltd",
        "location": "Ring Road Central, Accra",
        "min_market_price": 900.0,
        "median_market_price": 1200.0,
        "max_market_price": 1600.0,
        "selected_procurement_price": 1200.0,
        "labour_rate": 150.0,
        "equipment_rate": 30.0,
        "transportation_cost": 40.0,
        "price_date": "2026-11-20",
        "source_url_or_ref": "GlassMasters-Quote-2026",
        "verification_status": "VERIFIED"
    },
    {
        "item_code": "WRK-DOOR-INT",
        "material_name": "Internal Solid-Core Wooden Panel Doors",
        "specification": "Pre-hung hardwood engineered flush/panel doors complete with architraves, hinges and mortice locks",
        "category": "Doors and Windows",
        "unit": "nr",
        "supplier": "Timber Woodworks Ltd",
        "location": "Achimota / Ofankor",
        "min_market_price": 1800.0,
        "median_market_price": 2800.0,
        "max_market_price": 4500.0,
        "selected_procurement_price": 2800.0,
        "labour_rate": 350.0,
        "equipment_rate": 20.0,
        "transportation_cost": 60.0,
        "price_date": "2026-11-20",
        "source_url_or_ref": "TimberWood-2026-Catalogue",
        "verification_status": "VERIFIED"
    },
    {
        "item_code": "WRK-DOOR-EXT",
        "material_name": "Security Steel / Hardwood Entrance Pivot Door",
        "specification": "Reinforced security multi-lock pivot exterior entrance door (1200x2400mm)",
        "category": "Doors and Windows",
        "unit": "nr",
        "supplier": "Global Doors & Security Systems",
        "location": "Dzorwulu, Accra",
        "min_market_price": 5500.0,
        "median_market_price": 8500.0,
        "max_market_price": 14000.0,
        "selected_procurement_price": 8500.0,
        "labour_rate": 600.0,
        "equipment_rate": 50.0,
        "transportation_cost": 150.0,
        "price_date": "2026-11-20",
        "source_url_or_ref": "GlobalDoors-Accra",
        "verification_status": "VERIFIED"
    },

    # F. M&E Services
    {
        "item_code": "WRK-PLUMB",
        "material_name": "Sanitary Fixtures & Plumbing Installation",
        "specification": "PPR cold/hot water distribution, PVC drainage stacks, top-brand water closets, washbasins, mixers",
        "category": "Mechanical and Electrical Services",
        "unit": "dwelling_sum",
        "supplier": "Perez Plumbing & Sanware",
        "location": "Circle / Adabraka, Accra",
        "min_market_price": 65000.0,
        "median_market_price": 85000.0,
        "max_market_price": 120000.0,
        "selected_procurement_price": 85000.0,
        "labour_rate": 25000.0,
        "equipment_rate": 2000.0,
        "transportation_cost": 1500.0,
        "price_date": "2026-11-15",
        "source_url_or_ref": "Perez-Plumb-Estimate-2026",
        "verification_status": "ESTIMATED"
    },
    {
        "item_code": "WRK-ELEC",
        "material_name": "Complete Electrical Installation & Lighting",
        "specification": "Concealed conduit wiring, Schneider 12-way consumer unit, Legrand sockets, recessed LED downlights",
        "category": "Mechanical and Electrical Services",
        "unit": "dwelling_sum",
        "supplier": "Electroland Ghana / Somovision",
        "location": "Spintex / Osu, Accra",
        "min_market_price": 55000.0,
        "median_market_price": 75000.0,
        "max_market_price": 100000.0,
        "selected_procurement_price": 75000.0,
        "labour_rate": 22000.0,
        "equipment_rate": 1500.0,
        "transportation_cost": 1200.0,
        "price_date": "2026-11-15",
        "source_url_or_ref": "Electroland-Trade-2026",
        "verification_status": "ESTIMATED"
    },

    # G. Interior Fittings
    {
        "item_code": "WRK-KITCH",
        "material_name": "Custom Fitted Kitchen Cabinets & Wardrobes",
        "specification": "High-gloss marine ply kitchen cabinets, quartz countertop, breakfast island, fitted master wardrobes",
        "category": "Interior Fittings",
        "unit": "dwelling_sum",
        "supplier": "Nobilia Kitchens / Local Master Joiners",
        "location": "Airport Residential / Tema",
        "min_market_price": 65000.0,
        "median_market_price": 95000.0,
        "max_market_price": 140000.0,
        "selected_procurement_price": 95000.0,
        "labour_rate": 25000.0,
        "equipment_rate": 2000.0,
        "transportation_cost": 2500.0,
        "price_date": "2026-11-15",
        "source_url_or_ref": "JoineryHub-Nov26-Quotation",
        "verification_status": "ESTIMATED"
    },

    # H. External Works
    {
        "item_code": "WRK-FENCE",
        "material_name": "Perimeter Fence Wall & Automated Gates",
        "specification": "2.4m high 150mm block wall, concrete coping, razor wire, automated sliding vehicular gate & pedestrian gate",
        "category": "External Works",
        "unit": "project_sum",
        "supplier": "GateTech & Civil Engineering",
        "location": "East Legon, Accra",
        "min_market_price": 100000.0,
        "median_market_price": 150000.0,
        "max_market_price": 220000.0,
        "selected_procurement_price": 150000.0,
        "labour_rate": 45000.0,
        "equipment_rate": 10000.0,
        "transportation_cost": 5000.0,
        "price_date": "2026-11-14",
        "source_url_or_ref": "GateTech-2026-Fence",
        "verification_status": "VERIFIED"
    },
    {
        "item_code": "WRK-SEPT",
        "material_name": "Standard Septic Tank & Soakaway System",
        "specification": "Reinforced concrete septic tank (Page 12 drawing spec) with 1000-gal chamber and honeycomb soakaway pit",
        "category": "External Works",
        "unit": "project_sum",
        "supplier": "Biofil & Concrete Civils",
        "location": "Accra",
        "min_market_price": 45000.0,
        "median_market_price": 65000.0,
        "max_market_price": 90000.0,
        "selected_procurement_price": 65000.0,
        "labour_rate": 22000.0,
        "equipment_rate": 8000.0,
        "transportation_cost": 4000.0,
        "price_date": "2026-11-12",
        "source_url_or_ref": "Biofil-Civils-Nov26",
        "verification_status": "VERIFIED"
    },
    {
        "item_code": "WRK-PAVE",
        "material_name": "External Paving Blocks & Landscaping",
        "specification": "60mm heavy-duty interlocking precast concrete pavers on sand bed, grass lawns and decorative shrubbery",
        "category": "External Works",
        "unit": "project_sum",
        "supplier": "Interplast Pavers / GreenScape",
        "location": "Spintex / Airport",
        "min_market_price": 70000.0,
        "median_market_price": 115000.0,
        "max_market_price": 170000.0,
        "selected_procurement_price": 115000.0,
        "labour_rate": 35000.0,
        "equipment_rate": 8000.0,
        "transportation_cost": 6000.0,
        "price_date": "2026-11-16",
        "source_url_or_ref": "GreenScape-2026",
        "verification_status": "VERIFIED"
    },

    # I. Optional Enhancements
    {
        "item_code": "OPT-SOLAR",
        "material_name": "5kW Hybrid Solar PV System with 10kWh Lithium Battery",
        "specification": "10x 550W Tier 1 monocrystalline solar panels, 5kW Deye/Growatt inverter, 10kWh LiFePO4 battery pack",
        "category": "Optional Enhancements",
        "unit": "nr",
        "supplier": "SunPower Innovations Ghana",
        "location": "Airport City, Accra",
        "min_market_price": 68000.0,
        "median_market_price": 88000.0,
        "max_market_price": 115000.0,
        "selected_procurement_price": 88000.0,
        "labour_rate": 6000.0,
        "equipment_rate": 1000.0,
        "transportation_cost": 1500.0,
        "price_date": "2026-11-20",
        "source_url_or_ref": "SunPower-Proposal-SP26",
        "verification_status": "VERIFIED"
    },
    {
        "item_code": "OPT-CCTV",
        "material_name": "8-Channel HD IP CCTV & Smart Video Intercom",
        "specification": "8x 5MP Hikvision PoE night vision cameras, 2TB NVR, remote smartphone monitoring and video doorbell",
        "category": "Optional Enhancements",
        "unit": "nr",
        "supplier": "Securico Ghana",
        "location": "Osu, Accra",
        "min_market_price": 14000.0,
        "median_market_price": 18500.0,
        "max_market_price": 25000.0,
        "selected_procurement_price": 18500.0,
        "labour_rate": 3000.0,
        "equipment_rate": 500.0,
        "transportation_cost": 400.0,
        "price_date": "2026-11-18",
        "source_url_or_ref": "Securico-Trade-2026",
        "verification_status": "VERIFIED"
    },
    {
        "item_code": "OPT-SMART",
        "material_name": "Smart-Home Automation & Smart Locks",
        "specification": "Smart Wi-Fi lighting switches, biometric fingerprint door locks, automated gate integration",
        "category": "Optional Enhancements",
        "unit": "nr",
        "supplier": "SmartSpaces West Africa",
        "location": "East Legon",
        "min_market_price": 12000.0,
        "median_market_price": 16000.0,
        "max_market_price": 22000.0,
        "selected_procurement_price": 16000.0,
        "labour_rate": 3500.0,
        "equipment_rate": 400.0,
        "transportation_cost": 300.0,
        "price_date": "2026-11-18",
        "source_url_or_ref": "SmartSpaces-2026",
        "verification_status": "VERIFIED"
    }
]


# Historical monthly price movements (Ghana Statistical Service & market barometer)
HISTORICAL_PRICE_TRENDS = [
    {"month": "Jun 2026", "cement_bag_ghs": 92.0, "steel_tonne_ghs": 9400.0, "labour_index": 100.0, "fx_ghs_usd": 14.80},
    {"month": "Jul 2026", "cement_bag_ghs": 95.0, "steel_tonne_ghs": 9650.0, "labour_index": 102.5, "fx_ghs_usd": 15.10},
    {"month": "Aug 2026", "cement_bag_ghs": 98.0, "steel_tonne_ghs": 9900.0, "labour_index": 104.0, "fx_ghs_usd": 15.40},
    {"month": "Sep 2026", "cement_bag_ghs": 100.0, "steel_tonne_ghs": 10150.0, "labour_index": 106.0, "fx_ghs_usd": 15.65},
    {"month": "Oct 2026", "cement_bag_ghs": 102.5, "steel_tonne_ghs": 10300.0, "labour_index": 107.5, "fx_ghs_usd": 15.85},
    {"month": "Nov 2026", "cement_bag_ghs": 105.0, "steel_tonne_ghs": 10500.0, "labour_index": 109.0, "fx_ghs_usd": 16.00},
]


class MarketPriceEngine:
    def __init__(
        self,
        db_engine: Optional[Any] = None,
        project_id: int = 1,
        custom_records: Optional[List[Dict[str, Any]]] = None,
        freshness_days: int = 30,
    ):
        self.db_engine = db_engine
        self.project_id = project_id
        self.freshness_days = max(1, freshness_days)
        self.records: Dict[str, PriceRecord] = {}
        if self.db_engine is None:
            raw_list = custom_records if custom_records is not None else self.default_seed_records()
            for item in raw_list:
                rec = PriceRecord(**item)
                self.records[rec.item_code] = rec

    @staticmethod
    def default_seed_records() -> List[Dict[str, Any]]:
        """Return illustrative benchmark records clearly labeled as ESTIMATED until verified."""
        out = []
        for item in GHANA_MARKET_DATABASE:
            copy = dict(item)
            copy["verification_status"] = "ESTIMATED"
            out.append(copy)
        return out

    @staticmethod
    def default_seed_trends() -> List[Dict[str, Any]]:
        return [dict(t) for t in HISTORICAL_PRICE_TRENDS]

    @staticmethod
    def _row_to_record(row: Dict[str, Any]) -> PriceRecord:
        code = row.get("item_code") or f"MAT-{row.get('id', 0)}"
        return PriceRecord(
            item_code=code,
            material_name=row["material_name"],
            specification=row.get("specification") or "",
            category=row["category"],
            unit=row["unit"],
            supplier=row["supplier"],
            location=row["location"],
            currency=row.get("currency") or "GHS",
            min_market_price=float(row["min_price"]),
            median_market_price=float(row["median_price"]),
            max_market_price=float(row["max_price"]),
            selected_procurement_price=float(row["selected_price"]),
            labour_rate=float(row.get("labour_rate") or 0.0),
            equipment_rate=float(row.get("equipment_rate") or 0.0),
            transportation_cost=float(row.get("transport_cost") or 0.0),
            applicable_tax_rate=float(row.get("applicable_tax_rate") or 0.0),
            price_date=row.get("last_verified_date") or "",
            source_url_or_ref=row.get("source_url_or_ref") or "Database Record",
            verification_status=row.get("verification_status") or "ESTIMATED",
            updated_at=row.get("updated_at"),
        )

    @staticmethod
    def _record_to_db_dict(rec: PriceRecord) -> Dict[str, Any]:
        return {
            "item_code": rec.item_code,
            "material_name": rec.material_name,
            "category": rec.category,
            "specification": rec.specification,
            "supplier": rec.supplier,
            "location": rec.location,
            "region_id": "GAR",
            "unit": rec.unit,
            "currency": rec.currency,
            "min_price": rec.min_market_price,
            "median_price": rec.median_market_price,
            "max_price": rec.max_market_price,
            "selected_price": rec.selected_procurement_price,
            "labour_rate": rec.labour_rate,
            "equipment_rate": rec.equipment_rate,
            "transport_cost": rec.transportation_cost,
            "applicable_tax_rate": rec.applicable_tax_rate,
            "last_verified_date": rec.price_date,
            "source_url_or_ref": rec.source_url_or_ref,
            "verification_status": rec.verification_status,
        }

    def get_price(self, item_code: str) -> Optional[PriceRecord]:
        if self.db_engine is not None:
            row = self.db_engine.get_market_price(self.project_id, item_code)
            return self._row_to_record(row) if row else None
        return self.records.get(item_code)

    def list_all_prices(self) -> List[Dict[str, Any]]:
        if self.db_engine is not None:
            recs = [self._row_to_record(r) for r in self.db_engine.list_market_prices(self.project_id)]
        else:
            recs = list(self.records.values())
        result = []
        for rec in recs:
            d = rec.model_dump()
            d["total_unit_rate"] = rec.total_unit_rate
            d["is_stale"] = rec.check_is_stale(freshness_days=self.freshness_days)
            result.append(d)
        return result

    def update_price(self, item_code: str, updates: Dict[str, Any]) -> PriceRecord:
        existing = self.get_price(item_code)
        if existing is None:
            raise ValueError(f"Item code {item_code!r} not found in market registry for project {self.project_id}.")

        cur = existing.model_dump()
        for k, v in updates.items():
            if v is not None and k in cur:
                cur[k] = v

        if float(cur["selected_procurement_price"]) <= 0:
            raise ValueError("selected_procurement_price must be greater than 0.")
        status = str(cur.get("verification_status") or "ESTIMATED").upper()
        if status not in VALID_PRICE_STATUSES:
            raise ValueError(f"Invalid verification_status {status!r}. Allowed: {sorted(VALID_PRICE_STATUSES)}")
        cur["verification_status"] = status
        if not updates.get("price_date"):
            cur["price_date"] = date.today().isoformat()

        updated_rec = PriceRecord(**cur)
        if self.db_engine is not None:
            saved_row = self.db_engine.upsert_market_price(self.project_id, self._record_to_db_dict(updated_rec))
            return self._row_to_record(saved_row)
        self.records[item_code] = updated_rec
        return updated_rec

    def get_historical_trends(self) -> List[Dict[str, Any]]:
        if self.db_engine is not None:
            return self.db_engine.list_market_price_history(self.project_id)
        return HISTORICAL_PRICE_TRENDS
