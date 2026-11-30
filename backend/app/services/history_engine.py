"""
Plan & BOQ Revision History Engine
ApataIQ — Intelligent Construction QS & Project Management

Maintains persistent audit trail of:
- Uploaded architectural and structural drawing revisions
- Extracted building parameters (GFA, Net Area, Wall Perimeters, Space Counts)
- Corresponding 20-column BOQ snapshots and section breakdowns (A through K)
- Side-by-side variance / delta comparison across revisions
- One-click restoration/activation of historical plan versions
"""

import os
import json
from typing import Dict, Any, List, Optional
from datetime import datetime
from pydantic import BaseModel, Field


class PlanBOQSnapshot(BaseModel):
    revision_id: str
    revision_tag: str              # e.g., "REV-01", "REV-02"
    plan_name: str                 # e.g., "Augustus_Architectural.pdf"
    file_type: str                 # "PDF", "PNG", etc.
    upload_timestamp: str
    author: str = "Chartered Quantity Surveyor"
    revision_notes: str
    
    # Architectural / Takeoff Metrics
    gross_floor_area_m2: float
    net_usable_floor_area_m2: float
    external_wall_length_m: float
    wall_thickness_mm: float
    detected_spaces_count: int
    scale_label: str = "1:100"
    
    # Reconciled BOQ Metrics
    essential_direct_cost_ghs: float
    essential_direct_cost_usd: float
    contingency_10pct_ghs: float
    contingency_10pct_usd: float
    grand_total_budget_ghs: float
    grand_total_budget_usd: float
    optional_upgrades_ghs: float
    exchange_rate: float
    cost_per_m2_ghs: float
    cost_per_m2_usd: float
    
    # Detailed Phase Subtotals (A through K)
    phase_subtotals_ghs: Dict[str, float]
    phase_subtotals_usd: Dict[str, float]
    
    # Snapshot of items (or summary)
    total_items_count: int
    is_active_baseline: bool = False


class RevisionComparison(BaseModel):
    rev_a_id: str
    rev_b_id: str
    gfa_diff_m2: float
    gfa_pct_change: float
    budget_diff_ghs: float
    budget_pct_change: float
    budget_diff_usd: float
    cost_per_m2_diff_ghs: float
    phase_variances_ghs: Dict[str, float]


class HistoryEngine:
    def __init__(self, data_file: str = "backend/data/plan_boq_history.json"):
        self.data_file = data_file
        self.snapshots: List[PlanBOQSnapshot] = []
        self._load_or_initialize()

    def _load_or_initialize(self):
        """Load persistent history from JSON or initialize with verified architectural baseline."""
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.snapshots = [PlanBOQSnapshot(**s) for s in data]
                    return
            except Exception as e:
                print(f"Error loading history file, re-initializing: {e}")

        # Seed initial historical revisions
        self.snapshots = [
            PlanBOQSnapshot(
                revision_id="REV-2023-09-01",
                revision_tag="REV-01",
                plan_name="Augustus_Architectural.pdf",
                file_type="PDF",
                upload_timestamp="2023-09-15 14:30",
                author="Lead Project Architect / QS",
                revision_notes="Initial approved architectural tender set (13 sheets, 1:100 scale). Baseline measured takeoff.",
                gross_floor_area_m2=245.8,
                net_usable_floor_area_m2=212.5,
                external_wall_length_m=52.0,
                wall_thickness_mm=150.0,
                detected_spaces_count=21,
                scale_label="1:100",
                essential_direct_cost_ghs=1529876.25,
                essential_direct_cost_usd=95617.27,
                contingency_10pct_ghs=152987.62,
                contingency_10pct_usd=9561.73,
                grand_total_budget_ghs=1682863.87,
                grand_total_budget_usd=105178.99,
                optional_upgrades_ghs=122500.0,
                exchange_rate=16.00,
                cost_per_m2_ghs=6846.48,
                cost_per_m2_usd=427.90,
                phase_subtotals_ghs={
                    "A. Preliminaries": 80000.0,
                    "B. Earthworks": 16224.25,
                    "C. Substructure": 125190.0,
                    "D. Superstructure": 257774.0,
                    "E. Roofing": 57570.0,
                    "F. Architectural Finishes": 275060.0,
                    "G. Doors and Windows": 108000.0,
                    "H. Mechanical and Electrical Services": 205000.0,
                    "I. Interior Fittings": 95000.0,
                    "J. External Works": 310058.0,
                    "K. Optional Enhancements": 122500.0
                },
                phase_subtotals_usd={
                    "A. Preliminaries": 5000.0,
                    "B. Earthworks": 1014.02,
                    "C. Substructure": 7824.38,
                    "D. Superstructure": 16110.88,
                    "E. Roofing": 3598.12,
                    "F. Architectural Finishes": 17191.25,
                    "G. Doors and Windows": 6750.0,
                    "H. Mechanical and Electrical Services": 12812.5,
                    "I. Interior Fittings": 5937.5,
                    "J. External Works": 19378.62,
                    "K. Optional Enhancements": 7656.25
                },
                total_items_count=35,
                is_active_baseline=True
            ),
            PlanBOQSnapshot(
                revision_id="REV-2023-10-18",
                revision_tag="REV-02",
                plan_name="Augustus_Structural.pdf",
                file_type="PDF",
                upload_timestamp="2023-10-18 10:15",
                author="Civil & Structural Engineer",
                revision_notes="Structural engineering set (12 sheets). Foundation pad and suspended slab reinforcement reconciliation.",
                gross_floor_area_m2=245.8,
                net_usable_floor_area_m2=212.5,
                external_wall_length_m=52.0,
                wall_thickness_mm=150.0,
                detected_spaces_count=21,
                scale_label="1:100",
                essential_direct_cost_ghs=1568400.0,
                essential_direct_cost_usd=98025.0,
                contingency_10pct_ghs=156840.0,
                contingency_10pct_usd=9802.5,
                grand_total_budget_ghs=1725240.0,
                grand_total_budget_usd=107827.5,
                optional_upgrades_ghs=122500.0,
                exchange_rate=16.00,
                cost_per_m2_ghs=7018.88,
                cost_per_m2_usd=438.68,
                phase_subtotals_ghs={
                    "A. Preliminaries": 80000.0,
                    "B. Earthworks": 18500.0,
                    "C. Substructure": 139500.0,
                    "D. Superstructure": 272800.0,
                    "E. Roofing": 57570.0,
                    "F. Architectural Finishes": 275060.0,
                    "G. Doors and Windows": 108000.0,
                    "H. Mechanical and Electrical Services": 205000.0,
                    "I. Interior Fittings": 95000.0,
                    "J. External Works": 316970.0,
                    "K. Optional Enhancements": 122500.0
                },
                phase_subtotals_usd={
                    "A. Preliminaries": 5000.0,
                    "B. Earthworks": 1156.25,
                    "C. Substructure": 8718.75,
                    "D. Superstructure": 17050.0,
                    "E. Roofing": 3598.12,
                    "F. Architectural Finishes": 17191.25,
                    "G. Doors and Windows": 6750.0,
                    "H. Mechanical and Electrical Services": 12812.5,
                    "I. Interior Fittings": 5937.5,
                    "J. External Works": 19810.62,
                    "K. Optional Enhancements": 7656.25
                },
                total_items_count=35,
                is_active_baseline=False
            )
        ]
        self._save()

    def _save(self):
        """Persist snapshots to JSON disk."""
        os.makedirs(os.path.dirname(self.data_file), exist_ok=True)
        with open(self.data_file, "w", encoding="utf-8") as f:
            json.dump([s.model_dump() for s in self.snapshots], f, indent=2)

    def list_snapshots(self) -> List[Dict[str, Any]]:
        """Return all historical revisions in chronological order."""
        return [s.model_dump() for s in self.snapshots]

    def get_snapshot(self, revision_id: str) -> Optional[PlanBOQSnapshot]:
        for s in self.snapshots:
            if s.revision_id == revision_id or s.revision_tag == revision_id:
                return s
        return None

    def record_snapshot(
        self,
        plan_name: str,
        gfa_m2: float,
        boq_data: Dict[str, Any],
        revision_tag: Optional[str] = None,
        notes: str = "New plan upload and takeoff sync"
    ) -> PlanBOQSnapshot:
        """Create a new historical snapshot of plan and its corresponding BOQ."""
        fx = boq_data.get("exchange_rate", 16.00)
        if fx <= 0:
            fx = 16.00

        now = datetime.now()
        rev_num = len(self.snapshots) + 1
        tag = revision_tag or f"REV-{rev_num:02d}"
        rev_id = f"REV-{now.strftime('%Y%m%d-%H%M%S')}"

        essential_ghs = boq_data.get("essential_total_ghs", 0.0)
        contingency_ghs = boq_data.get("contingency_10pct_ghs", essential_ghs * 0.10)
        grand_total_ghs = boq_data.get("grand_total_essential_ghs", essential_ghs + contingency_ghs)

        ext_wall = boq_data.get("external_wall_length_m", 52.0)
        spaces_count = len(boq_data.get("items", []))

        # Reset active status
        for s in self.snapshots:
            s.is_active_baseline = False

        snap = PlanBOQSnapshot(
            revision_id=rev_id,
            revision_tag=tag,
            plan_name=plan_name,
            file_type=os.path.splitext(plan_name)[1].replace(".", "").upper() or "PDF",
            upload_timestamp=now.strftime("%Y-%m-%d %H:%M"),
            author="Quantity Surveyor",
            revision_notes=notes,
            gross_floor_area_m2=round(gfa_m2, 2),
            net_usable_floor_area_m2=round(gfa_m2 * 0.865, 2),
            external_wall_length_m=round(ext_wall, 2),
            wall_thickness_mm=150.0,
            detected_spaces_count=spaces_count,
            scale_label="1:100",
            essential_direct_cost_ghs=round(essential_ghs, 2),
            essential_direct_cost_usd=round(essential_ghs / fx, 2),
            contingency_10pct_ghs=round(contingency_ghs, 2),
            contingency_10pct_usd=round(contingency_ghs / fx, 2),
            grand_total_budget_ghs=round(grand_total_ghs, 2),
            grand_total_budget_usd=round(grand_total_ghs / fx, 2),
            optional_upgrades_ghs=boq_data.get("optional_upgrades_total_ghs", 0.0),
            exchange_rate=fx,
            cost_per_m2_ghs=round(grand_total_ghs / gfa_m2, 2) if gfa_m2 > 0 else 0.0,
            cost_per_m2_usd=round((grand_total_ghs / fx) / gfa_m2, 2) if gfa_m2 > 0 else 0.0,
            phase_subtotals_ghs=boq_data.get("phase_subtotals_ghs", {}),
            phase_subtotals_usd=boq_data.get("phase_subtotals_usd", {}),
            total_items_count=len(boq_data.get("items", [])),
            is_active_baseline=True
        )

        self.snapshots.append(snap)
        self._save()
        return snap

    def set_active_baseline(self, revision_id: str) -> Optional[PlanBOQSnapshot]:
        """Activate a historical revision as the current project baseline."""
        target = None
        for s in self.snapshots:
            if s.revision_id == revision_id or s.revision_tag == revision_id:
                s.is_active_baseline = True
                target = s
            else:
                s.is_active_baseline = False
        if target:
            self._save()
        return target

    def compare_revisions(self, rev_a_id: str, rev_b_id: str) -> Dict[str, Any]:
        """Side-by-side variance analysis between any two plan revisions."""
        a = self.get_snapshot(rev_a_id)
        b = self.get_snapshot(rev_b_id)
        if not a or not b:
            raise ValueError(f"One or both revisions not found: {rev_a_id}, {rev_b_id}")

        gfa_diff = round(b.gross_floor_area_m2 - a.gross_floor_area_m2, 2)
        gfa_pct = round((gfa_diff / a.gross_floor_area_m2) * 100, 2) if a.gross_floor_area_m2 > 0 else 0.0

        budget_diff_ghs = round(b.grand_total_budget_ghs - a.grand_total_budget_ghs, 2)
        budget_pct = round((budget_diff_ghs / a.grand_total_budget_ghs) * 100, 2) if a.grand_total_budget_ghs > 0 else 0.0
        budget_diff_usd = round(b.grand_total_budget_usd - a.grand_total_budget_usd, 2)

        cost_m2_diff_ghs = round(b.cost_per_m2_ghs - a.cost_per_m2_ghs, 2)
        cost_m2_diff_usd = round(b.cost_per_m2_usd - a.cost_per_m2_usd, 2)

        # Compare phase by phase
        all_phases = sorted(list(set(list(a.phase_subtotals_ghs.keys()) + list(b.phase_subtotals_ghs.keys()))))
        phase_variances = []
        for ph in all_phases:
            cost_a = a.phase_subtotals_ghs.get(ph, 0.0)
            cost_b = b.phase_subtotals_ghs.get(ph, 0.0)
            diff = round(cost_b - cost_a, 2)
            pct = round((diff / cost_a) * 100, 1) if cost_a > 0 else 0.0
            phase_variances.append({
                "phase": ph,
                "cost_a_ghs": cost_a,
                "cost_b_ghs": cost_b,
                "diff_ghs": diff,
                "pct_change": pct
            })

        return {
            "rev_a": a.model_dump(),
            "rev_b": b.model_dump(),
            "comparison": {
                "gfa_diff_m2": gfa_diff,
                "gfa_pct_change": gfa_pct,
                "budget_diff_ghs": budget_diff_ghs,
                "budget_diff_usd": budget_diff_usd,
                "budget_pct_change": budget_pct,
                "cost_per_m2_diff_ghs": cost_m2_diff_ghs,
                "cost_per_m2_diff_usd": cost_m2_diff_usd,
                "phase_variances": phase_variances
            }
        }
