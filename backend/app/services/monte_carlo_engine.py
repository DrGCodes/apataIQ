"""
Monte Carlo Risk Simulation Engine
Augustus Frimpong Residential Development — Greater Accra, Ghana

Uses NumPy for reproducible vectorized stochastic risk modeling with explicit,
validated configuration parameters linked to persisted project settings.
"""

from typing import Dict, Any, Optional
import numpy as np
from pydantic import BaseModel, model_validator


class MonteCarloConfig(BaseModel):
    iterations: int = 10_000
    random_seed: int = 42
    material_cost_share: float = 0.60
    labour_cost_share: float = 0.35
    equipment_cost_share: float = 0.05
    material_shock_min: float = 0.95
    material_shock_mode: float = 1.08
    material_shock_max: float = 1.25
    labour_shock_min: float = 0.98
    labour_shock_mode: float = 1.06
    labour_shock_max: float = 1.18
    equipment_shock_min: float = 0.95
    equipment_shock_mode: float = 1.05
    equipment_shock_max: float = 1.20
    fx_std_dev: float = 1.2
    fx_min: float = 13.5
    fx_max: float = 22.0
    delay_months_min: float = 0.0
    delay_months_mode: float = 0.5
    delay_months_max: float = 4.0
    holding_months_min: float = 1.0
    holding_months_max: float = 6.0
    interest_rate_min: float = 0.18
    interest_rate_max: float = 0.32
    monthly_delay_overhead_ghs: float = 12_000.0
    selling_price_min_usd: float = 190_000.0
    selling_price_max_usd: float = 265_000.0

    @model_validator(mode="after")
    def validate_bounds(self):
        if self.iterations < 500 or self.iterations > 200_000:
            raise ValueError("iterations must be between 500 and 200,000.")
        share_sum = round(self.material_cost_share + self.labour_cost_share + self.equipment_cost_share, 6)
        if abs(share_sum - 1.0) > 1e-4:
            raise ValueError("material_cost_share + labour_cost_share + equipment_cost_share must equal 1.0.")
        triplets = [
            ("material_shock", self.material_shock_min, self.material_shock_mode, self.material_shock_max),
            ("labour_shock", self.labour_shock_min, self.labour_shock_mode, self.labour_shock_max),
            ("equipment_shock", self.equipment_shock_min, self.equipment_shock_mode, self.equipment_shock_max),
            ("delay_months", self.delay_months_min, self.delay_months_mode, self.delay_months_max),
        ]
        for label, lo, mid, hi in triplets:
            if not (lo <= mid <= hi) or lo >= hi:
                raise ValueError(f"Invalid triangular bounds for {label}: min <= mode <= max and min < max required.")
        if self.fx_min <= 0 or self.fx_min >= self.fx_max or self.fx_std_dev < 0:
            raise ValueError("Invalid FX volatility bounds.")
        if self.holding_months_min < 0 or self.holding_months_min > self.holding_months_max:
            raise ValueError("Invalid holding_months bounds.")
        if self.interest_rate_min < 0 or self.interest_rate_min >= self.interest_rate_max:
            raise ValueError("Invalid interest_rate bounds.")
        if self.selling_price_min_usd <= 0 or self.selling_price_min_usd >= self.selling_price_max_usd:
            raise ValueError("Invalid selling_price_usd bounds.")
        if self.monthly_delay_overhead_ghs < 0:
            raise ValueError("monthly_delay_overhead_ghs cannot be negative.")
        return self


class MonteCarloSimulationEngine:
    def __init__(
        self,
        iterations: int = 10_000,
        random_seed: int = 42,
        config: Optional[MonteCarloConfig] = None,
    ):
        if config is not None:
            self.config = config
            if iterations != 10_000:
                self.config = self.config.model_copy(update={"iterations": iterations})
            if random_seed != 42:
                self.config = self.config.model_copy(update={"random_seed": random_seed})
        else:
            self.config = MonteCarloConfig(iterations=iterations, random_seed=random_seed)
        self.iterations = self.config.iterations
        self.random_seed = self.config.random_seed

    def run_simulation(
        self,
        base_construction_cost_ghs: float = 1_345_200.0,
        base_contingency_ghs: float = 134_520.0,
        base_selling_price_usd: float = 230_000.0,
        base_exchange_rate: float = 16.0,
        base_interest_rate: float = 0.25,
        base_land_cost_ghs: Optional[float] = 180_000.0,
        base_soft_costs_ghs: float = 135_000.0,
        units_count: int = 1,
        debt_financing_ratio: float = 0.65,
        loan_origination_fee_rate: float = 0.02,
        sales_commission_rate: float = 0.05,
        legal_and_closing_rate: float = 0.02,
        profit_tax_rate: float = 0.15,
        base_construction_months: int = 6,
    ) -> Dict[str, Any]:
        """Execute reproducible vectorized Monte Carlo simulation linked to project parameters."""
        if base_construction_cost_ghs <= 0:
            raise ValueError("base_construction_cost_ghs must be positive.")
        if base_selling_price_usd <= 0:
            raise ValueError("base_selling_price_usd must be positive.")
        if base_exchange_rate <= 0:
            raise ValueError("base_exchange_rate must be positive.")
        if base_land_cost_ghs is None:
            raise ValueError("base_land_cost_ghs is missing; confirm land acquisition cost before running risk simulation.")
        if not (0.0 <= debt_financing_ratio <= 1.0):
            raise ValueError("debt_financing_ratio must be between 0.0 and 1.0.")

        cfg = self.config
        rng = np.random.default_rng(cfg.random_seed)
        n = cfg.iterations
        u = max(1, int(units_count))

        total_base_construction = base_construction_cost_ghs * u
        total_base_land = base_land_cost_ghs * u
        total_base_soft = base_soft_costs_ghs * u

        # 1. Construction cost shocks
        mat_factor = rng.triangular(cfg.material_shock_min, cfg.material_shock_mode, cfg.material_shock_max, size=n)
        lab_factor = rng.triangular(cfg.labour_shock_min, cfg.labour_shock_mode, cfg.labour_shock_max, size=n)
        eq_factor = rng.triangular(cfg.equipment_shock_min, cfg.equipment_shock_mode, cfg.equipment_shock_max, size=n)
        simulated_direct_construction_ghs = total_base_construction * (
            cfg.material_cost_share * mat_factor
            + cfg.labour_cost_share * lab_factor
            + cfg.equipment_cost_share * eq_factor
        )

        # 2. Exchange rate volatility centered on project exchange rate
        fx_lo = min(cfg.fx_min, base_exchange_rate * 0.85)
        fx_hi = max(cfg.fx_max, base_exchange_rate * 1.35)
        simulated_fx = np.clip(rng.normal(loc=base_exchange_rate, scale=cfg.fx_std_dev, size=n), fx_lo, fx_hi)

        # 3. Delay & holding periods
        simulated_delay_months = rng.triangular(cfg.delay_months_min, cfg.delay_months_mode, cfg.delay_months_max, size=n)
        if cfg.holding_months_min == cfg.holding_months_max:
            simulated_holding_months = np.full(n, cfg.holding_months_min)
        else:
            simulated_holding_months = rng.uniform(cfg.holding_months_min, cfg.holding_months_max, size=n)

        # 4. Borrowing interest rate centered on project rate
        ir_lo = min(cfg.interest_rate_min, base_interest_rate)
        ir_hi = max(cfg.interest_rate_max, base_interest_rate)
        if ir_lo == ir_hi:
            simulated_interest_rate = np.full(n, base_interest_rate)
        else:
            simulated_interest_rate = rng.triangular(ir_lo, base_interest_rate, ir_hi, size=n)

        # 5. Financing costs linked to project debt ratio and fee rates
        loan_principal = simulated_direct_construction_ghs * debt_financing_ratio
        constr_interest = loan_principal * 0.55 * (simulated_interest_rate / 12.0) * (base_construction_months + simulated_delay_months)
        holding_interest = loan_principal * (simulated_interest_rate / 12.0) * simulated_holding_months
        origination_fees = loan_principal * loan_origination_fee_rate
        simulated_financing_cost_ghs = constr_interest + holding_interest + origination_fees

        delay_overhead_ghs = simulated_delay_months * cfg.monthly_delay_overhead_ghs

        simulated_pre_sales_tdc_ghs = (
            total_base_land
            + simulated_direct_construction_ghs
            + total_base_soft
            + simulated_financing_cost_ghs
            + delay_overhead_ghs
        )

        # 6. Exit selling price linked to project expected_selling_price_usd
        sp_lo = min(cfg.selling_price_min_usd, base_selling_price_usd * 0.85)
        sp_hi = max(cfg.selling_price_max_usd, base_selling_price_usd * 1.15)
        simulated_selling_price_usd_per_unit = rng.triangular(sp_lo, base_selling_price_usd, sp_hi, size=n)
        simulated_total_sales_usd = simulated_selling_price_usd_per_unit * u
        simulated_total_sales_ghs = simulated_total_sales_usd * simulated_fx

        sales_friction_rate = sales_commission_rate + legal_and_closing_rate
        sales_friction_ghs = simulated_total_sales_ghs * sales_friction_rate

        simulated_tdc_ghs = simulated_pre_sales_tdc_ghs + sales_friction_ghs
        simulated_tdc_usd = simulated_tdc_ghs / simulated_fx

        simulated_gross_profit_ghs = simulated_total_sales_ghs - simulated_tdc_ghs
        simulated_profit_tax_ghs = np.maximum(0.0, simulated_gross_profit_ghs * profit_tax_rate)
        simulated_net_profit_ghs = simulated_gross_profit_ghs - simulated_profit_tax_ghs
        simulated_net_profit_usd = simulated_net_profit_ghs / simulated_fx

        simulated_roi = simulated_net_profit_ghs / simulated_tdc_ghs
        simulated_equity = simulated_pre_sales_tdc_ghs * (1.0 - debt_financing_ratio)
        simulated_roe = simulated_net_profit_ghs / np.maximum(100.0, simulated_equity)

        prob_loss = float(np.mean(simulated_net_profit_ghs < 0.0))
        prob_roi_20 = float(np.mean(simulated_roi >= 0.20))
        prob_roi_30 = float(np.mean(simulated_roi >= 0.30))
        prob_budget_overrun = float(
            np.mean(simulated_direct_construction_ghs > (total_base_construction + base_contingency_ghs * u))
        )

        p10_tdc_ghs = float(np.percentile(simulated_tdc_ghs, 10))
        p50_tdc_ghs = float(np.percentile(simulated_tdc_ghs, 50))
        p90_tdc_ghs = float(np.percentile(simulated_tdc_ghs, 90))

        p10_tdc_usd = float(np.percentile(simulated_tdc_usd, 10))
        p50_tdc_usd = float(np.percentile(simulated_tdc_usd, 50))
        p90_tdc_usd = float(np.percentile(simulated_tdc_usd, 90))

        expected_profit_ghs = float(np.mean(simulated_net_profit_ghs))
        median_profit_ghs = float(np.median(simulated_net_profit_ghs))
        expected_profit_usd = float(np.mean(simulated_net_profit_usd))
        median_profit_usd = float(np.median(simulated_net_profit_usd))

        p90_construction_ghs = float(np.percentile(simulated_direct_construction_ghs, 90))
        risk_adjusted_contingency_ghs = max(0.0, p90_construction_ghs - total_base_construction)
        risk_adjusted_contingency_pct = (risk_adjusted_contingency_ghs / total_base_construction) * 100.0
        default_contingency_ghs = base_contingency_ghs * u

        hist_profit, bin_edges_profit = np.histogram(simulated_net_profit_usd, bins=30)
        profit_bins = [
            {
                "bin_start_usd": float(bin_edges_profit[i]),
                "bin_end_usd": float(bin_edges_profit[i + 1]),
                "bin_mid_usd": float((bin_edges_profit[i] + bin_edges_profit[i + 1]) / 2.0),
                "frequency": int(hist_profit[i]),
            }
            for i in range(len(hist_profit))
        ]

        return {
            "iterations": n,
            "random_seed": cfg.random_seed,
            "config": cfg.model_dump(),
            "project_assumptions_applied": {
                "base_construction_cost_ghs": base_construction_cost_ghs,
                "base_contingency_ghs": base_contingency_ghs,
                "base_selling_price_usd": base_selling_price_usd,
                "base_exchange_rate": base_exchange_rate,
                "base_interest_rate": base_interest_rate,
                "base_land_cost_ghs": base_land_cost_ghs,
                "base_soft_costs_ghs": base_soft_costs_ghs,
                "units_count": u,
                "debt_financing_ratio": debt_financing_ratio,
                "loan_origination_fee_rate": loan_origination_fee_rate,
                "sales_friction_rate": sales_friction_rate,
                "profit_tax_rate": profit_tax_rate,
                "base_construction_months": base_construction_months,
            },
            "probabilities": {
                "probability_of_financial_loss": round(prob_loss * 100.0, 2),
                "probability_of_achieving_20pct_roi": round(prob_roi_20 * 100.0, 2),
                "probability_of_achieving_30pct_roi": round(prob_roi_30 * 100.0, 2),
                "probability_of_exceeding_construction_budget": round(prob_budget_overrun * 100.0, 2),
            },
            "profitability_distribution": {
                "expected_net_profit_ghs": round(expected_profit_ghs, 2),
                "expected_net_profit_usd": round(expected_profit_usd, 2),
                "median_net_profit_ghs": round(median_profit_ghs, 2),
                "median_net_profit_usd": round(median_profit_usd, 2),
                "standard_deviation_usd": round(float(np.std(simulated_net_profit_usd)), 2),
                "profit_histogram_bins": profit_bins,
            },
            "cost_percentiles": {
                "p10_development_cost_ghs": round(p10_tdc_ghs, 2),
                "p50_development_cost_ghs": round(p50_tdc_ghs, 2),
                "p90_development_cost_ghs": round(p90_tdc_ghs, 2),
                "p10_development_cost_usd": round(p10_tdc_usd, 2),
                "p50_development_cost_usd": round(p50_tdc_usd, 2),
                "p90_development_cost_usd": round(p90_tdc_usd, 2),
            },
            "contingency_analysis": {
                "default_10pct_contingency_ghs": round(default_contingency_ghs, 2),
                "default_10pct_contingency_usd": round(default_contingency_ghs / base_exchange_rate, 2),
                "simulated_p90_contingency_ghs": round(risk_adjusted_contingency_ghs, 2),
                "simulated_p90_contingency_usd": round(risk_adjusted_contingency_ghs / base_exchange_rate, 2),
                "simulated_contingency_percentage": round(risk_adjusted_contingency_pct, 2),
                "contingency_adequacy": "ADEQUATE" if default_contingency_ghs >= risk_adjusted_contingency_ghs else "BUFFER_EXPANSION_RECOMMENDED",
                "variance_ghs": round(default_contingency_ghs - risk_adjusted_contingency_ghs, 2),
            },
            "assumed_distributions_note": (
                "Stochastic shock bounds are expert modeling assumptions stored in MonteCarloConfig; "
                "capital structure, tax, friction, and base costs follow persisted project parameters."
            ),
        }
