"""
Large Neighborhood Search (LNS) + CP-SAT Hybrid Solver (Direction 3)
====================================================================
Designed for large-scale (>500 tasks) and multi-project shared-resource RCPSP
instances where monolithic CP-SAT slows down. Uses HGT Criticality Index (CI_i),
expected delay, and task-resource contention to destroy 10%-30% bottleneck
neighborhoods and repairs them via warm-started OR-Tools CP-SAT subproblems.
"""
from __future__ import annotations

import random
import time
from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np

from ai_pipeline.models.baselines.optimization_baselines import PriorityRuleSolver
from ai_pipeline.models.solver.modes_builder import build_task_modes
from ai_pipeline.models.utils.calendar_engine import WorkingCalendarEngine

try:
    from ortools.sat.python import cp_model
    ORTOOLS_AVAILABLE = True
except ImportError:
    ORTOOLS_AVAILABLE = False


class LNSCPSATSolver:
    """AI-Guided Large Neighborhood Search + CP-SAT hybrid optimizer."""

    def __init__(
        self,
        tasks: List[Dict[str, Any]],
        dependencies: List[Tuple[Any, Any, Dict[str, Any]]],
        resource_capacities: Optional[Dict[str, float]] = None,
        task_resource_requirements: Optional[Dict[Tuple[str, str], float]] = None,
        criticality_index: Optional[Dict[str, float]] = None,
        ai_task_preds: Optional[Dict[str, Dict[str, float]]] = None,
        task_labor_rates: Optional[Dict[str, float]] = None,
        resources_dict: Optional[Dict[str, Dict[str, Any]]] = None,
        calendar_engine: Optional[WorkingCalendarEngine] = None,
    ):
        self.tasks = tasks
        self.dependencies = dependencies
        self.resource_capacities = dict(resource_capacities or {})
        self.task_resource_requirements = dict(task_resource_requirements or {})
        self.criticality_index = criticality_index or {}
        self.ai_task_preds = ai_task_preds or {}
        self.task_labor_rates = task_labor_rates or {}
        self.resources_dict = resources_dict or {}
        self.calendar_engine = calendar_engine or WorkingCalendarEngine()

    def _build_initial_schedule(
        self,
        task_modes: Dict[str, List[Dict[str, Any]]],
    ) -> Tuple[Dict[str, Dict[str, int]], int, float]:
        """Fast interval-jump Serial SGS (MSLK-like topological order) using integer mode-0 durations."""
        task_ids = list(task_modes.keys())
        preds: Dict[str, List[Tuple[str, int, str]]] = {tid: [] for tid in task_ids}
        in_deg: Dict[str, int] = {tid: 0 for tid in task_ids}
        for u, v, attr in self.dependencies:
            us, vs = str(u), str(v)
            if us in preds and vs in preds:
                lag = int(round(float((attr or {}).get("lag_hours", 0.0))))
                dep = str((attr or {}).get("dependency_type", "FS")).upper()
                preds[vs].append((us, lag, dep))
                if dep == "FS":
                    in_deg[vs] += 1

        # Kahn topological order
        q = [tid for tid in task_ids if in_deg[tid] == 0]
        topo: List[str] = []
        seen = set(q)
        succ_fs: Dict[str, List[str]] = {tid: [] for tid in task_ids}
        for vs, plist in preds.items():
            for us, _, dep in plist:
                if dep == "FS":
                    succ_fs[us].append(vs)
        idx = 0
        while idx < len(q):
            u = q[idx]
            idx += 1
            topo.append(u)
            for v in succ_fs[u]:
                in_deg[v] -= 1
                if in_deg[v] == 0 and v not in seen:
                    seen.add(v)
                    q.append(v)
        for tid in task_ids:
            if tid not in seen:
                topo.append(tid)

        res_caps = {str(r): int(round(c)) for r, c in self.resource_capacities.items() if int(round(c)) > 0}
        res_ivs: Dict[str, List[Tuple[int, int, int]]] = {r: [] for r in res_caps}
        cand_times_set: Set[int] = {0}
        sched: Dict[str, Dict[str, int]] = {}
        total_cost = 0.0

        for tid in topo:
            dur = max(1, int(task_modes[tid][0]["dur"]))
            total_cost += float(task_modes[tid][0]["cost"])
            es_prec = 0
            for p_id, lag, dep in preds[tid]:
                if p_id not in sched:
                    continue
                ps, pe = sched[p_id]["start_h"], sched[p_id]["end_h"]
                if dep == "SS":
                    v = ps + lag
                elif dep == "FF":
                    v = pe + lag - dur
                elif dep == "SF":
                    v = ps + lag - dur
                else:
                    v = pe + lag
                if v > es_prec:
                    es_prec = v

            t_reqs = [
                (r, min(cap, int(round(self.task_resource_requirements.get((tid, r), 0.0)))))
                for r, cap in res_caps.items()
                if self.task_resource_requirements.get((tid, r), 0.0) > 0
            ]
            if not t_reqs:
                chosen_s = es_prec
            else:
                cands = sorted(t for t in cand_times_set if t >= es_prec)
                if not cands or cands[0] > es_prec:
                    cands.insert(0, es_prec)
                chosen_s = cands[-1]
                for t0 in cands:
                    t1 = t0 + dur
                    ok = True
                    for r_id, req_q in t_reqs:
                        cap = res_caps[r_id]
                        pts = [t0] + [ivs for ivs, ive, _ in res_ivs[r_id] if t0 < ivs < t1]
                        for pt in pts:
                            used = sum(ivq for ivs, ive, ivq in res_ivs[r_id] if ivs <= pt < ive)
                            if used + req_q > cap:
                                ok = False
                                break
                        if not ok:
                            break
                    if ok:
                        chosen_s = t0
                        break

            chosen_e = chosen_s + dur
            sched[tid] = {"start_h": chosen_s, "end_h": chosen_e, "mode": 0}
            cand_times_set.add(chosen_e)
            for r_id, req_q in t_reqs:
                res_ivs[r_id].append((chosen_s, chosen_e, req_q))

        mk = max((v["end_h"] for v in sched.values()), default=0)
        return sched, mk, total_cost

    def _select_neighborhood(
        self,
        task_ids: List[str],
        k: int,
        iteration: int,
        rng: random.Random,
        guided: bool = True,
    ) -> Set[str]:
        """Select k bottleneck tasks for LNS destroy using HGT CI_i + delay + resource contention."""
        if k >= len(task_ids):
            return set(task_ids)

        if not guided or iteration % 4 == 3:
            # Periodic diversification: pick a random resource cluster or random subset
            if self.resource_capacities and rng.random() < 0.7:
                r_pick = rng.choice(list(self.resource_capacities.keys()))
                cluster = [tid for tid in task_ids if self.task_resource_requirements.get((tid, r_pick), 0.0) > 0]
                if len(cluster) >= max(5, k // 2):
                    chosen = set(rng.sample(cluster, min(k, len(cluster))))
                    while len(chosen) < k:
                        chosen.add(rng.choice(task_ids))
                    return chosen
            return set(rng.sample(task_ids, k))

        # AI-guided scoring
        scored: List[Tuple[float, str]] = []
        for tid in task_ids:
            ci = float(self.criticality_index.get(tid, 0.0)) / 100.0
            delay = float(self.ai_task_preds.get(tid, {}).get("expected_delay", 0.0))
            res_deg = sum(
                1.0 for r_id in self.resource_capacities
                if self.task_resource_requirements.get((tid, r_id), 0.0) > 0
            )
            score = 0.55 * ci + 0.30 * min(1.0, delay / 20.0) + 0.15 * min(1.0, res_deg / 3.0)
            score += rng.uniform(0.0, 0.25)
            scored.append((score, tid))
        scored.sort(reverse=True)
        return {tid for _, tid in scored[:k]}

    def solve(
        self,
        total_time_limit_sec: float = 20.0,
        destroy_ratio: float = 0.20,
        step_time_limit_sec: float = 2.5,
        max_iterations: int = 12,
        guided: bool = True,
        penalty_per_hour: float = 100.0,
        seed: int = 42,
        workers: int = 8,
    ) -> Dict[str, Any]:
        """Run LNS + CP-SAT destroy-and-repair iterations."""
        if not ORTOOLS_AVAILABLE:
            return {"feasible": False, "error": "OR-Tools not available"}

        t_start = time.time()
        rng = random.Random(seed)

        hpd = float(getattr(self.calendar_engine, "avg_hours_per_day", 8.0) or 8.0)
        dpw = float(getattr(self.calendar_engine, "working_days_per_week", 5.0) or 5.0)
        task_modes = build_task_modes(
            tasks=self.tasks,
            task_resource_requirements=self.task_resource_requirements,
            resources_dict=self.resources_dict,
            criticality_index=self.criticality_index,
            task_labor_rates=self.task_labor_rates,
            ai_attention_scores={},
            hours_per_day=hpd,
            days_per_week=dpw,
        )
        task_ids = list(task_modes.keys())
        n_tasks = len(task_ids)
        k = max(5, min(n_tasks, int(round(n_tasks * np.clip(destroy_ratio, 0.05, 0.5)))))

        incumbent_sched, inc_mk, inc_cost = self._build_initial_schedule(task_modes)

        total_base_cost = max(1.0, inc_cost)
        cost_unit = 1.0
        while total_base_cost / cost_unit > 1e6:
            cost_unit *= 10.0

        p_unit = max(1, int(round(penalty_per_hour / cost_unit)))
        inc_obj = int(round(inc_cost / cost_unit)) + p_unit * inc_mk
        horizon = max(200, int(inc_mk * 1.5 + 100))

        history: List[Dict[str, Any]] = [{
            "iter": 0,
            "elapsed_sec": round(time.time() - t_start, 3),
            "makespan_hours": inc_mk,
            "total_cost": round(inc_cost, 2),
            "objective": inc_obj,
        }]

        for it in range(1, max_iterations + 1):
            elapsed = time.time() - t_start
            if elapsed >= total_time_limit_sec - 0.3:
                break

            free_set = self._select_neighborhood(task_ids, k, it, rng, guided=guided)
            model = cp_model.CpModel()
            task_vars: Dict[str, Dict[str, Any]] = {}
            cost_terms = []

            for tid, modes in task_modes.items():
                cur = incumbent_sched.get(tid, {"start_h": 0, "end_h": modes[0]["dur"], "mode": 0})
                c_s, c_e, c_m = int(cur["start_h"]), int(cur["end_h"]), int(cur["mode"])
                c_m = min(max(0, c_m), len(modes) - 1)

                if tid in free_set:
                    s_var = model.NewIntVar(0, horizon, f"s_{tid}")
                    e_var = model.NewIntVar(0, horizon, f"e_{tid}")
                    b_vars, opt_ivs = [], []
                    for m_idx, m in enumerate(modes):
                        b = model.NewBoolVar(f"b_{tid}_{m_idx}")
                        iv = model.NewOptionalIntervalVar(s_var, m["dur"], e_var, b, f"iv_{tid}_{m_idx}")
                        b_vars.append(b)
                        opt_ivs.append(iv)
                        cost_terms.append(b * int(round(m["cost"] / cost_unit)))
                    model.Add(sum(b_vars) == 1)
                    model.AddHint(s_var, c_s)
                    model.AddHint(e_var, c_e)
                    for idx_b, b in enumerate(b_vars):
                        model.AddHint(b, 1 if idx_b == c_m else 0)
                    task_vars[tid] = {
                        "start": s_var, "end": e_var,
                        "presence_vars": b_vars, "optional_intervals": opt_ivs,
                        "modes": modes, "free": True,
                    }
                else:
                    # Frozen task: fixed interval + fixed cost constant
                    dur_fixed = max(1, c_e - c_s)
                    iv = model.NewFixedSizeIntervalVar(c_s, dur_fixed, f"fix_{tid}")
                    cost_terms.append(int(round(modes[c_m]["cost"] / cost_unit)))
                    task_vars[tid] = {
                        "start": model.NewConstant(c_s), "end": model.NewConstant(c_e),
                        "fixed_interval": iv, "mode": c_m, "modes": modes, "free": False,
                    }

            # Precedence constraints involving at least one free task
            for pred, succ, attr in self.dependencies:
                p_id, s_id = str(pred), str(succ)
                if p_id not in task_vars or s_id not in task_vars:
                    continue
                pv, sv = task_vars[p_id], task_vars[s_id]
                if not pv["free"] and not sv["free"]:
                    continue
                lag = int(round(float((attr or {}).get("lag_hours", 0.0))))
                dep = str((attr or {}).get("dependency_type", "FS")).upper()
                if dep == "SS":
                    model.Add(sv["start"] >= pv["start"] + lag)
                elif dep == "FF":
                    model.Add(sv["end"] >= pv["end"] + lag)
                elif dep == "SF":
                    model.Add(sv["end"] >= pv["start"] + lag)
                else:
                    model.Add(sv["start"] >= pv["end"] + lag)

            # Cumulative constraints
            for r_id, cap in self.resource_capacities.items():
                cap_val = int(round(cap))
                if cap_val <= 0:
                    continue
                ivs, dems = [], []
                for tid, tv in task_vars.items():
                    req = float(self.task_resource_requirements.get((tid, r_id), 0.0))
                    if req > 0:
                        req_int = min(cap_val, int(round(req)))
                        if tv["free"]:
                            for iv in tv["optional_intervals"]:
                                ivs.append(iv)
                                dems.append(req_int)
                        else:
                            ivs.append(tv["fixed_interval"])
                            dems.append(req_int)
                if ivs:
                    model.AddCumulative(ivs, dems, cap_val)

            makespan = model.NewIntVar(0, horizon, "makespan")
            for tv in task_vars.values():
                model.Add(makespan >= tv["end"])

            obj_var = model.NewIntVar(0, int(inc_obj * 2 + 10**6), "obj")
            model.Add(obj_var == sum(cost_terms) + p_unit * makespan)
            model.Minimize(obj_var)

            solver = cp_model.CpSolver()
            rem_t = max(0.3, total_time_limit_sec - (time.time() - t_start))
            solver.parameters.max_time_in_seconds = float(min(step_time_limit_sec, rem_t))
            solver.parameters.num_search_workers = int(workers)
            status = solver.Solve(model)

            if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
                new_obj = solver.Value(obj_var)
                if new_obj < inc_obj:
                    inc_obj = new_obj
                    inc_mk = solver.Value(makespan)
                    new_cost = 0.0
                    for tid, tv in task_vars.items():
                        if tv["free"]:
                            s_v = solver.Value(tv["start"])
                            e_v = solver.Value(tv["end"])
                            m_v = 0
                            for idx_b, b in enumerate(tv["presence_vars"]):
                                if solver.Value(b) == 1:
                                    m_v = idx_b
                                    break
                            incumbent_sched[tid] = {"start_h": s_v, "end_h": e_v, "mode": m_v}
                            new_cost += float(tv["modes"][m_v]["cost"])
                        else:
                            new_cost += float(tv["modes"][tv["mode"]]["cost"])
                    inc_cost = new_cost

            history.append({
                "iter": it,
                "elapsed_sec": round(time.time() - t_start, 3),
                "makespan_hours": inc_mk,
                "total_cost": round(inc_cost, 2),
                "objective": inc_obj,
            })

        return {
            "feasible": True,
            "n_tasks": n_tasks,
            "neighborhood_size": k,
            "guided": guided,
            "makespan_hours": inc_mk,
            "total_cost": round(inc_cost, 2),
            "objective": inc_obj,
            "solve_time_sec": round(time.time() - t_start, 3),
            "iterations_completed": len(history) - 1,
            "history": history,
            "schedule": incumbent_sched,
        }
