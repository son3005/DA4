"""
Journal Benchmark Suite for All 3 Optimization Extensions (DLU Journal Paper)
===========================================================================
1. RC-MC-CPM vs Unconstrained MC-CPM & CVaR_80 Tail-Risk Optimization (S/M/L/XL)
2. Rolling-Horizon + Warm-Start CP-SAT vs Cold-Start under t_now Disruptions
3. AI-Guided LNS + CP-SAT vs Monolithic CP-SAT on >500-task Multi-Project Pool
"""
from __future__ import annotations

import json
import os
import sys
import time
from typing import Any, Dict, List, Tuple

import numpy as np

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from ai_pipeline.models.baselines.optimization_baselines import PriorityRuleSolver
from ai_pipeline.models.config import PipelineConfig
from ai_pipeline.models.cpsat_pareto_solver import CPSATParetoSolver
from ai_pipeline.models.lns_cpsat_solver import LNSCPSATSolver
from ai_pipeline.models.monte_carlo_cpm import MonteCarloCPMEngine, compute_cvar
from ai_pipeline.models.rolling_horizon_solver import RollingHorizonCPSATSolver
from ai_pipeline.models.utils.calendar_engine import WorkingCalendarEngine
from ai_pipeline.models.utils.data_loader import load_project_data

DATA_DIR = os.path.join(ROOT, "ai_pipeline", "data", "processed_v5")
OUT_DIR = os.path.join(ROOT, "analysis", "out", "journal_benchmarks")
os.makedirs(OUT_DIR, exist_ok=True)

PROJECTS = {
    "S": "C2018-06",
    "M": "C2011-07",
    "L": "C2025-10",
    "XL": "C2012-14",
}


def load_project_structures(p_dir: str):
    """Load project CSVs into solver-ready structures (matching pipeline_runner.py)."""
    tasks_df, logic_df, res_df, task_res_df, _info, _ptype, weekly_sched, holidays = load_project_data(p_dir)
    cal = WorkingCalendarEngine(weekly_schedule=weekly_sched, holidays_list=holidays)
    tasks = tasks_df.to_dict(orient="records")
    for t in tasks:
        t["id"] = str(t.get("task_id", t.get("id", "")))
        try:
            dur_h = float(t.get("duration_hours", 0.0) or 0.0)
        except (TypeError, ValueError):
            dur_h = 0.0
        if dur_h <= 0:
            try:
                dur_h = float(t.get("planned_duration", 8.0) or 8.0)
            except (TypeError, ValueError):
                dur_h = 8.0
        t["duration"] = dur_h
        t["planned_duration"] = dur_h
        t["duration_hours"] = dur_h

    deps = []
    for _, row in logic_df.iterrows():
        deps.append((
            str(row["predecessor_id"]),
            str(row["successor_id"]),
            {"lag_hours": float(row.get("lag_hours", 0.0)), "dependency_type": str(row.get("dependency_type", "FS"))},
        ))

    res_caps, res_dict = {}, {}
    for _, r in res_df.iterrows():
        r_id = str(r.get("resource_id", r.get("ID", ""))).strip()
        cap = float(r.get("capacity", r.get("max_availability", 1.0)) or 1.0)
        res_caps[r_id] = cap
        rd = r.to_dict()
        rd["ID"] = r_id
        rd["name"] = str(r.get("resource_name", r.get("name", r_id))).strip()
        rd["unit_cost"] = float(r.get("unit_cost", r.get("cost_unit", 0.0)) or 0.0)
        rd["max_availability"] = cap
        rd["type"] = "Human" if float(r.get("is_human", 1.0)) > 0.5 else "Machine"
        rd["overtime_multi"] = float(r.get("ot_multi", r.get("overtime_multi", 1.5)))
        rd["max_overtime_per_day"] = float(r.get("max_ot_day", r.get("max_overtime_per_day", 4.0 if rd["type"] == "Human" else 16.0)))
        res_dict[r_id] = rd

    task_reqs, task_rates = {}, {}
    for _, tr in task_res_df.iterrows():
        tid, rid = str(tr["task_id"]), str(tr["resource_id"])
        qty = float(tr.get("request_quantity", 1.0))
        task_reqs[(tid, rid)] = qty
        task_rates[tid] = task_rates.get(tid, 0.0) + qty * float(res_dict.get(rid, {}).get("unit_cost", 0.0))

    return tasks, deps, res_caps, task_reqs, task_rates, res_dict, cal


def build_synthetic_ai_preds(tasks: List[Dict[str, Any]]) -> Dict[str, Dict[str, float]]:
    """Construct task-level uncertainty inputs from project task attributes (PERT std / duration)."""
    preds: Dict[str, Dict[str, float]] = {}
    for t in tasks:
        tid = str(t.get("id", t.get("task_id", "")))
        dur = float(t.get("duration_hours", t.get("duration", 8.0)) or 8.0)
        p_std = float(t.get("pert_std", 0.15 * dur) or 0.15 * dur)
        preds[tid] = {
            "duration_factor": 1.0,
            "expected_delay": round(0.10 * dur, 3),
            "uncertainty_sigma": round(max(0.5, p_std), 3),
        }
    return preds


def run_benchmark_1_and_2() -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    rc_mc_rows = []
    rh_rows = []

    for bucket, pid in PROJECTS.items():
        p_dir = os.path.join(DATA_DIR, pid)
        tasks, deps, res_caps, task_reqs, task_rates, res_dict, cal = load_project_structures(p_dir)
        ai_preds = build_synthetic_ai_preds(tasks)

        # --- 1. Unconstrained MC-CPM vs RC-MC-CPM ---
        mc_eng = MonteCarloCPMEngine(tasks, deps, calendar_engine=cal, sigma_is_hours=True)
        np.random.seed(42)
        t0 = time.time()
        res_mc = mc_eng.run_simulation(num_iterations=300, ai_preds=ai_preds)
        mc_time = time.time() - t0

        t0 = time.time()
        res_rcmc = mc_eng.run_resource_constrained_simulation(
            num_iterations=300,
            ai_preds=ai_preds,
            resource_capacities=res_caps,
            task_resource_requirements=task_reqs,
            seed=42,
            n_representative_scenarios=20,
        )
        rcmc_time = time.time() - t0

        # Baseline CP-SAT (Deterministic) & CVaR_80-aware CP-SAT
        cfg = PipelineConfig.default().solver
        cfg.solver_time_limit = 8.0
        solver_std = CPSATParetoSolver(
            tasks=tasks, dependencies=deps,
            resource_capacities=res_caps, task_resource_requirements=task_reqs,
            criticality_index=res_rcmc["criticality_index"],
            ai_task_preds=ai_preds, task_labor_rates=task_rates, resources_dict=res_dict,
            calendar_engine=cal, config=cfg,
            mc_scenario_durations=res_rcmc["representative_scenarios"],
        )
        sol_base = solver_std._run_ai_guided_scenario(
            {"name": "Baseline", "allowed_crash_set": set(), "penalty_per_day": 500.0, "bonus_per_day": 0.0, "deadline_hours": 0.0},
            time_limit_sec=6.0,
        )
        base_mk = float(sol_base["makespan_hours"]) if sol_base else 0.0

        # Compare Standard Crashing vs CVaR_80 Crashing
        all_tids = {str(t.get("id", t.get("task_id", ""))) for t in tasks}
        sol_nom = solver_std._run_ai_guided_scenario(
            {"name": "Nominal-Opt", "allowed_crash_set": all_tids, "penalty_per_day": 500.0, "bonus_per_day": 100.0, "deadline_hours": base_mk, "cvar_weight": 0.0},
            time_limit_sec=6.0,
        )
        sol_cvar = solver_std._run_ai_guided_scenario(
            {"name": "CVaR80-Opt", "allowed_crash_set": all_tids, "penalty_per_day": 500.0, "bonus_per_day": 100.0, "deadline_hours": base_mk, "cvar_weight": 0.5},
            time_limit_sec=6.0,
        )

        rc_mc_rows.append({
            "bucket": bucket,
            "project_id": pid,
            "n_tasks": len(tasks),
            "cpsat_baseline_mk_h": round(base_mk, 2),
            "mc_cpm_p50_h": round(res_mc["p50"], 2),
            "mc_cpm_p80_h": round(res_mc["p80"], 2),
            "mc_cpm_cvar80_h": round(res_mc["cvar_80"], 2),
            "rc_mc_p50_h": round(res_rcmc["p50"], 2),
            "rc_mc_p80_h": round(res_rcmc["p80"], 2),
            "rc_mc_cvar80_h": round(res_rcmc["cvar_80"], 2),
            "mc_time_s": round(mc_time, 3),
            "rc_mc_time_s": round(rcmc_time, 3),
            "nominal_opt_mk_h": round(float(sol_nom["makespan_hours"]), 2) if sol_nom else None,
            "nominal_opt_cost": round(float(sol_nom["total_cost"]), 2) if sol_nom else None,
            "cvar80_opt_mk_h": round(float(sol_cvar["makespan_hours"]), 2) if sol_cvar else None,
            "cvar80_opt_cost": round(float(sol_cvar["total_cost"]), 2) if sol_cvar else None,
        })
        print(f"[RC-MC] {bucket} ({pid}, n={len(tasks)}): CP-SAT Base={base_mk:.1f}h | MC-P80={res_mc['p80']:.1f}h | RC-MC-P80={res_rcmc['p80']:.1f}h | RC-CVaR80={res_rcmc['cvar_80']:.1f}h")

        # --- 2. Rolling-Horizon + Warm-Start CP-SAT ---
        sched_raw = (sol_base.get("tasks_schedule") or sol_base.get("schedule")) if sol_base else None
        if isinstance(sched_raw, dict) and sched_raw:
            prev_sched = {}
            for tid, item in sched_raw.items():
                prev_sched[str(tid)] = {
                    "start_h": item.get("start_hours", item.get("start_hour", item.get("start_h", 0))),
                    "end_h": item.get("finish_hours", item.get("end_hour", item.get("end_h", 1))),
                    "mode": item.get("mode_idx", item.get("mode", 0)),
                }
            t_now = round(0.35 * base_mk)
            # Shock: 2 active/upcoming tasks +40% duration, 1 resource -25% capacity
            upcoming = [tid for tid, s in prev_sched.items() if s["end_h"] > t_now]
            shock_durs = {}
            for tid in upcoming[:2]:
                dur_old = max(1, prev_sched[tid]["end_h"] - prev_sched[tid]["start_h"])
                shock_durs[tid] = round(dur_old * 1.4)
            shock_res = {}
            if res_caps:
                first_r = next(iter(res_caps.keys()))
                shock_res[first_r] = max(1.0, round(res_caps[first_r] * 0.75))

            rh_solver = RollingHorizonCPSATSolver(
                tasks=tasks, dependencies=deps,
                resource_capacities=res_caps, task_resource_requirements=task_reqs,
                criticality_index=res_rcmc["criticality_index"],
                ai_task_preds=ai_preds, task_labor_rates=task_rates, resources_dict=res_dict, calendar_engine=cal,
            )
            res_cold = rh_solver.reschedule(
                prev_schedule=prev_sched, t_now=t_now,
                disrupted_durations=shock_durs, disrupted_resources=shock_res,
                target_deadline_hours=base_mk, deviation_weight=0.0,
                use_warm_start=False, time_limit_sec=6.0,
            )
            res_warm = rh_solver.reschedule(
                prev_schedule=prev_sched, t_now=t_now,
                disrupted_durations=shock_durs, disrupted_resources=shock_res,
                target_deadline_hours=base_mk, deviation_weight=5.0,
                use_warm_start=True, time_limit_sec=6.0,
            )
            rh_rows.append({
                "bucket": bucket,
                "project_id": pid,
                "t_now_h": t_now,
                "cold_mk_h": res_cold.get("makespan_hours"),
                "cold_cost": res_cold.get("total_cost"),
                "cold_dev_h": res_cold.get("schedule_deviation_hours"),
                "cold_time_s": res_cold.get("solve_time_sec"),
                "warm_mk_h": res_warm.get("makespan_hours"),
                "warm_cost": res_warm.get("total_cost"),
                "warm_dev_h": res_warm.get("schedule_deviation_hours"),
                "warm_time_s": res_warm.get("solve_time_sec"),
            })
            print(f"[RH-WS] {bucket} ({pid}): Cold(mk={res_cold.get('makespan_hours')}h, dev={res_cold.get('schedule_deviation_hours')}h, t={res_cold.get('solve_time_sec')}s) vs Warm+Stab(mk={res_warm.get('makespan_hours')}h, dev={res_warm.get('schedule_deviation_hours')}h, t={res_warm.get('solve_time_sec')}s)")

    return rc_mc_rows, rh_rows


def run_benchmark_3_lns() -> Dict[str, Any]:
    """Build >500-task multi-project shared-resource pool from processed_v5 and compare SGS vs Monolithic CP-SAT vs LNS+CP-SAT."""
    pool_pids = ["C2025-10", "C2011-07", "C2012-14", "C2018-06", "C2014-01", "C2015-01"]
    all_tasks: List[Dict[str, Any]] = []
    all_deps: List[Tuple[str, str, Dict[str, Any]]] = []
    shared_caps: Dict[str, float] = {"SHARED_CREW": 12.0, "SHARED_EQUIP": 6.0}
    shared_reqs: Dict[Tuple[str, str], float] = {}
    ai_preds: Dict[str, Dict[str, float]] = {}

    for p_idx, pid in enumerate(pool_pids):
        p_dir = os.path.join(DATA_DIR, pid)
        if not os.path.isdir(p_dir):
            continue
        p_tasks, p_deps, *_ = load_project_structures(p_dir)
        prefix = f"P{p_idx}_"
        for t in p_tasks:
            tid_orig = str(t.get("id", t.get("task_id", "")))
            tid_new = prefix + tid_orig
            t_copy = dict(t)
            t_copy["id"] = tid_new
            t_copy["task_id"] = tid_new
            all_tasks.append(t_copy)
            dur = float(t_copy.get("duration_hours", t_copy.get("duration", 8.0)) or 8.0)
            ai_preds[tid_new] = {"duration_factor": 1.0, "expected_delay": 0.1 * dur, "uncertainty_sigma": 0.15 * dur}
            # Assign shared resource demand deterministically
            shared_reqs[(tid_new, "SHARED_CREW")] = 2.0
            if hash(tid_new) % 3 == 0:
                shared_reqs[(tid_new, "SHARED_EQUIP")] = 1.0
        for u, v, attr in p_deps:
            all_deps.append((prefix + str(u), prefix + str(v), dict(attr or {})))

    # Duplicate with disjoint precedence chains until >= 560 tasks
    copy_round = 1
    orig_tasks_snapshot = list(all_tasks)
    orig_deps_snapshot = list(all_deps)
    while len(all_tasks) < 560:
        tag = f"X{copy_round}_"
        for t in orig_tasks_snapshot:
            tid_new = tag + t["id"]
            tc = dict(t)
            tc["id"] = tid_new
            tc["task_id"] = tid_new
            all_tasks.append(tc)
            ai_preds[tid_new] = dict(ai_preds[t["id"]])
            shared_reqs[(tid_new, "SHARED_CREW")] = 2.0
            if hash(tid_new) % 3 == 0:
                shared_reqs[(tid_new, "SHARED_EQUIP")] = 1.0
        for u, v, attr in orig_deps_snapshot:
            all_deps.append((tag + u, tag + v, dict(attr)))
        copy_round += 1

    print(f"\n[LNS-POOL] Multi-project shared-resource instance: {len(all_tasks)} tasks, {len(all_deps)} edges")
    cal = WorkingCalendarEngine()

    # 1. Serial SGS (MSLK)
    t0 = time.time()
    sgs = PriorityRuleSolver(all_tasks, all_deps, shared_caps, shared_reqs, calendar_engine=cal)
    res_sgs = sgs.solve(rule="MSLK")
    sgs_time = round(time.time() - t0, 3)

    # 2. LNS + CP-SAT (AI-guided, 20% neighborhood, 12s budget)
    ci_proxy = {t["id"]: 80.0 if (i % 4 == 0) else 20.0 for i, t in enumerate(all_tasks)}
    lns = LNSCPSATSolver(
        tasks=all_tasks, dependencies=all_deps,
        resource_capacities=shared_caps, task_resource_requirements=shared_reqs,
        criticality_index=ci_proxy, ai_task_preds=ai_preds, calendar_engine=cal,
    )
    res_lns_guided = lns.solve(total_time_limit_sec=8.0, destroy_ratio=0.20, step_time_limit_sec=1.5, max_iterations=5, guided=True)
    res_lns_rand = lns.solve(total_time_limit_sec=8.0, destroy_ratio=0.20, step_time_limit_sec=1.5, max_iterations=5, guided=False)

    # 3. Monolithic CP-SAT (8s budget)
    cfg = PipelineConfig.default().solver
    cfg.solver_time_limit = 8.0
    mono = CPSATParetoSolver(
        tasks=all_tasks, dependencies=all_deps,
        resource_capacities=shared_caps, task_resource_requirements=shared_reqs,
        criticality_index=ci_proxy, ai_task_preds=ai_preds, calendar_engine=cal, config=cfg,
    )
    t0 = time.time()
    all_tids = {t["id"] for t in all_tasks}
    sol_mono = mono._run_ai_guided_scenario(
        {"name": "Monolithic", "allowed_crash_set": all_tids, "penalty_per_day": 800.0, "bonus_per_day": 0.0, "deadline_hours": 0.0},
        time_limit_sec=8.0,
    )
    mono_time = round(time.time() - t0, 3)

    out = {
        "n_tasks": len(all_tasks),
        "n_edges": len(all_deps),
        "sgs_mslk": {"makespan_hours": round(float(res_sgs.get("makespan_hours", 0)), 2), "total_cost": round(float(res_sgs.get("total_cost", 0)), 2), "time_s": sgs_time},
        "monolithic_cpsat": {"feasible": sol_mono is not None, "makespan_hours": round(float(sol_mono["makespan_hours"]), 2) if sol_mono else None, "total_cost": round(float(sol_mono["total_cost"]), 2) if sol_mono else None, "time_s": mono_time},
        "lns_random_cpsat": {"makespan_hours": res_lns_rand["makespan_hours"], "total_cost": res_lns_rand["total_cost"], "objective": res_lns_rand["objective"], "time_s": res_lns_rand["solve_time_sec"], "iters": res_lns_rand["iterations_completed"]},
        "lns_guided_cpsat": {"makespan_hours": res_lns_guided["makespan_hours"], "total_cost": res_lns_guided["total_cost"], "objective": res_lns_guided["objective"], "time_s": res_lns_guided["solve_time_sec"], "iters": res_lns_guided["iterations_completed"], "history": res_lns_guided["history"]},
    }
    print(f"[LNS-POOL] SGS={out['sgs_mslk']} | Mono={out['monolithic_cpsat']} | LNS-Rand={out['lns_random_cpsat']} | LNS-Guided(mk={out['lns_guided_cpsat']['makespan_hours']}h, cost={out['lns_guided_cpsat']['total_cost']})")
    return out


def run_benchmark_4_dynamic() -> List[Dict[str, Any]]:
    """Closed-loop Event-Driven Rolling-Horizon benchmark over 3 sequential disruptions (S/M/L/XL)."""
    rows = []
    for bucket, pid in PROJECTS.items():
        p_dir = os.path.join(DATA_DIR, pid)
        tasks, deps, res_caps, task_reqs, task_rates, res_dict, cal = load_project_structures(p_dir)
        ai_preds = build_synthetic_ai_preds(tasks)

        cfg = PipelineConfig.default().solver
        cfg.solver_time_limit = 5.0
        solver_base = CPSATParetoSolver(
            tasks=tasks, dependencies=deps,
            resource_capacities=res_caps, task_resource_requirements=task_reqs,
            ai_task_preds=ai_preds, task_labor_rates=task_rates, resources_dict=res_dict,
            calendar_engine=cal, config=cfg,
        )
        sol_base = solver_base._run_ai_guided_scenario(
            {"name": "Baseline", "allowed_crash_set": set(), "penalty_per_day": 500.0, "bonus_per_day": 0.0, "deadline_hours": 0.0},
            time_limit_sec=5.0,
        )
        if not sol_base:
            continue
        base_mk = float(sol_base["makespan_hours"])
        sched_raw = sol_base.get("tasks_schedule") or {}
        init_sched = {
            str(tid): {
                "start_h": item.get("start_hours", 0),
                "end_h": item.get("finish_hours", 1),
                "mode": item.get("mode_idx", item.get("mode", 0)),
            }
            for tid, item in sched_raw.items()
        }

        # Build 3 sequential disruption events at 25%, 50%, 70% of baseline makespan
        t1, t2, t3 = round(0.25 * base_mk), round(0.50 * base_mk), round(0.70 * base_mk)
        tids_by_start = sorted(init_sched.keys(), key=lambda k: init_sched[k]["start_h"])
        def pick_active(t_pt, count):
            cands = [k for k in tids_by_start if init_sched[k]["end_h"] > t_pt]
            return cands[:count]

        e1_durs = {k: round(max(1, init_sched[k]["end_h"] - init_sched[k]["start_h"]) * 1.4) for k in pick_active(t1, 2)}
        e2_durs = {k: round(max(1, init_sched[k]["end_h"] - init_sched[k]["start_h"]) * 1.35) for k in pick_active(t2, 1)}
        e2_res = {}
        if res_caps:
            r0 = next(iter(res_caps.keys()))
            e2_res[r0] = max(1.0, round(res_caps[r0] * 0.75))
        e3_durs = {k: round(max(1, init_sched[k]["end_h"] - init_sched[k]["start_h"]) * 1.5) for k in pick_active(t3, 1)}

        events = [
            {"name": "E1_shock_25pct", "t_now": t1, "disrupted_durations": e1_durs},
            {"name": "E2_res_drop_50pct", "t_now": t2, "disrupted_durations": e2_durs, "disrupted_resources": e2_res},
            {"name": "E3_late_shock_70pct", "t_now": t3, "disrupted_durations": e3_durs},
        ]

        rh = RollingHorizonCPSATSolver(
            tasks=tasks, dependencies=deps,
            resource_capacities=res_caps, task_resource_requirements=task_reqs,
            ai_task_preds=ai_preds, task_labor_rates=task_rates, resources_dict=res_dict,
            calendar_engine=cal,
        )
        r_rs = rh.simulate_dynamic_execution(init_sched, events, target_deadline_hours=base_mk, policy="right_shift")
        r_cs = rh.simulate_dynamic_execution(init_sched, events, target_deadline_hours=base_mk, policy="cold_start", time_limit_per_event=3.0)
        r_rh = rh.simulate_dynamic_execution(init_sched, events, target_deadline_hours=base_mk, policy="rolling_horizon", deviation_weight=5.0, time_limit_per_event=3.0)

        rows.append({
            "bucket": bucket, "project_id": pid, "baseline_mk_h": base_mk,
            "right_shift": {"final_mk_h": r_rs["final_makespan_hours"], "tardiness_h": r_rs["tardiness_hours"], "cum_dev_h": r_rs["cumulative_deviation_hours"], "time_s": r_rs["total_solve_time_sec"]},
            "cold_start": {"final_mk_h": r_cs["final_makespan_hours"], "tardiness_h": r_cs["tardiness_hours"], "cum_dev_h": r_cs["cumulative_deviation_hours"], "time_s": r_cs["total_solve_time_sec"]},
            "rolling_horizon": {"final_mk_h": r_rh["final_makespan_hours"], "tardiness_h": r_rh["tardiness_hours"], "cum_dev_h": r_rh["cumulative_deviation_hours"], "time_s": r_rh["total_solve_time_sec"]},
        })
        print(f"[DYN-3EV] {bucket} ({pid}): RS(mk={r_rs['final_makespan_hours']}h, tard={r_rs['tardiness_hours']}h, dev={r_rs['cumulative_deviation_hours']}h) | "
              f"Cold(mk={r_cs['final_makespan_hours']}h, dev={r_cs['cumulative_deviation_hours']}h, t={r_cs['total_solve_time_sec']}s) | "
              f"ED-RH(mk={r_rh['final_makespan_hours']}h, tard={r_rh['tardiness_hours']}h, dev={r_rh['cumulative_deviation_hours']}h, t={r_rh['total_solve_time_sec']}s)")
    return rows


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--lns-only", action="store_true", help="Re-run only LNS benchmark and update journal_benchmarks.json")
    ap.add_argument("--dynamic-only", action="store_true", help="Re-run only Event-Driven Dynamic benchmark and update journal_benchmarks.json")
    args = ap.parse_args()

    out_json = os.path.join(OUT_DIR, "journal_benchmarks.json")
    if (args.lns_only or args.dynamic_only) and os.path.exists(out_json):
        with open(out_json, "r", encoding="utf-8") as f:
            summary = json.load(f)
        if args.lns_only:
            summary["lns_large_scale"] = run_benchmark_3_lns()
        if args.dynamic_only:
            summary["event_driven_dynamic_3ev"] = run_benchmark_4_dynamic()
    else:
        rc_mc_rows, rh_rows = run_benchmark_1_and_2()
        lns_res = run_benchmark_3_lns()
        dyn_rows = run_benchmark_4_dynamic()
        summary = {
            "rc_mc_and_cvar80": rc_mc_rows,
            "rolling_horizon_warmstart": rh_rows,
            "lns_large_scale": lns_res,
            "event_driven_dynamic_3ev": dyn_rows,
        }

    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print(f"\nSaved all benchmark results to {out_json}")


if __name__ == "__main__":
    main()
