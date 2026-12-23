"""
Rolling-Horizon + Warm-Start CP-SAT Dynamic Rescheduler (Direction 1)
=====================================================================
Implements dynamic rescheduling at timestamp t_now under field disruptions
(task duration shocks and/or resource capacity drops), freezing completed and
in-progress tasks while warm-starting remaining tasks from the prior Pareto
solution and penalizing schedule deviation.
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional, Tuple

from ai_pipeline.models.solver.modes_builder import build_task_modes
from ai_pipeline.models.utils.calendar_engine import WorkingCalendarEngine

try:
    from ortools.sat.python import cp_model
    ORTOOLS_AVAILABLE = True
except ImportError:
    ORTOOLS_AVAILABLE = False


class RollingHorizonCPSATSolver:
    """Rolling-Horizon dynamic rescheduler with CP-SAT warm-start and stability penalty."""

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

    def reschedule(
        self,
        prev_schedule: Dict[str, Dict[str, Any]],
        t_now: float,
        disrupted_durations: Optional[Dict[str, float]] = None,
        disrupted_resources: Optional[Dict[str, float]] = None,
        target_deadline_hours: Optional[float] = None,
        penalty_per_hour: float = 50.0,
        deviation_weight: float = 5.0,
        use_warm_start: bool = True,
        allow_crashing: bool = True,
        time_limit_sec: float = 10.0,
        workers: int = 8,
    ) -> Optional[Dict[str, Any]]:
        """
        Reschedule remaining tasks from t_now onward.

        Args:
            prev_schedule: {task_id: {'start_h': ..., 'end_h': ..., 'mode': ...}}
            t_now: Rescheduling decision timestamp (hours).
            disrupted_durations: Optional {task_id: new_duration_hours} shocks.
            disrupted_resources: Optional {resource_id: new_capacity} capacity changes.
            deviation_weight: Cost/penalty per hour of start-time shift |S_i - S_i^prev|.
            use_warm_start: Whether to pass model.AddHint from prev_schedule.
        """
        if not ORTOOLS_AVAILABLE:
            return None

        t0 = time.time()
        t_now_int = max(0, int(round(t_now)))
        disrupted_durations = disrupted_durations or {}
        eff_caps = dict(self.resource_capacities)
        if disrupted_resources:
            for r_id, new_cap in disrupted_resources.items():
                eff_caps[str(r_id)] = max(0.0, float(new_cap))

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

        # Compute safe horizon & cost unit
        max_sum_dur = sum(max(m['dur'] for m in ms) for ms in task_modes.values())
        max_prev_end = max(
            (int(round(v.get('end_h', v.get('end', 0)))) for v in prev_schedule.values()),
            default=0,
        )
        max_shock = sum(int(round(v)) for v in disrupted_durations.values())
        horizon = max(100, int(max_sum_dur + max_prev_end + max_shock + 200))

        total_base_cost = sum(ms[0]['cost'] for ms in task_modes.values())
        cost_unit = 1.0
        while max(1.0, total_base_cost) / cost_unit > 1e6:
            cost_unit *= 10.0

        model = cp_model.CpModel()
        task_vars: Dict[str, Dict[str, Any]] = {}
        cost_terms = []
        dev_terms = []

        completed_count = 0
        in_progress_count = 0
        remaining_count = 0

        for t_id, modes in task_modes.items():
            prev = prev_schedule.get(t_id, {})
            p_start = int(round(prev.get('start_hours', prev.get('start_h', prev.get('start', 0)))))
            p_end = int(round(prev.get('finish_hours', prev.get('end_h', prev.get('end', p_start + modes[0]['dur'])))))
            p_mode = int(prev.get('mode', 0))
            p_mode = min(max(0, p_mode), len(modes) - 1)

            is_completed = p_end <= t_now_int
            is_in_progress = (p_start < t_now_int < p_end)

            s_var = model.NewIntVar(0, horizon, f"s_{t_id}")
            e_var = model.NewIntVar(0, horizon, f"e_{t_id}")
            b_vars = []
            opt_ivs = []

            # Apply duration shock if any (mode 0 or active mode for in-progress)
            eff_modes = []
            for m_idx, m in enumerate(modes):
                m_copy = dict(m)
                if t_id in disrupted_durations:
                    new_d = max(1, int(round(disrupted_durations[t_id])))
                    if is_in_progress and m_idx == p_mode:
                        m_copy['dur'] = max(t_now_int - p_start + 1, new_d)
                    elif not is_completed and m_idx == 0:
                        m_copy['dur'] = new_d
                eff_modes.append(m_copy)

            for m_idx, m in enumerate(eff_modes):
                b = model.NewBoolVar(f"b_{t_id}_{m_idx}")
                iv = model.NewOptionalIntervalVar(s_var, m['dur'], e_var, b, f"iv_{t_id}_{m_idx}")
                b_vars.append(b)
                opt_ivs.append(iv)
                cost_terms.append(b * int(round(m['cost'] / cost_unit)))

            if is_completed:
                completed_count += 1
                model.Add(s_var == p_start)
                model.Add(e_var == p_end)
                model.Add(b_vars[p_mode] == 1)
            elif is_in_progress:
                in_progress_count += 1
                model.Add(s_var == p_start)
                model.Add(b_vars[p_mode] == 1)
            else:
                remaining_count += 1
                model.Add(s_var >= t_now_int)
                if allow_crashing:
                    model.Add(sum(b_vars) == 1)
                else:
                    model.Add(b_vars[0] == 1)

                # Schedule deviation |s_var - p_start|
                if prev:
                    dev_var = model.NewIntVar(0, horizon, f"dev_{t_id}")
                    model.Add(dev_var >= s_var - p_start)
                    model.Add(dev_var >= p_start - s_var)
                    dev_terms.append(dev_var)

                if use_warm_start and prev:
                    model.AddHint(s_var, max(t_now_int, p_start))
                    model.AddHint(e_var, max(t_now_int, p_start) + eff_modes[p_mode]['dur'])
                    for idx_b, b in enumerate(b_vars):
                        model.AddHint(b, 1 if idx_b == p_mode else 0)

            task_vars[t_id] = {
                'start': s_var,
                'end': e_var,
                'presence_vars': b_vars,
                'optional_intervals': opt_ivs,
                'modes': eff_modes,
                'is_frozen': is_completed or is_in_progress,
            }

        # Precedence constraints (only enforce on non-both-completed pairs to avoid infeasible historical shocks)
        for pred, succ, attr in self.dependencies:
            p_id, s_id = str(pred), str(succ)
            if p_id not in task_vars or s_id not in task_vars:
                continue
            pv, sv = task_vars[p_id], task_vars[s_id]
            if pv['is_frozen'] and sv['is_frozen']:
                continue
            lag = int(round(float((attr or {}).get('lag_hours', 0.0))))
            dep = str((attr or {}).get('dependency_type', 'FS')).upper()
            if dep == 'SS':
                model.Add(sv['start'] >= pv['start'] + lag)
            elif dep == 'FF':
                model.Add(sv['end'] >= pv['end'] + lag)
            elif dep == 'SF':
                model.Add(sv['end'] >= pv['start'] + lag)
            else:
                model.Add(sv['start'] >= pv['end'] + lag)

        # Cumulative resource constraints
        for r_id, cap in eff_caps.items():
            cap_val = int(round(cap))
            if cap_val <= 0:
                continue
            ivs, dems = [], []
            for t_id, tv in task_vars.items():
                req = float(self.task_resource_requirements.get((t_id, r_id), 0.0))
                if req > 0:
                    req_int = min(cap_val, int(round(req)))
                    for iv in tv['optional_intervals']:
                        ivs.append(iv)
                        dems.append(req_int)
            if ivs:
                model.AddCumulative(ivs, dems, cap_val)

        makespan = model.NewIntVar(0, horizon, "makespan")
        for tv in task_vars.values():
            model.Add(makespan >= tv['end'])

        deadline_int = int(round(target_deadline_hours)) if target_deadline_hours is not None else max_prev_end
        tardiness = model.NewIntVar(0, horizon, "tardiness")
        model.AddMaxEquality(tardiness, [makespan - deadline_int, model.NewConstant(0)])

        p_unit = max(1, int(round(penalty_per_hour / cost_unit)))
        w_dev = max(0, int(round(deviation_weight)))
        total_dev = sum(dev_terms) if dev_terms else 0
        total_cost_expr = sum(cost_terms) if cost_terms else 0

        model.Minimize(total_cost_expr + p_unit * tardiness + p_unit * makespan + w_dev * total_dev)

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = float(time_limit_sec)
        solver.parameters.num_search_workers = int(workers)
        status = solver.Solve(model)
        elapsed = time.time() - t0

        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return {
                'status': solver.StatusName(status),
                'solve_time_sec': round(elapsed, 4),
                'feasible': False,
            }

        sched_out: Dict[str, Dict[str, Any]] = {}
        real_cost = 0.0
        for t_id, tv in task_vars.items():
            s_v = solver.Value(tv['start'])
            e_v = solver.Value(tv['end'])
            m_v = 0
            for idx_b, b in enumerate(tv['presence_vars']):
                if solver.Value(b) == 1:
                    m_v = idx_b
                    break
            real_cost += float(tv['modes'][m_v]['cost'])
            sched_out[t_id] = {'start_h': s_v, 'end_h': e_v, 'mode': m_v}

        dev_h = sum(solver.Value(d) for d in dev_terms) if dev_terms else 0
        return {
            'feasible': True,
            'status': solver.StatusName(status),
            'makespan_hours': int(solver.Value(makespan)),
            'total_cost': round(real_cost, 2),
            'schedule_deviation_hours': int(dev_h),
            'solve_time_sec': round(elapsed, 4),
            'completed_count': completed_count,
            'in_progress_count': in_progress_count,
            'remaining_count': remaining_count,
            'use_warm_start': use_warm_start,
            'schedule': sched_out,
        }

    def _right_shift_repair(
        self,
        prev_schedule: Dict[str, Dict[str, Any]],
        t_now: float,
        disrupted_durations: Dict[str, float],
    ) -> Dict[str, Any]:
        """Fast O(V+E) reactive Right-Shift Repair baseline (no crashing or re-optimization)."""
        t0 = time.time()
        t_now_int = max(0, int(round(t_now)))
        sched = {}
        for tid, v in prev_schedule.items():
            ps = int(round(v.get('start_hours', v.get('start_h', v.get('start', 0)))))
            pe = int(round(v.get('finish_hours', v.get('end_h', v.get('end', ps + 1)))))
            dur = max(1, pe - ps)
            if tid in disrupted_durations and pe > t_now_int:
                new_d = max(1, int(round(disrupted_durations[tid])))
                if ps < t_now_int:
                    dur = max(t_now_int - ps + 1, new_d)
                else:
                    dur = new_d
            sched[tid] = {'start_h': ps, 'end_h': ps + dur, 'mode': int(v.get('mode', 0)), 'dur': dur}

        # Iteratively push remaining tasks rightward to restore precedence feasibility
        for _ in range(len(sched) + 1):
            changed = False
            for pred, succ, attr in self.dependencies:
                p_id, s_id = str(pred), str(succ)
                if p_id not in sched or s_id not in sched:
                    continue
                if sched[s_id]['start_h'] < t_now_int:
                    continue
                lag = int(round(float((attr or {}).get('lag_hours', 0.0))))
                dep = str((attr or {}).get('dependency_type', 'FS')).upper()
                ps, pe = sched[p_id]['start_h'], sched[p_id]['end_h']
                sd = sched[s_id]['dur']
                req_s = ps + lag if dep == 'SS' else (pe + lag - sd if dep == 'FF' else (ps + lag - sd if dep == 'SF' else pe + lag))
                req_s = max(t_now_int, req_s)
                if req_s > sched[s_id]['start_h']:
                    sched[s_id]['start_h'] = req_s
                    sched[s_id]['end_h'] = req_s + sd
                    changed = True
            if not changed:
                break

        dev_h = 0
        for tid, v in sched.items():
            ps_old = int(round(prev_schedule[tid].get('start_hours', prev_schedule[tid].get('start_h', 0))))
            if ps_old >= t_now_int:
                dev_h += abs(v['start_h'] - ps_old)
            v.pop('dur', None)

        mk = max((v['end_h'] for v in sched.values()), default=0)
        return {
            'feasible': True,
            'status': 'RIGHT_SHIFT',
            'makespan_hours': mk,
            'total_cost': float(sum(
                float(t.get('total_direct_cost', t.get('total_cost', t.get('base_cost', 0.0))) or 0.0)
                for t in self.tasks
            )),
            'schedule_deviation_hours': dev_h,
            'solve_time_sec': round(time.time() - t0, 4),
            'schedule': sched,
        }

    def simulate_dynamic_execution(
        self,
        initial_schedule: Dict[str, Dict[str, Any]],
        events: List[Dict[str, Any]],
        target_deadline_hours: Optional[float] = None,
        penalty_per_hour: float = 50.0,
        deviation_weight: float = 5.0,
        time_limit_per_event: float = 4.0,
        policy: str = "rolling_horizon",
        workers: int = 8,
    ) -> Dict[str, Any]:
        """
        Closed-loop Event-Driven Rolling-Horizon simulation over sequential disruptions t_1..t_K.
        Policies: 'right_shift' | 'cold_start' | 'rolling_horizon'.
        """
        sorted_events = sorted(events, key=lambda e: float(e.get('t_now', 0.0)))
        cur_sched = {str(k): dict(v) for k, v in initial_schedule.items()}
        cum_durs: Dict[str, float] = {}
        cum_res: Dict[str, float] = {}
        cum_dev = 0
        cum_time = 0.0
        feasible_count = 0
        trajectory = []
        last_cost = 0.0

        for ev in sorted_events:
            t_now = float(ev.get('t_now', 0.0))
            for tid, d_val in (ev.get('disrupted_durations') or {}).items():
                cum_durs[str(tid)] = float(d_val)
            for rid, c_val in (ev.get('disrupted_resources') or {}).items():
                cum_res[str(rid)] = float(c_val)

            if policy == "right_shift":
                res = self._right_shift_repair(cur_sched, t_now, cum_durs)
            elif policy == "cold_start":
                res = self.reschedule(
                    prev_schedule=cur_sched, t_now=t_now,
                    disrupted_durations=cum_durs, disrupted_resources=cum_res,
                    target_deadline_hours=target_deadline_hours,
                    penalty_per_hour=penalty_per_hour, deviation_weight=0.0,
                    use_warm_start=False, time_limit_sec=time_limit_per_event, workers=workers,
                )
            else:
                res = self.reschedule(
                    prev_schedule=cur_sched, t_now=t_now,
                    disrupted_durations=cum_durs, disrupted_resources=cum_res,
                    target_deadline_hours=target_deadline_hours,
                    penalty_per_hour=penalty_per_hour, deviation_weight=deviation_weight,
                    use_warm_start=True, time_limit_sec=time_limit_per_event, workers=workers,
                )

            if res and res.get('feasible'):
                feasible_count += 1
                cur_sched = res['schedule']
                cum_dev += int(res.get('schedule_deviation_hours', 0))
                cum_time += float(res.get('solve_time_sec', 0.0))
                last_cost = float(res.get('total_cost', last_cost))
                trajectory.append({
                    'event': ev.get('name', f't={t_now}'),
                    't_now': t_now,
                    'makespan_hours': res['makespan_hours'],
                    'dev_hours': res['schedule_deviation_hours'],
                    'solve_time_s': res['solve_time_sec'],
                })
            else:
                # Fallback to right-shift so execution simulation continues
                fb = self._right_shift_repair(cur_sched, t_now, cum_durs)
                cur_sched = fb['schedule']
                cum_dev += int(fb['schedule_deviation_hours'])
                cum_time += float((res or {}).get('solve_time_sec', 0.0))
                trajectory.append({
                    'event': ev.get('name', f't={t_now}'),
                    't_now': t_now,
                    'makespan_hours': fb['makespan_hours'],
                    'dev_hours': fb['schedule_deviation_hours'],
                    'solve_time_s': (res or {}).get('solve_time_sec', 0.0),
                    'fallback': True,
                })

        final_mk = max(
            (int(round(v.get('end_h', v.get('finish_hours', 0)))) for v in cur_sched.values()),
            default=0,
        )
        deadline = float(target_deadline_hours) if target_deadline_hours is not None else float(final_mk)
        return {
            'policy': policy,
            'events_total': len(sorted_events),
            'events_feasible': feasible_count,
            'final_makespan_hours': final_mk,
            'tardiness_hours': round(max(0.0, final_mk - deadline), 2),
            'final_total_cost': round(last_cost, 2),
            'cumulative_deviation_hours': cum_dev,
            'total_solve_time_sec': round(cum_time, 4),
            'trajectory': trajectory,
        }
