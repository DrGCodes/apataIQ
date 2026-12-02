"""
Construction Scheduling & Earned Value Management Engine
Augustus Frimpong Residential Development — Greater Accra, Ghana

6-Month Programme: November 30, 2026 to May 30, 2027
Includes:
- Critical path analysis and task dependencies
- Provisional and contractual milestone tracking
- Weather & holiday allowances (Christmas shutdown, Independence Day, Easter, rainy season onset)
- Concrete curing schedules (21-28 day cycle for suspended slab props)
- Financial delay impact calculation (prelims burn rate + interest carrying cost)
- Earned Value Management (PV, EV, AC, CPI, SPI, EAC)
"""

from typing import Dict, Any, List, Optional
from datetime import datetime, date, timedelta
from pydantic import BaseModel


class ScheduleTask(BaseModel):
    task_id: str
    wbs_code: str
    task_name: str
    trade: str
    contractor: str
    start_date: str
    end_date: str
    duration_days: int
    progress_pct: float
    is_critical_path: bool
    dependencies: List[str]
    planned_value_ghs: float
    earned_value_ghs: float
    actual_cost_ghs: float
    inspection_checkpoint: str
    milestone_tag: Optional[str] = None


class SchedulingEngine:
    def __init__(
        self,
        exchange_rate: float = 16.0,
        annual_interest_rate: float = 0.25,
        total_budget_ghs: float = 1_479_720.0,
        debt_financing_ratio: float = 0.65,
        prelims_budget_ghs: float = 65_000.0,
        programme_days: int = 180,
        project_name: str = "Augustus Frimpong Residential Development",
        db_engine: Optional[Any] = None,
        project_id: int = 1,
    ):
        if exchange_rate is None or exchange_rate <= 0:
            raise ValueError("exchange_rate must be positive.")
        self.exchange_rate = float(exchange_rate)
        self.annual_interest_rate = float(annual_interest_rate)
        self.total_budget_ghs = float(total_budget_ghs)
        self.debt_financing_ratio = float(debt_financing_ratio)
        self.prelims_budget_ghs = float(prelims_budget_ghs)
        self.programme_days = max(1, int(programme_days))
        self.project_name = project_name
        self.db_engine = db_engine
        self.project_id = project_id

    @staticmethod
    def default_seed_tasks() -> List[ScheduleTask]:
        """Illustrative 6-month WBS task fixtures for initial demo seeding."""
        return [
            # Phase 1: Mobilization & Earthworks
            ScheduleTask(
                task_id="TSK-01",
                wbs_code="1.1",
                task_name="Site Clearing, Hoarding & Mobilization",
                trade="General Civil",
                contractor="Heavy Equipment Contractors Ltd",
                start_date="2026-11-30",
                end_date="2026-12-07",
                duration_days=8,
                progress_pct=100.0,
                is_critical_path=True,
                dependencies=[],
                planned_value_ghs=65000.0,
                earned_value_ghs=65000.0,
                actual_cost_ghs=62000.0,
                inspection_checkpoint="Site establishment sign-off by Resident QS",
                milestone_tag="Site clearing and mobilization (Nov 30, 2026)"
            ),
            ScheduleTask(
                task_id="TSK-02",
                wbs_code="1.2",
                task_name="Architectural Setting Out & Benchmark Verification",
                trade="Geomatics / Survey",
                contractor="Survey & Mapping Geomatics Ltd",
                start_date="2026-12-08",
                end_date="2026-12-11",
                duration_days=4,
                progress_pct=100.0,
                is_critical_path=True,
                dependencies=["TSK-01"],
                planned_value_ghs=15000.0,
                earned_value_ghs=15000.0,
                actual_cost_ghs=14500.0,
                inspection_checkpoint="Municipal boundary and profile board verification",
                milestone_tag=None
            ),
            ScheduleTask(
                task_id="TSK-03",
                wbs_code="1.3",
                task_name="Foundation Trench & Pad Excavation",
                trade="Earthworks",
                contractor="Local Earthworks Union",
                start_date="2026-12-12",
                end_date="2026-12-17",
                duration_days=6,
                progress_pct=100.0,
                is_critical_path=True,
                dependencies=["TSK-02"],
                planned_value_ghs=18000.0,
                earned_value_ghs=18000.0,
                actual_cost_ghs=17200.0,
                inspection_checkpoint="Foundation formation level soil inspection",
                milestone_tag=None
            ),

            # Phase 2: Substructure to Slab
            ScheduleTask(
                task_id="TSK-04",
                wbs_code="2.1",
                task_name="Concrete Blinding, Pad Footings & Ground Beams Reinforcement",
                trade="Reinforced Concrete",
                contractor="Master Concrete & Steel Artisans",
                start_date="2026-12-18",
                end_date="2026-12-23",
                duration_days=6,
                progress_pct=100.0,
                is_critical_path=True,
                dependencies=["TSK-03"],
                planned_value_ghs=95000.0,
                earned_value_ghs=95000.0,
                actual_cost_ghs=92000.0,
                inspection_checkpoint="Structural Engineer rebar and cover check before pour",
                milestone_tag="Foundation completion (Dec 24, 2026)"
            ),
            ScheduleTask(
                task_id="TSK-05",
                wbs_code="2.2",
                task_name="Christmas Holiday Site Shutdown & Security Watch",
                trade="Site Management",
                contractor="Internal PM & Security",
                start_date="2026-12-24",
                end_date="2027-01-03",
                duration_days=11,
                progress_pct=100.0,
                is_critical_path=False,
                dependencies=["TSK-04"],
                planned_value_ghs=8000.0,
                earned_value_ghs=8000.0,
                actual_cost_ghs=7800.0,
                inspection_checkpoint="Holiday site safety & curing water check",
                milestone_tag=None
            ),
            ScheduleTask(
                task_id="TSK-06",
                wbs_code="2.3",
                task_name="Foundation Blockwork, Hardcore Filling & Ground Floor Slab Pour",
                trade="Concrete & Masonry",
                contractor="Master Concrete & Steel Artisans",
                start_date="2027-01-04",
                end_date="2027-01-14",
                duration_days=11,
                progress_pct=95.0,
                is_critical_path=True,
                dependencies=["TSK-05"],
                planned_value_ghs=115000.0,
                earned_value_ghs=109250.0,
                actual_cost_ghs=105000.0,
                inspection_checkpoint="DPM integrity & mesh BRC placement inspection",
                milestone_tag=None
            ),

            # Phase 3: Ground Floor Superstructure & Suspended Slab
            ScheduleTask(
                task_id="TSK-07",
                wbs_code="3.1",
                task_name="Ground Floor Columns & 150mm Sandcrete Blockwork to Lintel",
                trade="Masonry & Concrete",
                contractor="Accra Masonry Guild",
                start_date="2027-01-15",
                end_date="2027-01-23",
                duration_days=9,
                progress_pct=80.0,
                is_critical_path=True,
                dependencies=["TSK-06"],
                planned_value_ghs=135000.0,
                earned_value_ghs=108000.0,
                actual_cost_ghs=102000.0,
                inspection_checkpoint="Wall verticality and column starter rebar inspection",
                milestone_tag=None
            ),
            ScheduleTask(
                task_id="TSK-08",
                wbs_code="3.2",
                task_name="Suspended Slab Formwork, High Tensile Rebar & Grade C25 Concrete Pour",
                trade="Structural Concrete",
                contractor="Eco Ready-Mix & B5 Plus Specialists",
                start_date="2027-01-24",
                end_date="2027-01-31",
                duration_days=8,
                progress_pct=50.0,
                is_critical_path=True,
                dependencies=["TSK-07"],
                planned_value_ghs=210000.0,
                earned_value_ghs=105000.0,
                actual_cost_ghs=98000.0,
                inspection_checkpoint="Pre-pour structural inspection (Slab Y12 top/bottom steel)",
                milestone_tag="Suspended slab completion (Jan 31, 2027)"
            ),

            # Phase 4: Upper Floor Structure
            ScheduleTask(
                task_id="TSK-09",
                wbs_code="4.1",
                task_name="First Floor Columns, Walls, Staircase & Roof Ringbeam",
                trade="Structural Concrete & Masonry",
                contractor="Accra Masonry Guild",
                start_date="2027-02-01",
                end_date="2027-02-21",
                duration_days=21,
                progress_pct=0.0,
                is_critical_path=True,
                dependencies=["TSK-08"],
                planned_value_ghs=195000.0,
                earned_value_ghs=0.0,
                actual_cost_ghs=0.0,
                inspection_checkpoint="Continuous 21-day slab prop curing & roof ringbeam sign-off",
                milestone_tag="Upper-floor structure completion (Feb 21, 2027)"
            ),

            # Phase 5: Roofing & Waterproofing
            ScheduleTask(
                task_id="TSK-10",
                wbs_code="5.1",
                task_name="Pitched Steel Roof Trusses, Aluzinc Sheeting, Gutters & Rainwater Drainage",
                trade="Roofing Specialist",
                contractor="Domod Roofing Systems & Tema Fabricators",
                start_date="2027-02-22",
                end_date="2027-03-07",
                duration_days=14,
                progress_pct=0.0,
                is_critical_path=True,
                dependencies=["TSK-09"],
                planned_value_ghs=115000.0,
                earned_value_ghs=0.0,
                actual_cost_ghs=0.0,
                inspection_checkpoint="Water tightness, truss fishtail bolting and gutter fall inspection",
                milestone_tag="Roofing completion (Mar 7, 2027)"
            ),

            # Phase 6: First-Fix Services & Plastering
            ScheduleTask(
                task_id="TSK-11",
                wbs_code="6.1",
                task_name="Electrical & Plumbing First-Fix Conduits & Internal/External Plastering",
                trade="Plastering & MEP",
                contractor="Artisans Alliance & Electroland",
                start_date="2027-03-08",
                end_date="2027-03-31",
                duration_days=24,
                progress_pct=0.0,
                is_critical_path=True,
                dependencies=["TSK-10"],
                planned_value_ghs=165000.0,
                earned_value_ghs=0.0,
                actual_cost_ghs=0.0,
                inspection_checkpoint="Pipe pressure tests, electrical conduit continuity & plaster line check",
                milestone_tag="Plastering and first-fix services completion (Mar 31, 2027)"
            ),

            # Phase 7: Major Finishes & Tiling
            ScheduleTask(
                task_id="TSK-12",
                wbs_code="7.1",
                task_name="Porcelain Floor/Wall Tiling, Gypsum Ceilings, Aluminium Glazing & Doors",
                trade="Finishing Works",
                contractor="Ceramic World & Glass Masters",
                start_date="2027-04-01",
                end_date="2027-04-30",
                duration_days=30,
                progress_pct=0.0,
                is_critical_path=True,
                dependencies=["TSK-11"],
                planned_value_ghs=260000.0,
                earned_value_ghs=0.0,
                actual_cost_ghs=0.0,
                inspection_checkpoint="Tile level tolerances, ceiling alignment, window acoustic and water seal",
                milestone_tag="Major finishing works completion (Apr 30, 2027)"
            ),

            # Phase 8: Second-Fix MEP, Painting & External Works
            ScheduleTask(
                task_id="TSK-13",
                wbs_code="8.1",
                task_name="Cabinetry, Painting, Sanware, Paving, Septic Tank & Compound Drainage",
                trade="Multi-Trade Second Fix",
                contractor="Joint Finishing Contractors",
                start_date="2027-05-01",
                end_date="2027-05-23",
                duration_days=23,
                progress_pct=0.0,
                is_critical_path=True,
                dependencies=["TSK-12"],
                planned_value_ghs=205000.0,
                earned_value_ghs=0.0,
                actual_cost_ghs=0.0,
                inspection_checkpoint="Final electrical energization, plumbing drainage run & gate automation test",
                milestone_tag="Practical completion (May 23, 2027)"
            ),

            # Phase 9: Testing, Snagging & Handover
            ScheduleTask(
                task_id="TSK-14",
                wbs_code="9.1",
                task_name="Snagging Rectification, Deep Cleaning, Final Inspection & Handover",
                trade="Project Management",
                contractor="Resident QS & PM Team",
                start_date="2027-05-24",
                end_date="2027-05-30",
                duration_days=7,
                progress_pct=0.0,
                is_critical_path=True,
                dependencies=["TSK-13"],
                planned_value_ghs=22000.0,
                earned_value_ghs=0.0,
                actual_cost_ghs=0.0,
                inspection_checkpoint="Client handover certificate and defect liability warranty issuance",
                milestone_tag="Final inspection and handover (May 30, 2027)"
            )
        ]

    @staticmethod
    def default_seed_milestones() -> List[Dict[str, Any]]:
        """Illustrative milestone fixtures for initial demo seeding."""
        return [
            {"date": "2026-11-30", "title": "Site clearing and mobilization", "status": "COMPLETED", "critical": True},
            {"date": "2026-12-24", "title": "Foundation completion", "status": "COMPLETED", "critical": True},
            {"date": "2027-01-31", "title": "Suspended slab completion", "status": "ON_TRACK", "critical": True},
            {"date": "2027-02-21", "title": "Upper-floor structure completion", "status": "PLANNED", "critical": True},
            {"date": "2027-03-07", "title": "Roofing completion", "status": "PLANNED", "critical": True},
            {"date": "2027-03-31", "title": "Plastering and first-fix services completion", "status": "PLANNED", "critical": True},
            {"date": "2027-04-30", "title": "Major finishing works completion", "status": "PLANNED", "critical": True},
            {"date": "2027-05-23", "title": "Practical completion", "status": "PLANNED", "critical": True},
            {"date": "2027-05-30", "title": "Final inspection and handover", "status": "PLANNED", "critical": True},
        ]

    def _load_tasks_and_milestones(self):
        if self.db_engine is not None:
            raw_tasks = self.db_engine.list_schedule_tasks(self.project_id)
            tasks = [
                ScheduleTask(
                    task_id=r["task_id"],
                    wbs_code=r["wbs_code"],
                    task_name=r["task_name"],
                    trade=r.get("trade") or "General",
                    contractor=r["assigned_contractor"],
                    start_date=r["start_date"],
                    end_date=r["end_date"],
                    duration_days=int(r["duration_days"]),
                    progress_pct=float(r.get("progress_pct") or 0.0),
                    is_critical_path=bool(r.get("is_critical_path", False)),
                    dependencies=r.get("dependencies") or [],
                    planned_value_ghs=float(r["budget_ghs"]),
                    earned_value_ghs=float(r.get("earned_value_ghs") or 0.0),
                    actual_cost_ghs=float(r.get("actual_cost_ghs") or 0.0),
                    inspection_checkpoint=r.get("inspection_checkpoint") or "",
                    milestone_tag=r.get("milestone_tag"),
                )
                for r in raw_tasks
            ]
            milestones = self.db_engine.list_schedule_milestones(self.project_id)
            return tasks, milestones
        return self.default_seed_tasks(), self.default_seed_milestones()

    def update_task(self, task_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and persist an update to a project schedule task."""
        if self.db_engine is None:
            raise RuntimeError("DatabaseEngine is required to persist schedule updates.")
        if "progress_pct" in updates and updates["progress_pct"] is not None:
            p = float(updates["progress_pct"])
            if not (0.0 <= p <= 100.0):
                raise ValueError("progress_pct must be between 0.0 and 100.0.")
        if "actual_cost_ghs" in updates and updates["actual_cost_ghs"] is not None:
            if float(updates["actual_cost_ghs"]) < 0.0:
                raise ValueError("actual_cost_ghs cannot be negative.")
        if "planned_value_ghs" in updates and updates["planned_value_ghs"] is not None:
            if float(updates["planned_value_ghs"]) < 0.0:
                raise ValueError("planned_value_ghs cannot be negative.")
        return self.db_engine.update_schedule_task(self.project_id, task_id, updates)

    def get_full_schedule(self) -> Dict[str, Any]:
        """Load persisted WBS schedule and calculate EVM and delay-cost metrics."""
        tasks, milestones = self._load_tasks_and_milestones()

        total_pv = sum(t.planned_value_ghs for t in tasks)
        total_ev = sum(t.earned_value_ghs for t in tasks)
        total_ac = sum(t.actual_cost_ghs for t in tasks)

        cpi = total_ev / total_ac if total_ac > 0 else 1.0
        spi = total_ev / total_pv if total_pv > 0 else 1.0
        eac_ghs = total_pv / cpi if cpi > 0 else total_pv
        cost_variance_ghs = total_ev - total_ac
        schedule_variance_ghs = total_ev - total_pv

        if tasks:
            prog_start = min(t.start_date for t in tasks)
            prog_end = max(t.end_date for t in tasks)
            try:
                s_dt = datetime.strptime(prog_start, "%Y-%m-%d").date()
                e_dt = datetime.strptime(prog_end, "%Y-%m-%d").date()
                prog_days = max(1, (e_dt - s_dt).days + 1)
            except Exception:
                prog_days = self.programme_days
        else:
            prog_start = None
            prog_end = None
            prog_days = 0

        daily_prelims_burn_ghs = self.prelims_budget_ghs / max(1, prog_days or self.programme_days)
        daily_interest_carrying_ghs = (
            self.total_budget_ghs * self.debt_financing_ratio * self.annual_interest_rate
        ) / 365.0
        daily_total_delay_cost_ghs = daily_prelims_burn_ghs + daily_interest_carrying_ghs

        return {
            "project_name": self.project_name,
            "programme_start": prog_start,
            "programme_completion": prog_end,
            "programme_duration_days": prog_days,
            "tasks": [t.model_dump() for t in tasks],
            "milestones": milestones,
            "evm": {
                "planned_value_ghs": round(total_pv, 2),
                "planned_value_usd": round(total_pv / self.exchange_rate, 2),
                "earned_value_ghs": round(total_ev, 2),
                "earned_value_usd": round(total_ev / self.exchange_rate, 2),
                "actual_cost_ghs": round(total_ac, 2),
                "actual_cost_usd": round(total_ac / self.exchange_rate, 2),
                "cost_performance_index": round(cpi, 3),
                "schedule_performance_index": round(spi, 3),
                "cost_variance_ghs": round(cost_variance_ghs, 2),
                "schedule_variance_ghs": round(schedule_variance_ghs, 2),
                "estimate_at_completion_ghs": round(eac_ghs, 2),
                "estimate_at_completion_usd": round(eac_ghs / self.exchange_rate, 2),
                "overall_completion_pct": round((total_ev / total_pv) * 100, 1) if total_pv > 0 else 0.0,
            },
            "delay_cost_impact": {
                "daily_prelims_burn_ghs": round(daily_prelims_burn_ghs, 2),
                "daily_interest_cost_ghs": round(daily_interest_carrying_ghs, 2),
                "daily_total_delay_cost_ghs": round(daily_total_delay_cost_ghs, 2),
                "daily_total_delay_cost_usd": round(daily_total_delay_cost_ghs / self.exchange_rate, 2),
                "cost_of_14_day_delay_ghs": round(daily_total_delay_cost_ghs * 14, 2),
                "cost_of_30_day_delay_ghs": round(daily_total_delay_cost_ghs * 30, 2),
                "cost_of_60_day_delay_ghs": round(daily_total_delay_cost_ghs * 60, 2),
                "assumptions_note": (
                    f"Prelims burn = GHS {self.prelims_budget_ghs:,.0f} / {max(1, prog_days or self.programme_days)} days; "
                    f"carrying cost = {self.debt_financing_ratio*100:.0f}% debt ratio at {self.annual_interest_rate*100:.1f}% p.a. over 365 days."
                ),
            },
        }
