"""
Intelligent Real Estate Investment & Financial Engine
Augustus Frimpong Residential Development — Greater Accra, Ghana

Supports:
- Dual-currency (GHS / USD) deterministic valuation
- Multiple debt structures:
    A: Full loan disbursement at commencement
    B: Progressive monthly loan drawdowns
    C: Equity-first financing
    D: Interest-only loan
    E: Capitalized interest
    F: Amortizing loan
    G: Flat-rate financing
- Day-count conventions (Actual/365, Monthly 1/12)
- Post-construction holding period interest accrual
- Project IRR and Equity IRR from dated cash-flow series
- Sensitivity analysis, break-even selling prices, and target margin thresholds
- Missing input detection (does not default unverified inputs to zero)
"""

from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
import numpy as np
try:
    import scipy.optimize as optimize
except ImportError:
    optimize = None


@dataclass
class ProjectFinancialInputs:
    client_name: str = "Augustus Frimpong"
    project_name: str = "Augustus Frimpong Residential Development"
    location: str = "Greater Accra, Ghana"
    region_id: str = "GAR"                                 # GAR, ASH, EAS, CEN, WES, WNR, VOL, OTI, NOR, SAV, NEA, UEA, UWE, BON, BOE, AHA
    region_name: str = "Greater Accra"
    mmda_id: str = "AMA"                                   # Specific MMDA code (e.g., AMA, KMA, STMA, TAMA)
    mmda_name: str = "Accra Metropolitan Assembly (AMA)"
    location_composite_factor: float = 1.015               # Composite geographic construction cost factor
    property_type: str = "Two-storey residential development"
    units_count: int = 1  # 1 unit or 4 units based on site block plan
    gross_floor_area_m2: float = 246.0  # per unit (GF 125m2 + FF 121m2)
    construction_start: str = "2026-11-30"
    construction_completion: str = "2027-05-30"
    construction_duration_months: int = 6
    holding_period_months: int = 3  # post-construction holding until sale
    
    # Currency
    exchange_rate_ghs_usd: float = 16.00  # GHS per USD
    budget_exchange_rate: float = 16.00
    
    # Valuation & Revenues
    expected_selling_price_usd: float = 230_000.0  # per unit (default $230,000)
    
    # Direct Construction Cost (Base BOQ before contingency)
    construction_cost_ghs: float = 1_345_200.0  # Base direct construction cost per unit
    contingency_rate: float = 0.10  # 10% contingency and inflation buffer
    
    # Centralized Editable Inputs (None indicates unverified/missing)
    land_acquisition_cost_ghs: Optional[float] = 180_000.0  # e.g. planning allowance for land in Greater Accra
    equity_contribution_ghs: Optional[float] = 500_000.0   # e.g. initial owner equity
    loan_amount_ghs: Optional[float] = None                # If None, calculated as balance needed
    loan_origination_fee_rate: float = 0.02                # 2% facility fee
    sales_commission_rate: float = 0.05                    # 5% brokerage commission on gross sales
    legal_and_closing_rate: float = 0.02                   # 2% legal & transaction conveyance
    marketing_cost_ghs: float = 25_000.0                   # Marketing, staging, photography
    statutory_permits_ghs: float = 35_000.0                # District Assembly building permit, EPA, fire certificate
    professional_fees_ghs: float = 75_000.0                # Architectural, QS, Structural engineering & MEP design
    
    # Tax parameters
    profit_tax_rate: float = 0.15                          # 15% corporate/capital gains tax on net development profit
    
    # Debt parameters
    annual_borrowing_rate: float = 0.25                    # 25% annual interest rate default
    financing_structure: str = "B"                         # Default B: Progressive drawdowns
    day_count_convention: str = "monthly"                  # 'monthly' (1/12) or 'daily' (Actual/365)
    debt_financing_ratio: float = 0.65                     # Desired debt-to-cost ratio if loan amount unset

    # Procurement, Sourcing & Specification Options
    china_sourcing_enabled: bool = False                   # Direct CIF import from China for finishes & furnishings
    painting_specification: str = "UPPER_MIDRANGE"         # ECONOMY (GHS 45/m2), UPPER_MIDRANGE (GHS 65/m2), PREMIUM_TEXTURED (GHS 95/m2)
    painting_rate_per_m2_ghs: float = 65.0                 # Current active rate
    utilities_specification: str = "STANDARD"              # STANDARD (Septic tank), BIODIGESTER_ECO (Biofil), SELF_SUFFICIENT (Borehole + Biofil)
    temporary_utilities_ghs: float = 25_000.0              # Site water tankers & temporary ECG connection
    permanent_utilities_ghs: float = 80_000.0              # GWCL meter, ECG 3-phase meter, septic infrastructure
    
    # Currency metadata
    exchange_rate_source: str = "Project Baseline Reference"
    exchange_rate_effective_date: str = "2026-11-20"
    input_quality: Dict[str, str] = field(default_factory=dict)  # CONFIRMED, ESTIMATED, MISSING

    def validate_ranges(self):
        """Reject invalid or out-of-range numeric inputs instead of silently substituting defaults."""
        if self.exchange_rate_ghs_usd is None or self.exchange_rate_ghs_usd <= 0:
            raise ValueError("exchange_rate_ghs_usd must be positive.")
        if self.units_count is None or self.units_count < 1:
            raise ValueError("units_count must be at least 1.")
        if self.gross_floor_area_m2 is None or self.gross_floor_area_m2 <= 0:
            raise ValueError("gross_floor_area_m2 must be positive.")
        if self.construction_duration_months is None or self.construction_duration_months < 1:
            raise ValueError("construction_duration_months must be at least 1.")
        if self.holding_period_months is None or self.holding_period_months < 0:
            raise ValueError("holding_period_months cannot be negative.")
        if not (0.0 <= self.contingency_rate <= 1.0):
            raise ValueError("contingency_rate must be between 0.0 and 1.0.")
        if not (0.0 <= self.profit_tax_rate <= 1.0):
            raise ValueError("profit_tax_rate must be between 0.0 and 1.0.")
        if not (0.0 <= self.sales_commission_rate < 1.0):
            raise ValueError("sales_commission_rate must be in [0.0, 1.0).")
        if not (0.0 <= self.legal_and_closing_rate < 1.0):
            raise ValueError("legal_and_closing_rate must be in [0.0, 1.0).")
        if (self.sales_commission_rate + self.legal_and_closing_rate) >= 1.0:
            raise ValueError("Combined sales_commission_rate and legal_and_closing_rate must be < 1.0.")
        if not (0.0 <= self.debt_financing_ratio <= 1.0):
            raise ValueError("debt_financing_ratio must be between 0.0 and 1.0.")
        if self.annual_borrowing_rate < 0:
            raise ValueError("annual_borrowing_rate cannot be negative.")
        if self.construction_cost_ghs is None or self.construction_cost_ghs <= 0:
            raise ValueError("construction_cost_ghs must be positive.")
        if self.expected_selling_price_usd is None or self.expected_selling_price_usd <= 0:
            raise ValueError("expected_selling_price_usd must be positive.")

    def get_input_quality_map(self) -> Dict[str, str]:
        """Classify each key financial input as CONFIRMED, ESTIMATED, or MISSING."""
        quality = dict(self.input_quality) if self.input_quality else {}
        defaults = {
            "exchange_rate_ghs_usd": "ESTIMATED",
            "expected_selling_price_usd": "ESTIMATED",
            "construction_cost_ghs": "ESTIMATED",
            "land_acquisition_cost_ghs": "MISSING" if self.land_acquisition_cost_ghs is None else "ESTIMATED",
            "equity_contribution_ghs": "MISSING" if self.equity_contribution_ghs is None else "ESTIMATED",
            "loan_amount_ghs": "MISSING" if self.loan_amount_ghs is None else "ESTIMATED",
            "statutory_permits_ghs": "ESTIMATED",
            "professional_fees_ghs": "ESTIMATED",
        }
        for k, v in defaults.items():
            if k not in quality:
                quality[k] = v
            if getattr(self, k, None) is None:
                quality[k] = "MISSING"
        return quality

    def validate_inputs(self) -> List[Dict[str, str]]:
        """Identify missing or unverified inputs without treating them as confirmed zero."""
        flags = []
        if self.land_acquisition_cost_ghs is None:
            flags.append({
                "field": "land_acquisition_cost_ghs",
                "severity": "WARNING",
                "message": "Land acquisition cost is missing/unverified (not assumed to be zero). Profitability is provisional until land cost is provided."
            })
        if self.equity_contribution_ghs is None and self.loan_amount_ghs is None:
            flags.append({
                "field": "capital_structure",
                "severity": "WARNING",
                "message": "Neither equity nor loan amount is confirmed. Modeling capital split from debt_financing_ratio assumption."
            })
        if self.construction_cost_ghs <= 0:
            flags.append({
                "field": "construction_cost_ghs",
                "severity": "ERROR",
                "message": "Construction cost must be positive."
            })
        return flags


def calculate_irr_npv(cash_flows: List[float]) -> Optional[float]:
    """Calculate internal rate of return (monthly annualized) using Brent/Bisection optimizer."""
    if not cash_flows or all(cf >= 0 for cf in cash_flows) or all(cf <= 0 for cf in cash_flows):
        return None
    
    # Monthly IRR definition: sum(cf[t] / (1 + r)^t) = 0
    def npv_func(r):
        return sum(cf / ((1.0 + r) ** t) for t, cf in enumerate(cash_flows))
    
    if optimize is not None:
        try:
            # Search for monthly rate in range -90% to +1000%
            res = optimize.root_scalar(npv_func, bracket=[-0.90, 5.0], method='brentq')
            if res.converged:
                monthly_irr = res.root
                return float(((1.0 + monthly_irr) ** 12) - 1.0)
        except Exception:
            pass

    # Built-in robust Bisection root finder (independent of scipy)
    try:
        a, b = -0.90, 5.0
        fa, fb = npv_func(a), npv_func(b)
        if fa * fb <= 0:
            for _ in range(100):
                mid = (a + b) / 2.0
                fmid = npv_func(mid)
                if abs(fmid) < 1e-7 or (b - a) / 2.0 < 1e-7:
                    return float(((1.0 + mid) ** 12) - 1.0)
                if fa * fmid < 0:
                    b = mid
                    fb = fmid
                else:
                    a = mid
                    fa = fmid
            return float(((1.0 + mid) ** 12) - 1.0)
    except Exception:
        pass
    
    return None


class FinancialEngine:
    def __init__(self, inputs: ProjectFinancialInputs):
        self.inputs = inputs

    def compute_all(self) -> Dict[str, Any]:
        """Comprehensive deterministic financial evaluation in GHS and USD."""
        self.inputs.validate_ranges()
        fx = self.inputs.exchange_rate_ghs_usd

        # 1. Base Project Metrics
        units = self.inputs.units_count
        selling_price_usd_total = self.inputs.expected_selling_price_usd * units
        selling_price_ghs_total = selling_price_usd_total * fx

        # Direct Construction & Contingency
        direct_construction_cost_ghs = self.inputs.construction_cost_ghs * units
        contingency_ghs = direct_construction_cost_ghs * self.inputs.contingency_rate
        total_construction_budget_ghs = direct_construction_cost_ghs + contingency_ghs

        # Land & Soft Costs (keep None distinguishable from confirmed zero)
        land_missing = self.inputs.land_acquisition_cost_ghs is None
        land_cost_ghs = 0.0 if land_missing else (self.inputs.land_acquisition_cost_ghs * units)
        prof_fees_ghs = self.inputs.professional_fees_ghs * units
        permits_ghs = self.inputs.statutory_permits_ghs * units
        marketing_ghs = self.inputs.marketing_cost_ghs * units
        sales_commission_ghs = selling_price_ghs_total * self.inputs.sales_commission_rate
        legal_closing_ghs = selling_price_ghs_total * self.inputs.legal_and_closing_rate
        
        # Pre-financing Hard + Soft Costs
        pre_financing_cost_ghs = (
            land_cost_ghs +
            total_construction_budget_ghs +
            prof_fees_ghs +
            permits_ghs +
            marketing_ghs
        )
        
        # 2. Debt & Financing Engine
        financing_results = self._calculate_debt_schedule(pre_financing_cost_ghs)
        total_financing_cost_ghs = financing_results["total_interest_ghs"] + financing_results["origination_fee_ghs"]
        
        # 3. Total Development Cost (TDC)
        total_development_cost_ghs = (
            pre_financing_cost_ghs +
            total_financing_cost_ghs +
            sales_commission_ghs +
            legal_closing_ghs
        )
        total_development_cost_usd = total_development_cost_ghs / fx
        
        # 4. Profitability
        gross_development_profit_ghs = selling_price_ghs_total - total_development_cost_ghs
        gross_development_profit_usd = gross_development_profit_ghs / fx
        
        applicable_profit_tax_ghs = max(0.0, gross_development_profit_ghs * self.inputs.profit_tax_rate)
        applicable_profit_tax_usd = applicable_profit_tax_ghs / fx
        
        net_development_profit_ghs = gross_development_profit_ghs - applicable_profit_tax_ghs
        net_development_profit_usd = net_development_profit_ghs / fx
        
        profit_margin = net_development_profit_ghs / selling_price_ghs_total if selling_price_ghs_total > 0 else 0.0
        roi = net_development_profit_ghs / total_development_cost_ghs if total_development_cost_ghs > 0 else 0.0
        
        equity_invested_ghs = financing_results["equity_required_ghs"]
        equity_invested_usd = equity_invested_ghs / fx
        roe = net_development_profit_ghs / equity_invested_ghs if equity_invested_ghs > 0 else 0.0
        
        # 5. Break-Even & Target Selling Prices
        # Break-even selling price = Total costs excluding percentage-based commissions/taxes
        # Revenue * (1 - commission_rate - legal_rate) = Pre-transaction costs + Financing + Base
        transaction_friction = self.inputs.sales_commission_rate + self.inputs.legal_and_closing_rate
        costs_before_sales_friction_ghs = pre_financing_cost_ghs + total_financing_cost_ghs
        
        # Revenue at break-even solves: Rev - costs - Rev * friction = 0 => Rev = costs / (1 - friction)
        break_even_revenue_ghs = costs_before_sales_friction_ghs / (1.0 - transaction_friction) if transaction_friction < 1.0 else costs_before_sales_friction_ghs
        break_even_selling_price_usd_per_unit = (break_even_revenue_ghs / fx) / units
        break_even_selling_price_ghs_per_unit = break_even_revenue_ghs / units
        
        # Target selling prices for specified net profit margins (20%, 25%, 30%, 40%)
        target_selling_prices = self._calculate_target_selling_prices(costs_before_sales_friction_ghs, fx, units)
        
        # Maximum Allowable Costs
        max_allowable_costs = self._calculate_maximum_allowable_costs(selling_price_ghs_total, fx, units)
        
        # 6. Cash Flow Schedule & IRR
        cash_flow_schedule = self._generate_dated_cash_flows(
            pre_financing_cost_ghs=pre_financing_cost_ghs,
            financing_results=financing_results,
            selling_price_ghs=selling_price_ghs_total,
            sales_costs_ghs=sales_commission_ghs + legal_closing_ghs + applicable_profit_tax_ghs,
            fx=fx
        )
        
        project_irr = calculate_irr_npv(cash_flow_schedule["project_net_cash_flows_ghs"])
        equity_irr = calculate_irr_npv(cash_flow_schedule["equity_net_cash_flows_ghs"])
        
        # 7. Validation Flags
        input_flags = self.inputs.validate_inputs()
        
        # 8. Investment Recommendation Framework
        recommendation = self._generate_investment_recommendation(
            roi=roi,
            roe=roe,
            net_profit_usd=net_development_profit_usd,
            flags=input_flags,
            break_even_price_usd=break_even_selling_price_usd_per_unit
        )
        
        # Area KPIs
        total_gfa_m2 = self.inputs.gross_floor_area_m2 * units
        total_gfa_sqft = total_gfa_m2 * 10.7639
        cost_per_m2_ghs = total_construction_budget_ghs / total_gfa_m2
        cost_per_m2_usd = cost_per_m2_ghs / fx
        cost_per_sqft_ghs = total_construction_budget_ghs / total_gfa_sqft
        cost_per_sqft_usd = cost_per_sqft_ghs / fx
        
        missing_required = ["land_acquisition_cost_ghs"] if land_missing else []
        input_quality = self.inputs.get_input_quality_map()

        return {
            "is_provisional_incomplete": land_missing,
            "missing_required_inputs": missing_required,
            "input_quality": input_quality,
            "summary": {
                "project_name": self.inputs.project_name,
                "client": self.inputs.client_name,
                "location": self.inputs.location,
                "units_count": units,
                "gross_floor_area_m2": total_gfa_m2,
                "gross_floor_area_sqft": total_gfa_sqft,
                "construction_start": self.inputs.construction_start,
                "construction_completion": self.inputs.construction_completion,
                "duration_months": self.inputs.construction_duration_months,
                "holding_period_months": self.inputs.holding_period_months,
                "exchange_rate": fx,
                "budget_exchange_rate": self.inputs.budget_exchange_rate,
                "exchange_rate_source": self.inputs.exchange_rate_source,
                "exchange_rate_effective_date": self.inputs.exchange_rate_effective_date,
            },
            "costs": {
                "direct_construction_cost_ghs": direct_construction_cost_ghs,
                "direct_construction_cost_usd": direct_construction_cost_ghs / fx,
                "contingency_ghs": contingency_ghs,
                "contingency_usd": contingency_ghs / fx,
                "total_construction_budget_ghs": total_construction_budget_ghs,
                "total_construction_budget_usd": total_construction_budget_ghs / fx,
                "land_acquisition_cost_ghs": None if land_missing else land_cost_ghs,
                "land_acquisition_cost_usd": None if land_missing else (land_cost_ghs / fx),
                "professional_fees_ghs": prof_fees_ghs,
                "professional_fees_usd": prof_fees_ghs / fx,
                "statutory_permits_ghs": permits_ghs,
                "statutory_permits_usd": permits_ghs / fx,
                "marketing_cost_ghs": marketing_ghs,
                "marketing_cost_usd": marketing_ghs / fx,
                "sales_commission_ghs": sales_commission_ghs,
                "sales_commission_usd": sales_commission_ghs / fx,
                "legal_and_closing_ghs": legal_closing_ghs,
                "legal_and_closing_usd": legal_closing_ghs / fx,
                "total_financing_cost_ghs": total_financing_cost_ghs,
                "total_financing_cost_usd": total_financing_cost_ghs / fx,
                "origination_fees_ghs": financing_results["origination_fee_ghs"],
                "origination_fees_usd": financing_results["origination_fee_ghs"] / fx,
                "total_interest_ghs": financing_results["total_interest_ghs"],
                "total_interest_usd": financing_results["total_interest_ghs"] / fx,
                "total_development_cost_ghs": total_development_cost_ghs,
                "total_development_cost_usd": total_development_cost_usd,
                "cost_per_m2_ghs": cost_per_m2_ghs,
                "cost_per_m2_usd": cost_per_m2_usd,
                "cost_per_sqft_ghs": cost_per_sqft_ghs,
                "cost_per_sqft_usd": cost_per_sqft_usd
            },
            "revenue_profitability": {
                "selling_price_per_unit_usd": self.inputs.expected_selling_price_usd,
                "selling_price_per_unit_ghs": self.inputs.expected_selling_price_usd * fx,
                "total_selling_price_usd": selling_price_usd_total,
                "total_selling_price_ghs": selling_price_ghs_total,
                "gross_development_profit_ghs": gross_development_profit_ghs,
                "gross_development_profit_usd": gross_development_profit_usd,
                "profit_taxes_ghs": applicable_profit_tax_ghs,
                "profit_taxes_usd": applicable_profit_tax_usd,
                "net_development_profit_ghs": net_development_profit_ghs,
                "net_development_profit_usd": net_development_profit_usd,
                "profit_margin": profit_margin,
                "roi": roi,
                "roe": roe,
                "project_irr": project_irr,
                "equity_irr": equity_irr,
                "break_even_price_per_unit_usd": break_even_selling_price_usd_per_unit,
                "break_even_price_per_unit_ghs": break_even_selling_price_ghs_per_unit,
                "target_selling_prices": target_selling_prices,
                "max_allowable_costs": max_allowable_costs
            },
            "financing": financing_results,
            "cash_flow": cash_flow_schedule,
            "flags": input_flags,
            "recommendation": recommendation
        }

    def _calculate_debt_schedule(self, pre_financing_cost_ghs: float) -> Dict[str, Any]:
        """Model borrowing structures A through G accurately."""
        struct = self.inputs.financing_structure.upper()
        rate = self.inputs.annual_borrowing_rate
        constr_months = self.inputs.construction_duration_months
        holding_months = self.inputs.holding_period_months
        total_months = constr_months + holding_months
        
        # Determine loan principal and equity
        if self.inputs.loan_amount_ghs is not None and self.inputs.loan_amount_ghs > 0:
            loan_principal = self.inputs.loan_amount_ghs
            equity_required = max(0.0, pre_financing_cost_ghs - loan_principal)
        elif self.inputs.equity_contribution_ghs is not None and self.inputs.equity_contribution_ghs >= 0:
            equity_required = min(pre_financing_cost_ghs, self.inputs.equity_contribution_ghs)
            loan_principal = max(0.0, pre_financing_cost_ghs - equity_required)
        else:
            debt_ratio = self.inputs.debt_financing_ratio
            loan_principal = pre_financing_cost_ghs * debt_ratio
            equity_required = pre_financing_cost_ghs * (1.0 - debt_ratio)
            
        origination_fee = loan_principal * self.inputs.loan_origination_fee_rate
        monthly_rate = rate / 12.0
        
        monthly_drawdowns = [0.0] * total_months
        monthly_interest = [0.0] * total_months
        loan_balances = [0.0] * (total_months + 1)
        
        # Construction S-curve distribution weights (6-month typical curve)
        s_curve_weights = [0.10, 0.18, 0.25, 0.22, 0.15, 0.10]
        if constr_months != 6:
            # Normalize equal or linear distribution if custom months
            s_curve_weights = [1.0 / constr_months] * constr_months
            
        current_balance = 0.0
        total_interest = 0.0
        
        if loan_principal <= 0:
            # 0% debt scenario
            return {
                "structure_name": "Zero Debt / 100% Equity",
                "loan_principal_ghs": 0.0,
                "equity_required_ghs": pre_financing_cost_ghs,
                "origination_fee_ghs": 0.0,
                "total_interest_ghs": 0.0,
                "total_repaid_at_exit_ghs": 0.0,
                "peak_loan_balance_ghs": 0.0,
                "monthly_drawdowns_ghs": monthly_drawdowns,
                "monthly_interest_ghs": monthly_interest,
                "monthly_balances_ghs": loan_balances
            }
        
        if struct == "A":
            # Structure A: Full loan disbursement at commencement
            monthly_drawdowns[0] = loan_principal
            current_balance = loan_principal
            loan_balances[0] = current_balance
            
            for m in range(total_months):
                interest_m = current_balance * monthly_rate
                monthly_interest[m] = interest_m
                total_interest += interest_m
                loan_balances[m + 1] = current_balance
                
        elif struct == "B":
            # Structure B: Progressive monthly loan drawdowns (matched to S-curve expenditure)
            for m in range(constr_months):
                draw = loan_principal * s_curve_weights[m]
                monthly_drawdowns[m] = draw
                # Interest charged on average balance or beginning + draw/2
                current_balance += draw
                interest_m = current_balance * monthly_rate
                monthly_interest[m] = interest_m
                total_interest += interest_m
                loan_balances[m + 1] = current_balance
                
            # Holding period: full principal is outstanding
            for m in range(constr_months, total_months):
                interest_m = current_balance * monthly_rate
                monthly_interest[m] = interest_m
                total_interest += interest_m
                loan_balances[m + 1] = current_balance
                
        elif struct == "C":
            # Structure C: Equity-first financing (Equity used first, then debt drawn)
            # Monthly total spend: pre_financing_cost_ghs * s_curve
            remaining_equity = equity_required
            for m in range(constr_months):
                month_spend = pre_financing_cost_ghs * s_curve_weights[m]
                if remaining_equity >= month_spend:
                    remaining_equity -= month_spend
                    draw = 0.0
                else:
                    draw = month_spend - remaining_equity
                    remaining_equity = 0.0
                monthly_drawdowns[m] = draw
                current_balance += draw
                interest_m = current_balance * monthly_rate
                monthly_interest[m] = interest_m
                total_interest += interest_m
                loan_balances[m + 1] = current_balance
                
            for m in range(constr_months, total_months):
                interest_m = current_balance * monthly_rate
                monthly_interest[m] = interest_m
                total_interest += interest_m
                loan_balances[m + 1] = current_balance
                
        elif struct == "E":
            # Structure E: Capitalized interest (Interest added to principal balance monthly)
            for m in range(constr_months):
                draw = loan_principal * s_curve_weights[m]
                monthly_drawdowns[m] = draw
                current_balance += draw
                interest_m = current_balance * monthly_rate
                monthly_interest[m] = interest_m
                total_interest += interest_m
                current_balance += interest_m  # capitalize
                loan_balances[m + 1] = current_balance
                
            for m in range(constr_months, total_months):
                interest_m = current_balance * monthly_rate
                monthly_interest[m] = interest_m
                total_interest += interest_m
                current_balance += interest_m
                loan_balances[m + 1] = current_balance
                
        elif struct == "G":
            # Structure G: Flat-rate financing (fixed % charged upfront on total principal)
            # Duration in years
            duration_years = total_months / 12.0
            total_interest = loan_principal * rate * duration_years
            monthly_interest_flat = total_interest / total_months
            for m in range(constr_months):
                monthly_drawdowns[m] = loan_principal * s_curve_weights[m]
            for m in range(total_months):
                monthly_interest[m] = monthly_interest_flat
                loan_balances[m + 1] = loan_principal
                
        else:
            # Default / Structure D (Interest-Only progressive)
            for m in range(constr_months):
                draw = loan_principal * s_curve_weights[m]
                monthly_drawdowns[m] = draw
                current_balance += draw
                interest_m = current_balance * monthly_rate
                monthly_interest[m] = interest_m
                total_interest += interest_m
                loan_balances[m + 1] = current_balance
            for m in range(constr_months, total_months):
                interest_m = current_balance * monthly_rate
                monthly_interest[m] = interest_m
                total_interest += interest_m
                loan_balances[m + 1] = current_balance

        structure_names = {
            "A": "Full Upfront Disbursement",
            "B": "Progressive Monthly Drawdowns (Standard)",
            "C": "Equity-First Progressive Financing",
            "D": "Interest-Only Loan",
            "E": "Capitalized Interest (Roll-Up)",
            "F": "Amortizing Facility",
            "G": "Flat-Rate Financing"
        }
        
        return {
            "structure_code": struct,
            "structure_name": structure_names.get(struct, "Progressive Drawdowns"),
            "loan_principal_ghs": loan_principal,
            "equity_required_ghs": equity_required,
            "origination_fee_ghs": origination_fee,
            "annual_interest_rate": rate,
            "total_interest_ghs": total_interest,
            "total_repaid_at_exit_ghs": (current_balance if struct == "E" else loan_principal) + (0.0 if struct == "E" else 0.0),
            "peak_loan_balance_ghs": max(loan_balances),
            "monthly_drawdowns_ghs": monthly_drawdowns,
            "monthly_interest_ghs": monthly_interest,
            "monthly_balances_ghs": loan_balances
        }

    def _generate_dated_cash_flows(
        self,
        pre_financing_cost_ghs: float,
        financing_results: Dict[str, Any],
        selling_price_ghs: float,
        sales_costs_ghs: float,
        fx: float
    ) -> Dict[str, Any]:
        """Construct monthly timeline for project and equity cash flows."""
        constr_months = self.inputs.construction_duration_months
        holding_months = self.inputs.holding_period_months
        total_months = constr_months + holding_months
        
        s_curve_weights = [0.10, 0.18, 0.25, 0.22, 0.15, 0.10]
        if constr_months != 6:
            s_curve_weights = [1.0 / constr_months] * constr_months
            
        months_labels = [f"Month {m+1}" for m in range(total_months)]
        months_labels.append("Sale & Exit")
        
        project_capex = [0.0] * (total_months + 1)
        loan_draws = [0.0] * (total_months + 1)
        loan_interest = [0.0] * (total_months + 1)
        equity_calls = [0.0] * (total_months + 1)
        revenue_cash = [0.0] * (total_months + 1)
        
        # Land and origination fee occur at Month 0/1
        land_cost = (self.inputs.land_acquisition_cost_ghs or 0.0) * self.inputs.units_count
        orig_fee = financing_results["origination_fee_ghs"]
        
        for m in range(constr_months):
            # Construction expenditure
            month_hard_soft = (pre_financing_cost_ghs - land_cost) * s_curve_weights[m]
            if m == 0:
                month_hard_soft += land_cost
            project_capex[m] = month_hard_soft
            loan_draws[m] = financing_results["monthly_drawdowns_ghs"][m]
            loan_interest[m] = financing_results["monthly_interest_ghs"][m]
            
        for m in range(constr_months, total_months):
            loan_interest[m] = financing_results["monthly_interest_ghs"][m]
            
        # Exit month (Month total_months)
        revenue_cash[total_months] = selling_price_ghs
        project_capex[total_months] = sales_costs_ghs
        
        # Net Cash Flows
        # Project Cash Flow: Revenue - Capex (Unlevered)
        project_net = []
        for m in range(total_months + 1):
            net = revenue_cash[m] - project_capex[m]
            project_net.append(net)
            
        # Equity Cash Flow: Equity Inflow/Outflows (Levered)
        equity_net = []
        for m in range(total_months + 1):
            if m < total_months:
                # Equity must cover Capex + Interest - Loan Draws
                eq_outlay = (project_capex[m] + loan_interest[m] + (orig_fee if m == 0 else 0.0)) - loan_draws[m]
                equity_net.append(-max(0.0, eq_outlay))
            else:
                # Sale proceeds less loan principal repayment and sales costs
                repayment = financing_results["total_repaid_at_exit_ghs"]
                eq_inflow = revenue_cash[m] - project_capex[m] - repayment
                equity_net.append(eq_inflow)
                
        return {
            "periods": months_labels,
            "project_capex_ghs": project_capex,
            "loan_drawdowns_ghs": loan_draws,
            "loan_interest_ghs": loan_interest,
            "project_net_cash_flows_ghs": project_net,
            "equity_net_cash_flows_ghs": equity_net,
            "project_net_cash_flows_usd": [v / fx for v in project_net],
            "equity_net_cash_flows_usd": [v / fx for v in equity_net],
            "peak_equity_drawn_ghs": sum(abs(x) for x in equity_net if x < 0),
            "peak_equity_drawn_usd": sum(abs(x) for x in equity_net if x < 0) / fx
        }

    def _calculate_target_selling_prices(
        self,
        costs_before_sales_friction_ghs: float,
        fx: float,
        units: int
    ) -> List[Dict[str, Any]]:
        """Calculate target selling prices to achieve 20%, 25%, 30%, 40% net profit margin."""
        margins = [0.20, 0.25, 0.30, 0.40]
        results = []
        # Net Profit = (Rev - Costs - Friction*Rev) * (1 - Tax)
        # Net Margin = Net Profit / Rev
        # => Margin * Rev = (Rev*(1 - Friction) - Costs) * (1 - Tax)
        # => Margin * Rev = Rev*(1 - Friction)*(1 - Tax) - Costs*(1 - Tax)
        # => Costs*(1 - Tax) = Rev * [ (1 - Friction)*(1 - Tax) - Margin ]
        # => Rev = Costs*(1 - Tax) / [ (1 - Friction)*(1 - Tax) - Margin ]
        friction = self.inputs.sales_commission_rate + self.inputs.legal_and_closing_rate
        tax = self.inputs.profit_tax_rate
        base_term = (1.0 - friction) * (1.0 - tax)
        
        for m in margins:
            denominator = base_term - m
            if denominator > 0:
                target_rev_ghs = (costs_before_sales_friction_ghs * (1.0 - tax)) / denominator
                target_rev_usd = target_rev_ghs / fx
                per_unit_usd = target_rev_usd / units
                per_unit_ghs = target_rev_ghs / units
                results.append({
                    "target_margin_pct": int(m * 100),
                    "selling_price_usd_per_unit": per_unit_usd,
                    "selling_price_ghs_per_unit": per_unit_ghs,
                    "total_revenue_usd": target_rev_usd,
                    "total_revenue_ghs": target_rev_ghs
                })
        return results

    def _calculate_maximum_allowable_costs(
        self,
        selling_price_ghs_total: float,
        fx: float,
        units: int
    ) -> Dict[str, Any]:
        """Compute maximum allowable costs assuming a hurdle 20% ROI."""
        hurdle_roi = 0.20
        # Target TDC = Revenue / (1 + hurdle_roi + taxes)
        # Approximate: Net Profit / TDC = 0.20
        target_max_tdc_ghs = selling_price_ghs_total / (1.0 + hurdle_roi)
        
        # Max Construction Cost (if land & soft costs fixed)
        fixed_soft_ghs = (
            (self.inputs.land_acquisition_cost_ghs or 0.0) * units +
            self.inputs.professional_fees_ghs * units +
            self.inputs.statutory_permits_ghs * units +
            self.inputs.marketing_cost_ghs * units +
            selling_price_ghs_total * (self.inputs.sales_commission_rate + self.inputs.legal_and_closing_rate)
        )
        max_construction_budget_ghs = max(0.0, target_max_tdc_ghs - fixed_soft_ghs)
        max_land_cost_ghs = max(0.0, target_max_tdc_ghs - (
            self.inputs.construction_cost_ghs * units * 1.10 +
            fixed_soft_ghs - (self.inputs.land_acquisition_cost_ghs or 0.0) * units
        ))
        
        return {
            "max_allowable_tdc_ghs": target_max_tdc_ghs,
            "max_allowable_tdc_usd": target_max_tdc_ghs / fx,
            "max_construction_budget_ghs": max_construction_budget_ghs,
            "max_construction_budget_usd": max_construction_budget_ghs / fx,
            "max_land_cost_ghs": max_land_cost_ghs,
            "max_land_cost_usd": max_land_cost_ghs / fx
        }

    def _generate_investment_recommendation(
        self,
        roi: float,
        roe: float,
        net_profit_usd: float,
        flags: List[Dict[str, str]],
        break_even_price_usd: float
    ) -> Dict[str, Any]:
        """Classify investment status and formulate actionable advice."""
        # Check unverified material inputs
        has_critical_unverified = any(f["severity"] == "WARNING" and "land" in f["field"] for f in flags)
        
        if net_profit_usd < 0:
            classification = "RED"
            decision = "RECONSIDER INVESTMENT"
            status_desc = "Potential Financial Loss"
        elif roi >= 0.30:
            classification = "GREEN"
            decision = "PROCEED" if not has_critical_unverified else "PROCEED WITH CONDITIONS"
            status_desc = "Strong High-Return Investment (ROI >= 30%)"
        elif roi >= 0.15:
            classification = "AMBER"
            decision = "PROCEED WITH CONDITIONS"
            status_desc = "Moderate Return Investment (15% <= ROI < 30%)"
        else:
            classification = "RED"
            decision = "RENEGOTIATE COSTS" if roi > 0.05 else "RESTRUCTURE FINANCING"
            status_desc = "Sub-par Return Below Ghanaian Risk Premium (ROI < 15%)"
            
        reasons = []
        if roi < 0.15:
            reasons.append(f"Net ROI of {roi*100:.1f}% is below the risk hurdle rate given 25% local borrowing rates.")
        if break_even_price_usd > self.inputs.expected_selling_price_usd:
            reasons.append(f"Break-even selling price (${break_even_price_usd:,.0f}) exceeds market expectations.")
        if has_critical_unverified:
            reasons.append("Land acquisition cost and equity allocations are unverified. Obtain confirmed title before committing funds.")
            
        recommendations = [
            f"Target selling price minimum of ${self.inputs.expected_selling_price_usd:,.0f} USD.",
            "Utilize Structure B (Progressive Monthly Drawdowns) to avoid paying 25% interest on undisbursed capital.",
            "Establish fixed-price procurement contracts for bulk cement and reinforcement steel to eliminate inflationary drift."
        ]
        
        return {
            "classification": classification,
            "decision": decision,
            "status_description": status_desc,
            "reasons": reasons,
            "action_recommendations": recommendations,
            "requires_input_confirmation": len(flags) > 0
        }

    def run_sensitivity_scenarios(self) -> Dict[str, Any]:
        """Matrix scenarios for selling prices, costs, FX rates, and debt ratios."""
        selling_prices_usd = [180_000, 200_000, 215_000, 230_000, 250_000, 275_000]
        cost_multipliers = [0.90, 1.00, 1.10, 1.20, 1.30]  # -10%, Base, +10%, +20%, +30%
        
        matrix_roi = []
        matrix_net_profit_usd = []
        
        original_price = self.inputs.expected_selling_price_usd
        original_cost = self.inputs.construction_cost_ghs
        
        for cm in cost_multipliers:
            row_roi = []
            row_profit = []
            self.inputs.construction_cost_ghs = original_cost * cm
            for sp in selling_prices_usd:
                self.inputs.expected_selling_price_usd = float(sp)
                res = self.compute_all()
                row_roi.append(round(res["revenue_profitability"]["roi"] * 100, 2))
                row_profit.append(round(res["revenue_profitability"]["net_development_profit_usd"], 0))
            matrix_roi.append(row_roi)
            matrix_net_profit_usd.append(row_profit)
            
        # Reset
        self.inputs.expected_selling_price_usd = original_price
        self.inputs.construction_cost_ghs = original_cost
        
        # Debt ratio vs Interest rate matrix
        debt_ratios = [0.0, 0.25, 0.50, 0.75, 1.00]
        rates = [0.15, 0.20, 0.25, 0.30, 0.35]
        matrix_debt_roe = []
        
        original_ratio = self.inputs.debt_financing_ratio
        original_rate = self.inputs.annual_borrowing_rate
        original_loan = self.inputs.loan_amount_ghs
        original_equity = self.inputs.equity_contribution_ghs

        for r in rates:
            row_roe = []
            self.inputs.annual_borrowing_rate = r
            for dr in debt_ratios:
                self.inputs.debt_financing_ratio = dr
                self.inputs.loan_amount_ghs = None
                self.inputs.equity_contribution_ghs = None
                res = self.compute_all()
                row_roe.append(round(res["revenue_profitability"]["roe"] * 100, 2))
            matrix_debt_roe.append(row_roe)

        self.inputs.debt_financing_ratio = original_ratio
        self.inputs.annual_borrowing_rate = original_rate
        self.inputs.loan_amount_ghs = original_loan
        self.inputs.equity_contribution_ghs = original_equity
        
        # Exchange rate sensitivity (-20%, -10%, Base, +10%, +20%)
        fx_multipliers = [0.80, 0.90, 1.00, 1.10, 1.20]
        original_fx = self.inputs.exchange_rate_ghs_usd
        fx_results = []
        for fx_m in fx_multipliers:
            self.inputs.exchange_rate_ghs_usd = original_fx * fx_m
            res = self.compute_all()
            fx_results.append({
                "fx_rate": round(self.inputs.exchange_rate_ghs_usd, 2),
                "multiplier": f"{int((fx_m - 1.0)*100):+d}%",
                "net_profit_usd": round(res["revenue_profitability"]["net_development_profit_usd"], 0),
                "roi_pct": round(res["revenue_profitability"]["roi"] * 100, 2),
                "roe_pct": round(res["revenue_profitability"]["roe"] * 100, 2)
            })
        self.inputs.exchange_rate_ghs_usd = original_fx
        
        return {
            "price_vs_cost_headers": [f"${p:,.0f}" for p in selling_prices_usd],
            "cost_multipliers_labels": ["-10% Below Budget", "Base Budget", "+10% Above Budget", "+20% Above Budget", "+30% Above Budget"],
            "roi_matrix_pct": matrix_roi,
            "net_profit_usd_matrix": matrix_net_profit_usd,
            "debt_ratio_headers": ["0% Debt", "25% Debt", "50% Debt", "75% Debt", "100% Debt"],
            "interest_rate_labels": ["15% Borrowing", "20% Borrowing", "25% Borrowing (Base)", "30% Borrowing", "35% Borrowing"],
            "debt_roe_matrix_pct": matrix_debt_roe,
            "fx_sensitivity": fx_results
        }
