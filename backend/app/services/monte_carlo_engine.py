"""
Monte Carlo Risk Simulation Engine (10,000 Iterations)
Augustus Frimpong Residential Development — Greater Accra, Ghana

Uses NumPy & SciPy for vectorized, deterministic stochastic risk modeling:
Simulates simultaneous volatility across:
1. Construction material inflation (Cement, Steel, Aggregates)
2. Artisan & subcontractor labour cost escalation
3. GHS/USD exchange rate volatility
4. Construction schedule delays (carrying interest & site overhead)
5. Commercial bank borrowing interest rate (18% - 32%)
6. Residential exit selling price ($190,000 - $265,000)
7. Post-construction holding & marketing period (0 - 6 months)

Outputs:
- Expected & Median Profit (GHS & USD)
- Probability of Financial Loss
- Probability of reaching 20% and 30% Net ROI
- Probability of Budget Overrun
- P10, P50, P90 Development Cost Estimates
- Empirical Risk-Adjusted Contingency Requirement vs Default 10% Provision
"""

import numpy as np
from typing import Dict, Any, List, Optional


class MonteCarloSimulationEngine:
    def __init__(self, iterations: int = 10_000, random_seed: int = 42):
        self.iterations = max(10_000, iterations)
        self.random_seed = random_seed

    def run_simulation(
        self,
        base_construction_cost_ghs: float = 1_345_200.0,
        base_contingency_ghs: float = 134_520.0,
        base_selling_price_usd: float = 230_000.0,
        base_exchange_rate: float = 16.0,
        base_interest_rate: float = 0.25,
        base_land_cost_ghs: float = 180_000.0,
        base_soft_costs_ghs: float = 135_000.0,  # Permits, prof fees, marketing
        units_count: int = 1
    ) -> Dict[str, Any]:
        """Execute 10,000 vector iterations simulating simultaneous project risks."""
        np.random.seed(self.random_seed)
        n = self.iterations
        u = units_count

        total_base_construction = base_construction_cost_ghs * u
        total_base_land = base_land_cost_ghs * u
        total_base_soft = base_soft_costs_ghs * u

        # 1. Material price shocks (Triangular: -5% to +25%, mode +8%)
        # Materials represent ~60% of construction cost
        mat_factor = np.random.triangular(0.95, 1.08, 1.25, size=n)
        
        # 2. Labour rate escalation (Triangular: -2% to +18%, mode +6%)
        # Labour represents ~35% of construction cost
        lab_factor = np.random.triangular(0.98, 1.06, 1.18, size=n)
        
        # 3. Equipment & other factor (~5%)
        eq_factor = np.random.triangular(0.95, 1.05, 1.20, size=n)
        
        simulated_direct_construction_ghs = total_base_construction * (
            0.60 * mat_factor + 0.35 * lab_factor + 0.05 * eq_factor
        )

        # 4. Exchange rate volatility (Normal: mean=16.0, std=1.2, clipped [13.5, 22.0])
        simulated_fx = np.clip(np.random.normal(loc=base_exchange_rate, scale=1.2, size=n), 13.5, 22.0)

        # 5. Construction schedule delay in months (Discrete/Triangular: 0 to 4 months, mode 0.5)
        simulated_delay_months = np.random.triangular(0.0, 0.5, 4.0, size=n)
        
        # 6. Post-construction holding period in months (Uniform 1.0 to 6.0 months)
        simulated_holding_months = np.random.uniform(1.0, 6.0, size=n)
        
        # Total loan duration months = 6 (base) + delay + holding
        simulated_loan_months = 6.0 + simulated_delay_months + simulated_holding_months

        # 7. Borrowing interest rate (Triangular: 18% to 32%, mode 25%)
        simulated_interest_rate = np.random.triangular(0.18, base_interest_rate, 0.32, size=n)

        # 8. Financing cost calculation (Progressive drawdowns + holding)
        # Average outstanding principal during construction ~ 50% * debt_ratio
        # During delay & holding ~ 100% * debt_ratio
        debt_ratio = 0.65
        loan_principal = simulated_direct_construction_ghs * debt_ratio
        
        constr_interest = loan_principal * 0.55 * (simulated_interest_rate / 12.0) * (6.0 + simulated_delay_months)
        holding_interest = loan_principal * (simulated_interest_rate / 12.0) * simulated_holding_months
        origination_fees = loan_principal * 0.02
        simulated_financing_cost_ghs = constr_interest + holding_interest + origination_fees

        # Additional site overhead during delays (GHS 12,000 / month)
        delay_overhead_ghs = simulated_delay_months * 12_000.0

        # Pre-sales TDC
        simulated_pre_sales_tdc_ghs = (
            total_base_land +
            simulated_direct_construction_ghs +
            total_base_soft +
            simulated_financing_cost_ghs +
            delay_overhead_ghs
        )

        # 9. Exit Selling Price (Triangular: $190,000 to $265,000, mode $230,000 per unit)
        simulated_selling_price_usd_per_unit = np.random.triangular(190_000.0, base_selling_price_usd, 265_000.0, size=n)
        simulated_total_sales_usd = simulated_selling_price_usd_per_unit * u
        simulated_total_sales_ghs = simulated_total_sales_usd * simulated_fx

        # Sales commission (5%) + legal closing (2%)
        sales_friction_ghs = simulated_total_sales_ghs * 0.07

        # Total Development Cost
        simulated_tdc_ghs = simulated_pre_sales_tdc_ghs + sales_friction_ghs
        simulated_tdc_usd = simulated_tdc_ghs / simulated_fx

        # Gross & Net Profit
        simulated_gross_profit_ghs = simulated_total_sales_ghs - simulated_tdc_ghs
        simulated_profit_tax_ghs = np.maximum(0.0, simulated_gross_profit_ghs * 0.15)
        simulated_net_profit_ghs = simulated_gross_profit_ghs - simulated_profit_tax_ghs
        simulated_net_profit_usd = simulated_net_profit_ghs / simulated_fx

        # ROI & ROE
        simulated_roi = simulated_net_profit_ghs / simulated_tdc_ghs
        simulated_equity = simulated_pre_sales_tdc_ghs * (1.0 - debt_ratio)
        simulated_roe = simulated_net_profit_ghs / np.maximum(100.0, simulated_equity)

        # Metrics calculation
        prob_loss = float(np.mean(simulated_net_profit_ghs < 0.0))
        prob_roi_20 = float(np.mean(simulated_roi >= 0.20))
        prob_roi_30 = float(np.mean(simulated_roi >= 0.30))
        prob_budget_overrun = float(np.mean(simulated_direct_construction_ghs > (total_base_construction + base_contingency_ghs * u)))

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

        # Risk-adjusted contingency requirement:
        # Difference between P90 simulated construction cost and base direct construction cost
        p90_construction_ghs = float(np.percentile(simulated_direct_construction_ghs, 90))
        risk_adjusted_contingency_ghs = max(0.0, p90_construction_ghs - total_base_construction)
        risk_adjusted_contingency_pct = (risk_adjusted_contingency_ghs / total_base_construction) * 100.0
        default_contingency_ghs = base_contingency_ghs * u

        # Generate histogram bins for plotting (30 bins)
        hist_profit, bin_edges_profit = np.histogram(simulated_net_profit_usd, bins=30)
        profit_bins = [
            {
                "bin_start_usd": float(bin_edges_profit[i]),
                "bin_end_usd": float(bin_edges_profit[i+1]),
                "bin_mid_usd": float((bin_edges_profit[i] + bin_edges_profit[i+1]) / 2.0),
                "frequency": int(hist_profit[i])
            }
            for i in range(len(hist_profit))
        ]

        return {
            "iterations": n,
            "random_seed": self.random_seed,
            "probabilities": {
                "probability_of_financial_loss": round(prob_loss * 100.0, 2),
                "probability_of_achieving_20pct_roi": round(prob_roi_20 * 100.0, 2),
                "probability_of_achieving_30pct_roi": round(prob_roi_30 * 100.0, 2),
                "probability_of_exceeding_construction_budget": round(prob_budget_overrun * 100.0, 2)
            },
            "profitability_distribution": {
                "expected_net_profit_ghs": round(expected_profit_ghs, 2),
                "expected_net_profit_usd": round(expected_profit_usd, 2),
                "median_net_profit_ghs": round(median_profit_ghs, 2),
                "median_net_profit_usd": round(median_profit_usd, 2),
                "standard_deviation_usd": round(float(np.std(simulated_net_profit_usd)), 2),
                "profit_histogram_bins": profit_bins
            },
            "cost_percentiles": {
                "p10_development_cost_ghs": round(p10_tdc_ghs, 2),
                "p50_development_cost_ghs": round(p50_tdc_ghs, 2),
                "p90_development_cost_ghs": round(p90_tdc_ghs, 2),
                "p10_development_cost_usd": round(p10_tdc_usd, 2),
                "p50_development_cost_usd": round(p50_tdc_usd, 2),
                "p90_development_cost_usd": round(p90_tdc_usd, 2)
            },
            "contingency_analysis": {
                "default_10pct_contingency_ghs": round(default_contingency_ghs, 2),
                "default_10pct_contingency_usd": round(default_contingency_ghs / base_exchange_rate, 2),
                "simulated_p90_contingency_ghs": round(risk_adjusted_contingency_ghs, 2),
                "simulated_p90_contingency_usd": round(risk_adjusted_contingency_ghs / base_exchange_rate, 2),
                "simulated_contingency_percentage": round(risk_adjusted_contingency_pct, 2),
                "contingency_adequacy": "ADEQUATE" if default_contingency_ghs >= risk_adjusted_contingency_ghs else "BUFFER_EXPANSION_RECOMMENDED",
                "variance_ghs": round(default_contingency_ghs - risk_adjusted_contingency_ghs, 2)
            },
            "assumed_distributions_note": "Distribution parameters are calibrated based on 2026 Greater Accra real estate benchmarks and macroeconomic volatility. They represent expert stochastic modeling and are not presented as empirically guaranteed."
        }
