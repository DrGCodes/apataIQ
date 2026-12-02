"""
Ghana 16 Regions & Representative MMDAs Construction Location Engine
ApataIQ — Intelligent Construction QS & Project Management

Models geographic price fluctuations, haulage surcharges from Tema/Takoradi ports,
local artisan wage indices, and MMDA statutory permitting charges across Ghana.
Note: Contains reviewed benchmark indices for all 16 regions and 63 representative
MMDAs (partial national MMDA coverage, not all 261 MMDAs).
"""

from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

DEFAULT_LOCATION_SOURCE = "ApataIQ 2026 Ghana Regional Logistics Benchmark (63 representative MMDAs; partial national coverage)"
DEFAULT_LOCATION_EFFECTIVE_DATE = "2026-11-01"


class DistrictMMDA(BaseModel):
    mmda_id: str
    name: str
    category: str               # "Metropolitan", "Municipal", "District"
    capital: str
    local_quarry_distance_km: float = 25.0
    statutory_permit_fee_ghs: float = 35000.0
    market_land_benchmark_ghs: float = 180000.0
    haulage_surcharge_pct: float = 0.0
    source_reference: str = DEFAULT_LOCATION_SOURCE
    effective_date: str = DEFAULT_LOCATION_EFFECTIVE_DATE
    verification_status: str = "BENCHMARK_ESTIMATE"


class RegionProfile(BaseModel):
    region_id: str
    name: str
    capital: str
    distance_from_tema_km: float
    distance_from_takoradi_km: float
    material_cost_index: float      # Relative to Greater Accra = 1.00
    labour_wage_index: float        # Relative to Greater Accra = 1.00
    equipment_hire_index: float     # Plant hire & mobilization index
    default_selling_price_usd: float
    mmdas: List[DistrictMMDA]
    source_reference: str = DEFAULT_LOCATION_SOURCE
    effective_date: str = DEFAULT_LOCATION_EFFECTIVE_DATE
    verification_status: str = "BENCHMARK_ESTIMATE"


class LocationEngine:
    def __init__(self, db_engine: Optional[Any] = None):
        self.db_engine = db_engine
        self._regions: Dict[str, RegionProfile] = self.build_reference_regions()

    @staticmethod
    def build_reference_regions() -> Dict[str, RegionProfile]:
        """Return reviewed reference dataset for 16 regions and 63 representative MMDAs."""
        return {
            "GAR": RegionProfile(
                region_id="GAR",
                name="Greater Accra",
                capital="Accra",
                distance_from_tema_km=25.0,
                distance_from_takoradi_km=220.0,
                material_cost_index=1.00,       # Baseline: direct port access, steel mills & cement factories
                labour_wage_index=1.00,         # Baseline Greater Accra artisan wage schedule
                equipment_hire_index=1.00,
                default_selling_price_usd=230000.0,
                mmdas=[
                    DistrictMMDA(mmda_id="AMA", name="Accra Metropolitan Assembly (AMA)", category="Metropolitan", capital="Accra", local_quarry_distance_km=35.0, statutory_permit_fee_ghs=45000.0, market_land_benchmark_ghs=350000.0, haulage_surcharge_pct=0.0),
                    DistrictMMDA(mmda_id="AWMA", name="Ayawaso West Municipal Assembly", category="Municipal", capital="Dzorwulu", local_quarry_distance_km=30.0, statutory_permit_fee_ghs=42000.0, market_land_benchmark_ghs=450000.0, haulage_surcharge_pct=0.0),
                    DistrictMMDA(mmda_id="TMA", name="Tema Metropolitan Assembly", category="Metropolitan", capital="Tema", local_quarry_distance_km=20.0, statutory_permit_fee_ghs=38000.0, market_land_benchmark_ghs=250000.0, haulage_surcharge_pct=-0.02),
                    DistrictMMDA(mmda_id="LDMA", name="La Dade-Kotopon Municipal Assembly", category="Municipal", capital="La", local_quarry_distance_km=35.0, statutory_permit_fee_ghs=40000.0, market_land_benchmark_ghs=400000.0, haulage_surcharge_pct=0.0),
                    DistrictMMDA(mmda_id="GEMA", name="Ga East Municipal Assembly", category="Municipal", capital="Abokobi", local_quarry_distance_km=40.0, statutory_permit_fee_ghs=32000.0, market_land_benchmark_ghs=220000.0, haulage_surcharge_pct=0.01),
                    DistrictMMDA(mmda_id="GWMA", name="Ga West Municipal Assembly", category="Municipal", capital="Amasaman", local_quarry_distance_km=45.0, statutory_permit_fee_ghs=28000.0, market_land_benchmark_ghs=150000.0, haulage_surcharge_pct=0.02),
                    DistrictMMDA(mmda_id="ADMA", name="Adentan Municipal Assembly", category="Municipal", capital="Adentan", local_quarry_distance_km=25.0, statutory_permit_fee_ghs=35000.0, market_land_benchmark_ghs=280000.0, haulage_surcharge_pct=0.0),
                    DistrictMMDA(mmda_id="NPDA", name="Ningo Prampram District Assembly", category="District", capital="Prampram", local_quarry_distance_km=18.0, statutory_permit_fee_ghs=22000.0, market_land_benchmark_ghs=120000.0, haulage_surcharge_pct=0.01),
                    DistrictMMDA(mmda_id="SODA", name="Shai Osudoku District Assembly", category="District", capital="Dodowa", local_quarry_distance_km=15.0, statutory_permit_fee_ghs=20000.0, market_land_benchmark_ghs=100000.0, haulage_surcharge_pct=0.01),
                    DistrictMMDA(mmda_id="KPMA", name="Kpone Katamanso Municipal Assembly", category="Municipal", capital="Kpone", local_quarry_distance_km=15.0, statutory_permit_fee_ghs=30000.0, market_land_benchmark_ghs=180000.0, haulage_surcharge_pct=-0.01),
                ]
            ),
            "ASH": RegionProfile(
                region_id="ASH",
                name="Ashanti",
                capital="Kumasi",
                distance_from_tema_km=270.0,
                distance_from_takoradi_km=240.0,
                material_cost_index=1.06,       # ~6% increase due to transit haulage from coastal factories
                labour_wage_index=0.95,         # Skilled artisans readily available, slightly lower wages than Accra
                equipment_hire_index=1.03,
                default_selling_price_usd=175000.0,
                mmdas=[
                    DistrictMMDA(mmda_id="KMA", name="Kumasi Metropolitan Assembly (KMA)", category="Metropolitan", capital="Kumasi", local_quarry_distance_km=25.0, statutory_permit_fee_ghs=36000.0, market_land_benchmark_ghs=220000.0, haulage_surcharge_pct=0.06),
                    DistrictMMDA(mmda_id="ASOMA", name="Asokwa Municipal Assembly", category="Municipal", capital="Asokwa", local_quarry_distance_km=20.0, statutory_permit_fee_ghs=32000.0, market_land_benchmark_ghs=200000.0, haulage_surcharge_pct=0.06),
                    DistrictMMDA(mmda_id="OFMA", name="Oforikrom Municipal Assembly", category="Municipal", capital="Oforikrom", local_quarry_distance_km=22.0, statutory_permit_fee_ghs=30000.0, market_land_benchmark_ghs=190000.0, haulage_surcharge_pct=0.06),
                    DistrictMMDA(mmda_id="EJMA", name="Ejisu Municipal Assembly", category="Municipal", capital="Ejisu", local_quarry_distance_km=18.0, statutory_permit_fee_ghs=25000.0, market_land_benchmark_ghs=130000.0, haulage_surcharge_pct=0.05),
                    DistrictMMDA(mmda_id="OBMA", name="Obuasi Municipal Assembly", category="Municipal", capital="Obuasi", local_quarry_distance_km=30.0, statutory_permit_fee_ghs=28000.0, market_land_benchmark_ghs=140000.0, haulage_surcharge_pct=0.07),
                    DistrictMMDA(mmda_id="KWMA", name="Kwadaso Municipal Assembly", category="Municipal", capital="Kwadaso", local_quarry_distance_km=25.0, statutory_permit_fee_ghs=29000.0, market_land_benchmark_ghs=170000.0, haulage_surcharge_pct=0.06),
                    DistrictMMDA(mmda_id="BKMA", name="Bekwai Municipal Assembly", category="Municipal", capital="Bekwai", local_quarry_distance_km=35.0, statutory_permit_fee_ghs=22000.0, market_land_benchmark_ghs=110000.0, haulage_surcharge_pct=0.07),
                ]
            ),
            "EAS": RegionProfile(
                region_id="EAS",
                name="Eastern",
                capital="Koforidua",
                distance_from_tema_km=95.0,
                distance_from_takoradi_km=260.0,
                material_cost_index=1.04,
                labour_wage_index=0.92,
                equipment_hire_index=1.02,
                default_selling_price_usd=140000.0,
                mmdas=[
                    DistrictMMDA(mmda_id="NJSMA", name="New Juaben South Municipal (Koforidua)", category="Municipal", capital="Koforidua", local_quarry_distance_km=20.0, statutory_permit_fee_ghs=26000.0, market_land_benchmark_ghs=140000.0, haulage_surcharge_pct=0.04),
                    DistrictMMDA(mmda_id="NSMA", name="Nsawam Adoagyiri Municipal", category="Municipal", capital="Nsawam", local_quarry_distance_km=15.0, statutory_permit_fee_ghs=25000.0, market_land_benchmark_ghs=130000.0, haulage_surcharge_pct=0.03),
                    DistrictMMDA(mmda_id="AKMA", name="Akuapem South Municipal", category="Municipal", capital="Aburi", local_quarry_distance_km=20.0, statutory_permit_fee_ghs=28000.0, market_land_benchmark_ghs=160000.0, haulage_surcharge_pct=0.03),
                    DistrictMMDA(mmda_id="BCMA", name="Birim Central Municipal (Akuda)", category="Municipal", capital="Akuda", local_quarry_distance_km=30.0, statutory_permit_fee_ghs=20000.0, market_land_benchmark_ghs=90000.0, haulage_surcharge_pct=0.05),
                ]
            ),
            "CEN": RegionProfile(
                region_id="CEN",
                name="Central",
                capital="Cape Coast",
                distance_from_tema_km=170.0,
                distance_from_takoradi_km=80.0,
                material_cost_index=1.03,
                labour_wage_index=0.92,
                equipment_hire_index=1.01,
                default_selling_price_usd=150000.0,
                mmdas=[
                    DistrictMMDA(mmda_id="CCMA", name="Cape Coast Metropolitan Assembly", category="Metropolitan", capital="Cape Coast", local_quarry_distance_km=20.0, statutory_permit_fee_ghs=30000.0, market_land_benchmark_ghs=150000.0, haulage_surcharge_pct=0.03),
                    DistrictMMDA(mmda_id="ASEMA", name="Awutu Senya East Municipal (Kasoa)", category="Municipal", capital="Kasoa", local_quarry_distance_km=25.0, statutory_permit_fee_ghs=32000.0, market_land_benchmark_ghs=160000.0, haulage_surcharge_pct=0.02),
                    DistrictMMDA(mmda_id="EFMA", name="Effutu Municipal (Winneba)", category="Municipal", capital="Winneba", local_quarry_distance_km=30.0, statutory_permit_fee_ghs=24000.0, market_land_benchmark_ghs=110000.0, haulage_surcharge_pct=0.03),
                    DistrictMMDA(mmda_id="MFMA", name="Mfantseman Municipal (Saltpond)", category="Municipal", capital="Saltpond", local_quarry_distance_km=25.0, statutory_permit_fee_ghs=22000.0, market_land_benchmark_ghs=95000.0, haulage_surcharge_pct=0.03),
                ]
            ),
            "WES": RegionProfile(
                region_id="WES",
                name="Western",
                capital="Sekondi-Takoradi",
                distance_from_tema_km=240.0,
                distance_from_takoradi_km=10.0,
                material_cost_index=1.02,       # Proximity to Takoradi Port, Takoradi cement bagging plants
                labour_wage_index=0.98,         # Mining / industrial and port artisan rates
                equipment_hire_index=1.02,
                default_selling_price_usd=165000.0,
                mmdas=[
                    DistrictMMDA(mmda_id="STMA", name="Sekondi-Takoradi Metropolitan Assembly", category="Metropolitan", capital="Sekondi", local_quarry_distance_km=15.0, statutory_permit_fee_ghs=35000.0, market_land_benchmark_ghs=190000.0, haulage_surcharge_pct=0.01),
                    DistrictMMDA(mmda_id="EKMA", name="Effia-Kwesimintsim Municipal", category="Municipal", capital="Kwesimintsim", local_quarry_distance_km=12.0, statutory_permit_fee_ghs=30000.0, market_land_benchmark_ghs=170000.0, haulage_surcharge_pct=0.01),
                    DistrictMMDA(mmda_id="TNMA", name="Tarkwa Nsuaem Municipal (Mining Hub)", category="Municipal", capital="Tarkwa", local_quarry_distance_km=25.0, statutory_permit_fee_ghs=32000.0, market_land_benchmark_ghs=160000.0, haulage_surcharge_pct=0.04),
                    DistrictMMDA(mmda_id="AHDA", name="Ahanta West Municipal", category="Municipal", capital="Agona Nkwanta", local_quarry_distance_km=20.0, statutory_permit_fee_ghs=22000.0, market_land_benchmark_ghs=110000.0, haulage_surcharge_pct=0.02),
                ]
            ),
            "WNR": RegionProfile(
                region_id="WNR",
                name="Western North",
                capital="Sefwi Wiawso",
                distance_from_tema_km=380.0,
                distance_from_takoradi_km=260.0,
                material_cost_index=1.13,       # Forest/mining belt haulage
                labour_wage_index=0.88,
                equipment_hire_index=1.08,
                default_selling_price_usd=120000.0,
                mmdas=[
                    DistrictMMDA(mmda_id="SWMA", name="Sefwi Wiawso Municipal", category="Municipal", capital="Sefwi Wiawso", local_quarry_distance_km=30.0, statutory_permit_fee_ghs=22000.0, market_land_benchmark_ghs=85000.0, haulage_surcharge_pct=0.13),
                    DistrictMMDA(mmda_id="BAMA", name="Bibiani Anhwiaso Bekwai Municipal", category="Municipal", capital="Bibiani", local_quarry_distance_km=25.0, statutory_permit_fee_ghs=24000.0, market_land_benchmark_ghs=95000.0, haulage_surcharge_pct=0.11),
                ]
            ),
            "VOL": RegionProfile(
                region_id="VOL",
                name="Volta",
                capital="Ho",
                distance_from_tema_km=165.0,
                distance_from_takoradi_km=380.0,
                material_cost_index=1.08,
                labour_wage_index=0.88,
                equipment_hire_index=1.04,
                default_selling_price_usd=125000.0,
                mmdas=[
                    DistrictMMDA(mmda_id="HOMA", name="Ho Municipal Assembly", category="Municipal", capital="Ho", local_quarry_distance_km=20.0, statutory_permit_fee_ghs=25000.0, market_land_benchmark_ghs=110000.0, haulage_surcharge_pct=0.08),
                    DistrictMMDA(mmda_id="KSMA", name="Ketu South Municipal (Aflao border)", category="Municipal", capital="Denu", local_quarry_distance_km=25.0, statutory_permit_fee_ghs=24000.0, market_land_benchmark_ghs=100000.0, haulage_surcharge_pct=0.07),
                    DistrictMMDA(mmda_id="KTMA", name="Keta Municipal Assembly", category="Municipal", capital="Keta", local_quarry_distance_km=30.0, statutory_permit_fee_ghs=22000.0, market_land_benchmark_ghs=90000.0, haulage_surcharge_pct=0.08),
                    DistrictMMDA(mmda_id="HHMA", name="Hohoe Municipal Assembly", category="Municipal", capital="Hohoe", local_quarry_distance_km=25.0, statutory_permit_fee_ghs=22000.0, market_land_benchmark_ghs=85000.0, haulage_surcharge_pct=0.10),
                ]
            ),
            "OTI": RegionProfile(
                region_id="OTI",
                name="Oti",
                capital="Dambai",
                distance_from_tema_km=320.0,
                distance_from_takoradi_km=520.0,
                material_cost_index=1.15,
                labour_wage_index=0.85,
                equipment_hire_index=1.10,
                default_selling_price_usd=105000.0,
                mmdas=[
                    DistrictMMDA(mmda_id="KEMA", name="Krachi East Municipal (Dambai)", category="Municipal", capital="Dambai", local_quarry_distance_km=35.0, statutory_permit_fee_ghs=18000.0, market_land_benchmark_ghs=65000.0, haulage_surcharge_pct=0.15),
                    DistrictMMDA(mmda_id="NSDA", name="Nkwanta South Municipal", category="Municipal", capital="Nkwanta", local_quarry_distance_km=30.0, statutory_permit_fee_ghs=18000.0, market_land_benchmark_ghs=60000.0, haulage_surcharge_pct=0.16),
                ]
            ),
            "NOR": RegionProfile(
                region_id="NOR",
                name="Northern",
                capital="Tamale",
                distance_from_tema_km=620.0,
                distance_from_takoradi_km=680.0,
                material_cost_index=1.18,       # Long haulage from Tema for cement, steel, roofing & tiles
                labour_wage_index=0.85,         # Lower daily artisan rates in the northern savannah
                equipment_hire_index=1.12,
                default_selling_price_usd=135000.0,
                mmdas=[
                    DistrictMMDA(mmda_id="TAMA", name="Tamale Metropolitan Assembly (TaMA)", category="Metropolitan", capital="Tamale", local_quarry_distance_km=25.0, statutory_permit_fee_ghs=30000.0, market_land_benchmark_ghs=120000.0, haulage_surcharge_pct=0.18),
                    DistrictMMDA(mmda_id="SAGMA", name="Sagnarigu Municipal Assembly", category="Municipal", capital="Sagnarigu", local_quarry_distance_km=20.0, statutory_permit_fee_ghs=26000.0, market_land_benchmark_ghs=100000.0, haulage_surcharge_pct=0.18),
                    DistrictMMDA(mmda_id="YEMA", name="Yendi Municipal Assembly", category="Municipal", capital="Yendi", local_quarry_distance_km=35.0, statutory_permit_fee_ghs=18000.0, market_land_benchmark_ghs=65000.0, haulage_surcharge_pct=0.20),
                    DistrictMMDA(mmda_id="SVMA", name="Savelugu Municipal Assembly", category="Municipal", capital="Savelugu", local_quarry_distance_km=25.0, statutory_permit_fee_ghs=18000.0, market_land_benchmark_ghs=60000.0, haulage_surcharge_pct=0.19),
                ]
            ),
            "SAV": RegionProfile(
                region_id="SAV",
                name="Savannah",
                capital="Damongo",
                distance_from_tema_km=640.0,
                distance_from_takoradi_km=600.0,
                material_cost_index=1.20,
                labour_wage_index=0.82,
                equipment_hire_index=1.14,
                default_selling_price_usd=95000.0,
                mmdas=[
                    DistrictMMDA(mmda_id="WGDA", name="West Gonja Municipal (Damongo)", category="Municipal", capital="Damongo", local_quarry_distance_km=35.0, statutory_permit_fee_ghs=16000.0, market_land_benchmark_ghs=50000.0, haulage_surcharge_pct=0.20),
                    DistrictMMDA(mmda_id="BLDA", name="Bole District Assembly", category="District", capital="Bole", local_quarry_distance_km=40.0, statutory_permit_fee_ghs=15000.0, market_land_benchmark_ghs=45000.0, haulage_surcharge_pct=0.21),
                    DistrictMMDA(mmda_id="EGDA", name="East Gonja Municipal (Salaga)", category="Municipal", capital="Salaga", local_quarry_distance_km=35.0, statutory_permit_fee_ghs=16000.0, market_land_benchmark_ghs=45000.0, haulage_surcharge_pct=0.20),
                ]
            ),
            "NEA": RegionProfile(
                region_id="NEA",
                name="North East",
                capital="Nalerigu",
                distance_from_tema_km=750.0,
                distance_from_takoradi_km=810.0,
                material_cost_index=1.23,
                labour_wage_index=0.82,
                equipment_hire_index=1.15,
                default_selling_price_usd=90000.0,
                mmdas=[
                    DistrictMMDA(mmda_id="EMMA", name="East Mamprusi Municipal (Nalerigu)", category="Municipal", capital="Nalerigu", local_quarry_distance_km=40.0, statutory_permit_fee_ghs=16000.0, market_land_benchmark_ghs=45000.0, haulage_surcharge_pct=0.23),
                    DistrictMMDA(mmda_id="WMMA", name="West Mamprusi Municipal (Walewale)", category="Municipal", capital="Walewale", local_quarry_distance_km=35.0, statutory_permit_fee_ghs=17000.0, market_land_benchmark_ghs=50000.0, haulage_surcharge_pct=0.22),
                ]
            ),
            "UEA": RegionProfile(
                region_id="UEA",
                name="Upper East",
                capital="Bolgatanga",
                distance_from_tema_km=780.0,
                distance_from_takoradi_km=840.0,
                material_cost_index=1.24,       # Remote transit haulage
                labour_wage_index=0.82,
                equipment_hire_index=1.16,
                default_selling_price_usd=110000.0,
                mmdas=[
                    DistrictMMDA(mmda_id="BOMA", name="Bolgatanga Municipal Assembly", category="Municipal", capital="Bolgatanga", local_quarry_distance_km=25.0, statutory_permit_fee_ghs=22000.0, market_land_benchmark_ghs=85000.0, haulage_surcharge_pct=0.24),
                    DistrictMMDA(mmda_id="KNMA", name="Kassena Nankana Municipal (Navrongo)", category="Municipal", capital="Navrongo", local_quarry_distance_km=30.0, statutory_permit_fee_ghs=18000.0, market_land_benchmark_ghs=65000.0, haulage_surcharge_pct=0.24),
                    DistrictMMDA(mmda_id="BKUMA", name="Bawku Municipal Assembly", category="Municipal", capital="Bawku", local_quarry_distance_km=35.0, statutory_permit_fee_ghs=18000.0, market_land_benchmark_ghs=60000.0, haulage_surcharge_pct=0.25),
                    DistrictMMDA(mmda_id="BGDA", name="Bongo District Assembly", category="District", capital="Bongo", local_quarry_distance_km=30.0, statutory_permit_fee_ghs=14000.0, market_land_benchmark_ghs=40000.0, haulage_surcharge_pct=0.25),
                ]
            ),
            "UWE": RegionProfile(
                region_id="UWE",
                name="Upper West",
                capital="Wa",
                distance_from_tema_km=720.0,
                distance_from_takoradi_km=670.0,
                material_cost_index=1.25,
                labour_wage_index=0.80,
                equipment_hire_index=1.18,
                default_selling_price_usd=105000.0,
                mmdas=[
                    DistrictMMDA(mmda_id="WAMA", name="Wa Municipal Assembly", category="Municipal", capital="Wa", local_quarry_distance_km=25.0, statutory_permit_fee_ghs=22000.0, market_land_benchmark_ghs=75000.0, haulage_surcharge_pct=0.25),
                    DistrictMMDA(mmda_id="JRMA", name="Jirapa Municipal Assembly", category="Municipal", capital="Jirapa", local_quarry_distance_km=35.0, statutory_permit_fee_ghs=16000.0, market_land_benchmark_ghs=45000.0, haulage_surcharge_pct=0.26),
                    DistrictMMDA(mmda_id="LWMA", name="Lawra Municipal Assembly", category="Municipal", capital="Lawra", local_quarry_distance_km=35.0, statutory_permit_fee_ghs=15000.0, market_land_benchmark_ghs=40000.0, haulage_surcharge_pct=0.26),
                    DistrictMMDA(mmda_id="NDDA", name="Nandom Municipal Assembly", category="Municipal", capital="Nandom", local_quarry_distance_km=40.0, statutory_permit_fee_ghs=15000.0, market_land_benchmark_ghs=40000.0, haulage_surcharge_pct=0.26),
                ]
            ),
            "BON": RegionProfile(
                region_id="BON",
                name="Bono",
                capital="Sunyani",
                distance_from_tema_km=390.0,
                distance_from_takoradi_km=350.0,
                material_cost_index=1.11,
                labour_wage_index=0.90,
                equipment_hire_index=1.06,
                default_selling_price_usd=135000.0,
                mmdas=[
                    DistrictMMDA(mmda_id="SUMA", name="Sunyani Municipal Assembly", category="Municipal", capital="Sunyani", local_quarry_distance_km=20.0, statutory_permit_fee_ghs=26000.0, market_land_benchmark_ghs=130000.0, haulage_surcharge_pct=0.11),
                    DistrictMMDA(mmda_id="BRMA", name="Berekum East Municipal", category="Municipal", capital="Berekum", local_quarry_distance_km=25.0, statutory_permit_fee_ghs=22000.0, market_land_benchmark_ghs=100000.0, haulage_surcharge_pct=0.12),
                    DistrictMMDA(mmda_id="DOMA", name="Dormaa Central Municipal", category="Municipal", capital="Dormaa Ahenkro", local_quarry_distance_km=30.0, statutory_permit_fee_ghs=20000.0, market_land_benchmark_ghs=85000.0, haulage_surcharge_pct=0.13),
                ]
            ),
            "BOE": RegionProfile(
                region_id="BOE",
                name="Bono East",
                capital="Techiman",
                distance_from_tema_km=370.0,
                distance_from_takoradi_km=360.0,
                material_cost_index=1.10,
                labour_wage_index=0.88,
                equipment_hire_index=1.05,
                default_selling_price_usd=130000.0,
                mmdas=[
                    DistrictMMDA(mmda_id="TCMA", name="Techiman Municipal (Major Transit Hub)", category="Municipal", capital="Techiman", local_quarry_distance_km=20.0, statutory_permit_fee_ghs=25000.0, market_land_benchmark_ghs=120000.0, haulage_surcharge_pct=0.10),
                    DistrictMMDA(mmda_id="KNMMA", name="Kintampo North Municipal", category="Municipal", capital="Kintampo", local_quarry_distance_km=25.0, statutory_permit_fee_ghs=20000.0, market_land_benchmark_ghs=80000.0, haulage_surcharge_pct=0.12),
                    DistrictMMDA(mmda_id="AADA", name="Atebubu-Amantin Municipal", category="Municipal", capital="Atebubu", local_quarry_distance_km=35.0, statutory_permit_fee_ghs=18000.0, market_land_benchmark_ghs=65000.0, haulage_surcharge_pct=0.13),
                ]
            ),
            "AHA": RegionProfile(
                region_id="AHA",
                name="Ahafo",
                capital="Goaso",
                distance_from_tema_km=360.0,
                distance_from_takoradi_km=290.0,
                material_cost_index=1.12,
                labour_wage_index=0.88,
                equipment_hire_index=1.07,
                default_selling_price_usd=120000.0,
                mmdas=[
                    DistrictMMDA(mmda_id="GOMA", name="Asunafo North Municipal (Goaso)", category="Municipal", capital="Goaso", local_quarry_distance_km=25.0, statutory_permit_fee_ghs=20000.0, market_land_benchmark_ghs=85000.0, haulage_surcharge_pct=0.12),
                    DistrictMMDA(mmda_id="TSMA", name="Tano South Municipal", category="Municipal", capital="Bechem", local_quarry_distance_km=25.0, statutory_permit_fee_ghs=20000.0, market_land_benchmark_ghs=80000.0, haulage_surcharge_pct=0.11),
                    DistrictMMDA(mmda_id="ASMDA", name="Asutifi South District (Kenyasi Mining)", category="District", capital="Kenyasi", local_quarry_distance_km=30.0, statutory_permit_fee_ghs=22000.0, market_land_benchmark_ghs=90000.0, haulage_surcharge_pct=0.12),
                ]
            )
        }

    def _load_regions_map(self) -> Dict[str, RegionProfile]:
        """Load location reference profiles from database if available, else reviewed reference set."""
        if self.db_engine is not None:
            reg_rows = self.db_engine.list_location_regions()
            if reg_rows:
                mmda_rows = self.db_engine.list_location_mmdas()
                by_reg: Dict[str, List[DistrictMMDA]] = {}
                for mr in mmda_rows:
                    by_reg.setdefault(mr["region_id"], []).append(
                        DistrictMMDA(
                            mmda_id=mr["mmda_id"],
                            name=mr["name"],
                            category=mr["category"],
                            capital=mr["capital"],
                            local_quarry_distance_km=float(mr["local_quarry_distance_km"]),
                            statutory_permit_fee_ghs=float(mr["statutory_permit_fee_ghs"]),
                            market_land_benchmark_ghs=float(mr["market_land_benchmark_ghs"]),
                            haulage_surcharge_pct=float(mr["haulage_surcharge_pct"]),
                            source_reference=mr.get("source_reference") or DEFAULT_LOCATION_SOURCE,
                            effective_date=mr.get("effective_date") or DEFAULT_LOCATION_EFFECTIVE_DATE,
                            verification_status=mr.get("verification_status") or "BENCHMARK_ESTIMATE",
                        )
                    )
                out: Dict[str, RegionProfile] = {}
                for rr in reg_rows:
                    rid = rr["region_id"]
                    out[rid] = RegionProfile(
                        region_id=rid,
                        name=rr["name"],
                        capital=rr["capital"],
                        distance_from_tema_km=float(rr["distance_from_tema_km"]),
                        distance_from_takoradi_km=float(rr["distance_from_takoradi_km"]),
                        material_cost_index=float(rr["material_cost_index"]),
                        labour_wage_index=float(rr["labour_wage_index"]),
                        equipment_hire_index=float(rr["equipment_hire_index"]),
                        default_selling_price_usd=float(rr["default_selling_price_usd"]),
                        mmdas=by_reg.get(rid, []),
                        source_reference=rr.get("source_reference") or DEFAULT_LOCATION_SOURCE,
                        effective_date=rr.get("effective_date") or DEFAULT_LOCATION_EFFECTIVE_DATE,
                        verification_status=rr.get("verification_status") or "BENCHMARK_ESTIMATE",
                    )
                return out
        return self._regions

    def list_regions(self) -> List[Dict[str, Any]]:
        """Return summary of all 16 Ghanaian regions with key cost indices."""
        regions = self._load_regions_map()
        return [
            {
                "region_id": r.region_id,
                "name": r.name,
                "capital": r.capital,
                "distance_from_tema_km": r.distance_from_tema_km,
                "material_cost_index": r.material_cost_index,
                "labour_wage_index": r.labour_wage_index,
                "equipment_hire_index": r.equipment_hire_index,
                "default_selling_price_usd": r.default_selling_price_usd,
                "mmdas_count": len(r.mmdas),
                "verification_status": r.verification_status,
                "effective_date": r.effective_date,
                "source_reference": r.source_reference,
            }
            for r in regions.values()
        ]

    def get_region(self, region_id: str) -> Optional[RegionProfile]:
        if not region_id:
            return None
        return self._load_regions_map().get(region_id.upper())

    def list_mmdas(self, region_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Return MMDAs for a specific region, or all loaded representative MMDAs if region_id is omitted."""
        regions = self._load_regions_map()
        if region_id is None:
            all_mmdas = []
            for r in regions.values():
                for m in r.mmdas:
                    d = m.model_dump()
                    d["region_id"] = r.region_id
                    all_mmdas.append(d)
            return all_mmdas
        reg = regions.get(region_id.upper())
        if not reg:
            raise ValueError(f"Unknown region_id: {region_id!r}. Valid regions: {sorted(regions.keys())}")
        return [m.model_dump() for m in reg.mmdas]

    def get_location_factors(self, region_id: str = "GAR", mmda_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Calculate deterministic location adjustment factors for materials, labour, equipment and permits.
        Raises ValueError on unknown region_id or unknown mmda_id instead of silently falling back.
        """
        regions = self._load_regions_map()
        reg_key = (region_id or "").strip().upper()
        reg = regions.get(reg_key)
        if not reg:
            raise ValueError(f"Unknown region_id: {region_id!r}. Valid regions: {sorted(regions.keys())}")
        if not reg.mmdas:
            raise ValueError(f"No MMDA reference records configured for region {reg.region_id!r}.")

        selected_mmda = None
        mmda_selection = "EXPLICIT"
        if mmda_id:
            target = mmda_id.strip()
            for m in reg.mmdas:
                if m.mmda_id.upper() == target.upper() or m.name.lower() == target.lower():
                    selected_mmda = m
                    break
            if not selected_mmda:
                valid = [m.mmda_id for m in reg.mmdas]
                raise ValueError(
                    f"Unknown mmda_id {mmda_id!r} for region {reg.region_id!r}. Valid MMDAs in {reg.region_id}: {valid}"
                )
        else:
            selected_mmda = reg.mmdas[0]
            mmda_selection = "REGIONAL_DEFAULT"

        mat_idx = reg.material_cost_index + selected_mmda.haulage_surcharge_pct
        lab_idx = reg.labour_wage_index
        eq_idx = reg.equipment_hire_index

        # Composite construction location factor (weighted: 60% materials, 30% labour, 10% equipment)
        composite_factor = round((0.60 * mat_idx) + (0.30 * lab_idx) + (0.10 * eq_idx), 3)

        return {
            "region_id": reg.region_id,
            "region_name": reg.name,
            "capital": reg.capital,
            "mmda_id": selected_mmda.mmda_id,
            "mmda_name": selected_mmda.name,
            "mmda_category": selected_mmda.category,
            "mmda_selection": mmda_selection,
            "distance_from_tema_km": reg.distance_from_tema_km,
            "material_cost_multiplier": round(mat_idx, 3),
            "labour_wage_multiplier": round(lab_idx, 3),
            "equipment_hire_multiplier": round(eq_idx, 3),
            "composite_location_factor": composite_factor,
            "statutory_permit_fee_ghs": selected_mmda.statutory_permit_fee_ghs,
            "benchmark_land_cost_ghs": selected_mmda.market_land_benchmark_ghs,
            "default_selling_price_usd": reg.default_selling_price_usd,
            "verification_status": selected_mmda.verification_status,
            "effective_date": selected_mmda.effective_date,
            "source_reference": selected_mmda.source_reference,
            "coverage_note": "Representative benchmark dataset covering 63 MMDAs across 16 regions (partial national coverage).",
        }
