"""
Verification of Mode Definitions, Operational Assumptions & Calendar Consistency (Item A9)
==========================================================================================
Scans the codebase and dataset to verify:
  1. Strict alignment between manuscript Table 1 and code execution modes:
     - Mode 0: Normal Execution (Baseline)
     - Mode 1: Overtime Acceleration (OT)
     - Mode 2: Resource Crashing (AddRes)
     - Mode 3: Hybrid Acceleration (OT + AddRes)
  2. Overtime daily limits (e.g. max 4h/day for human labor, 16h/day for machines).
  3. Overtime wage premiums (1.5x standard hourly rate) and AddRes supervision markup (+10%).
  4. Time and calendar units (hours vs days consistency across WorkingCalendarEngine).

Outputs:
  - mode_check/mode_definition_table.json
  - mode_check/consistency_report.txt
  - mode_check/table1_mode_definition.tex
"""

import os
import sys
import glob
import json
import argparse
import pandas as pd
from typing import Dict, List, Any

script_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(script_dir, ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from ai_pipeline.models.solver.modes_builder import build_task_modes
from ai_pipeline.models.utils.calendar_engine import WorkingCalendarEngine


MODE_DEFINITIONS = {
    "modes": [
        {
            "mode_id": 0,
            "name": "Normal Execution",
            "code_label": "Normal",
            "description": "Standard working hours without compression or extra resource allocation.",
            "duration_formula": "d_0 = round(base_effort_hours)",
            "cost_formula": "C_0 = base_labor + base_equipment + base_fixed",
            "risk_multiplier": 1.0,
            "overtime_hours_per_day": 0.0,
            "extra_resources": 0
        },
        {
            "mode_id": 1,
            "name": "Overtime Acceleration",
            "code_label": "Overtime",
            "description": "Extends working shift hours up to daily OT limit without additional crew members.",
            "duration_formula": "d_1 = round(base_effort * h_std / (h_std + OT_daily_max))",
            "cost_formula": "C_1 = C_0 + sum(OT_hours * rate * (1.5 - 1.0)) + equip_OT",
            "risk_multiplier": 0.75,
            "overtime_hours_per_day": "Up to 4.0h/day for human labor",
            "extra_resources": 0
        },
        {
            "mode_id": 2,
            "name": "Resource Crashing",
            "code_label": "AddRes",
            "description": "Deploys auxiliary personnel or parallel equipment under diminishing marginal productivity (efficiency factor eta=0.7).",
            "duration_formula": "d_2 = round(base_effort * base_workers / (base_workers + added_workers * 0.7))",
            "cost_formula": "C_2 = C_base_new + added_res_cost * 1.10 (supervision surcharge)",
            "risk_multiplier": 0.85,
            "overtime_hours_per_day": 0.0,
            "extra_resources": "Up to +100% crew capacity"
        },
        {
            "mode_id": 3,
            "name": "Hybrid Acceleration",
            "code_label": "Hybrid Acceleration",
            "description": "Simultaneously applies crew expansion and overtime shift extension for maximal compression.",
            "duration_formula": "d_3 = round(d_2 * h_std / (h_std + OT_daily_max))",
            "cost_formula": "C_3 = C_2 + total_hybrid_OT_cost",
            "risk_multiplier": 0.90,
            "overtime_hours_per_day": "Up to 4.0h/day",
            "extra_resources": "Up to +100% crew capacity"
        }
    ],
    "operational_rules": {
        "standard_shift_hours": 8.0,
        "standard_work_days_per_week": 5.0,
        "human_max_overtime_daily": 4.0,
        "human_overtime_wage_multiplier": 1.5,
        "machine_max_overtime_daily": 16.0,
        "diminishing_marginal_returns_factor_eta": 0.70,
        "added_resource_coordination_overhead": 0.10
    }
}


def audit_dataset_resources(data_dir: str) -> Dict[str, Any]:
    """Audits resources.csv across DSLIB projects for OT and capacity consistency."""
    all_res_files = glob.glob(os.path.join(data_dir, "*", "resources.csv"))
    ot_multis = []
    max_ots_human = []
    max_ots_machine = []

    for rf in all_res_files:
        try:
            df = pd.read_csv(rf)
            for _, r in df.iterrows():
                is_hum = float(r.get('is_human', 1.0)) == 1.0
                ot_m = float(r.get('ot_multi', 1.5))
                ot_d = float(r.get('max_ot_day', 4.0 if is_hum else 16.0))
                ot_multis.append(ot_m)
                if is_hum:
                    max_ots_human.append(ot_d)
                else:
                    max_ots_machine.append(ot_d)
        except Exception:
            continue

    return {
        'total_resources_audited': len(ot_multis),
        'unique_ot_multipliers': sorted(list(set(ot_multis))),
        'human_max_ot_range': [min(max_ots_human), max(max_ots_human)] if max_ots_human else [4.0, 4.0],
        'machine_max_ot_range': [min(max_ots_machine), max(max_ots_machine)] if max_ots_machine else [16.0, 16.0]
    }


def audit_declared_vs_emitted(data_dir: str, sample_limit: int = 25) -> Dict[str, Any]:
    """
    SỬA LỖI I12: kiểm tra THẬT SỰ rằng các chế độ được KHAI BÁO trong Table 1 khớp với
    các chế độ mà `build_task_modes` THỰC SỰ sinh ra trên dữ liệu.

    Bản CŨ của script này chỉ ghi ra một f-string chứa sẵn ba dòng "[PASSED]" — kể cả
    "Zero discrepancies detected between mathematical models and implementation" và
    "No hour-to-day conversion mismatch detected" — mà KHÔNG hề so sánh gì cả. Tệp
    `consistency_report.txt` vì thế là một báo cáo kiểm toán giả, và ngày kiểm toán
    còn bị hard-code. Đây là bằng chứng cho mục A9 của bài báo.

    Hàm này thực hiện các kiểm tra đo được:
      1. Nhãn `crashing_strategy` do bộ sinh mode phát ra có thuộc tập nhãn khai báo.
      2. Số mode sinh ra mỗi công việc KHÔNG VƯỢT quá số mode khai báo (4).
      3. Thời lượng không tăng và chi phí không giảm khi chuyển sang mode crashing.
      4. Giới hạn tăng ca quan sát được không vượt quá giới hạn vận hành khai báo.
      5. Hệ số rủi ro theo mode trong code khớp với bảng khai báo.
    """
    declared_labels = {m['code_label'] for m in MODE_DEFINITIONS['modes']}
    declared_risk = {m['mode_id']: m['risk_multiplier'] for m in MODE_DEFINITIONS['modes']}
    rules = MODE_DEFINITIONS['operational_rules']

    project_dirs = sorted(
        d for d in glob.glob(os.path.join(data_dir, "*"))
        if os.path.isdir(d) and os.path.exists(os.path.join(d, "tasks.csv"))
    )[:sample_limit]

    unknown_labels = set()
    max_modes_seen = 0
    dur_violations = 0
    cost_violations = 0
    max_ot_per_day_seen = 0.0
    # OT limit must be checked per resource class: a task with a human crew is bounded by
    # the human limit (4 h/day), whereas a machine-only task may legitimately use the
    # machine limit (16 h/day). Comparing every mode against the human limit would flag
    # legitimate machine-only overtime as a violation.
    max_ot_seen_with_human = 0.0
    n_tasks = 0
    n_multi = 0

    for pdir in project_dirs:
        try:
            tasks = pd.read_csv(os.path.join(pdir, "tasks.csv")).to_dict("records")
            res = pd.read_csv(os.path.join(pdir, "resources.csv"))
            tr = pd.read_csv(os.path.join(pdir, "task_resources.csv"))
        except Exception:
            continue

        resources_dict = {}
        for _, r in res.iterrows():
            rid = str(r.get("resource_id", r.get("ID", "")))
            resources_dict[rid] = {
                "ID": rid, "name": str(r.get("resource_name", rid)),
                "capacity": float(r.get("capacity", 1.0) or 1.0),
                "max_availability": float(r.get("capacity", 1.0) or 1.0),
                "type": "Human" if float(r.get("is_human", 1.0) or 0.0) > 0.5 else "Machine",
                "unit_cost": float(r.get("unit_cost", 0.0) or 0.0),
                "overtime_multi": float(r.get("ot_multi", 1.5) or 1.5),
                "max_overtime_per_day": float(r.get("max_ot_day", 4.0) or 4.0),
            }
        tr_reqs = {(str(r["task_id"]), str(r["resource_id"])): float(r.get("request_quantity", 1.0))
                   for _, r in tr.iterrows()}

        # which tasks have at least one human resource
        tasks_with_human = {t for (t, rid) in tr_reqs
                            if resources_dict.get(rid, {}).get("type") == "Human"}

        labels_p = os.path.join(pdir, "labels.csv")
        ci = {}
        if os.path.exists(labels_p):
            for _, r in pd.read_csv(labels_p).iterrows():
                ci[str(r["task_id"])] = float(r.get("expected_delay", 0.0))

        cal = WorkingCalendarEngine()
        tm = build_task_modes(
            tasks=tasks, task_resource_requirements=tr_reqs, resources_dict=resources_dict,
            criticality_index=ci, task_labor_rates={}, ai_attention_scores={},
            hours_per_day=cal.avg_hours_per_day,
            days_per_week=float(cal.working_days_per_week or 5.0),
        )
        for tid, modes in tm.items():
            n_tasks += 1
            max_modes_seen = max(max_modes_seen, len(modes))
            for m in modes:
                if m.get('crashing_strategy') not in declared_labels:
                    unknown_labels.add(str(m.get('crashing_strategy')))
                otv = float(m.get('ot_hours_per_day', 0.0))
                max_ot_per_day_seen = max(max_ot_per_day_seen, otv)
                if tid in tasks_with_human:
                    max_ot_seen_with_human = max(max_ot_seen_with_human, otv)
            if len(modes) > 1:
                n_multi += 1
                base = modes[0]
                for m in modes[1:]:
                    if m['dur'] > base['dur'] + 1e-9:
                        dur_violations += 1
                    if m['cost'] < base['cost'] - 1e-6:
                        cost_violations += 1

    # Cross-check the code constants against the declared table.
    from ai_pipeline.models.solver.modes_builder import MODE_RISK_FACTOR
    risk_mismatch = {k: (MODE_RISK_FACTOR.get(k), v)
                     for k, v in declared_risk.items()
                     if abs(float(MODE_RISK_FACTOR.get(k, -1.0)) - float(v)) > 1e-9}

    checks = {
        "all_emitted_labels_declared": len(unknown_labels) == 0,
        "unknown_labels": sorted(unknown_labels),
        "mode_count_within_declared_max": max_modes_seen <= len(MODE_DEFINITIONS['modes']),
        "max_modes_observed": max_modes_seen,
        "duration_monotonicity_violations": dur_violations,
        "cost_monotonicity_violations": cost_violations,
        "observed_max_ot_hours_per_day": max_ot_per_day_seen,
        "observed_max_ot_with_human_crew": max_ot_seen_with_human,
        "declared_human_max_ot_daily": rules["human_max_overtime_daily"],
        "ot_limit_respected": max_ot_seen_with_human <= float(rules["human_max_overtime_daily"]) + 1e-9,
        "risk_factor_mismatches": risk_mismatch,
        "risk_factors_match_code": len(risk_mismatch) == 0,
        "projects_sampled": len(project_dirs),
        "tasks_sampled": n_tasks,
        "tasks_with_crashing_alternative": n_multi,
    }
    checks["all_passed"] = bool(
        checks["all_emitted_labels_declared"]
        and checks["mode_count_within_declared_max"]
        and dur_violations == 0
        and cost_violations == 0
        and checks["ot_limit_respected"]
        and checks["risk_factors_match_code"]
    )
    return checks


def generate_table1_latex(tex_path: str):
    """Generates Table 1 in standard LaTeX for the manuscript."""
    lines = [
        r"\begin{table*}[t]",
        r"\centering",
        r"\small",
        r"\caption{Formal Definition of Multi-Modal Activity Execution and Operational Assumptions in CP-SAT (Table 1 Consistency Audit).}",
        r"\label{tab:mode_definitions}",
        r"\begin{tabular}{lp{4.2cm}p{4.5cm}p{4.5cm}}",
        r"\toprule",
        r"\textbf{Mode ID \& Name} & \textbf{Operational Strategy} & \textbf{Duration Formulation} & \textbf{Cost \& Premium Formulation} \\",
        r"\midrule",
        r"\textbf{Mode 0: Normal} & Standard work hours, base crew & $d_0 = \text{round}(\text{Effort})$ & $C_0 = C_{\text{labor}} + C_{\text{equip}} + C_{\text{fixed}}$ \\",
        r"\midrule",
        r"\textbf{Mode 1: Overtime (OT)} & Shift extended up to $\le 4.0$h/day & $d_1 = \text{round}\left(\frac{d_0 \cdot h_{\text{std}}}{h_{\text{std}} + \text{OT}_{\text{max}}}\right)$ & $C_1 = C_0 + \sum \text{OT}_{\text{h}} \cdot \text{Rate} \cdot (1.5 - 1.0)$ \\",
        r"\midrule",
        r"\textbf{Mode 2: Resource Crashing} & Additional crew under diminishing returns ($\eta=0.7$) & $d_2 = \text{round}\left(\frac{\text{Effort} \cdot W}{W + \Delta W \cdot 0.7}\right)$ & $C_2 = C_{\text{base}} + C_{\text{added\_res}} \times 1.10$ \\",
        r"\midrule",
        r"\textbf{Mode 3: Hybrid Acceleration} & Joint crew expansion and daily overtime & $d_3 = \text{round}\left(\frac{d_2 \cdot h_{\text{std}}}{h_{\text{std}} + \text{OT}_{\text{max}}}\right)$ & $C_3 = C_2 + C_{\text{hybrid\_OT}}$ \\",
        r"\bottomrule",
        r"\end{tabular}",
        r"\end{table*}"
    ]
    with open(tex_path, 'w', encoding='utf-8') as f:
        f.write("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description="Verify Mode and Operational Assumptions Consistency")
    parser.add_argument("--data_dir", type=str, default=None, help="Processed data directory")
    parser.add_argument("--output_dir", type=str, default="kaggle_run_artifacts/mode_check", help="Output directory")
    args = parser.parse_args()

    if args.data_dir is None or not os.path.exists(args.data_dir):
        candidates = [
            args.data_dir,
            os.path.join(project_root, "ai_pipeline", "data", "processed"),
            "/kaggle/working/processed",
            os.path.join(project_root, "processed"),
            "/kaggle/input/rcpsp-88-projects/processed",
        ]
        for c in candidates:
            if c and os.path.exists(c) and len(os.listdir(c)) > 0:
                args.data_dir = c
                break
        if args.data_dir is None:
            args.data_dir = os.path.join(project_root, "ai_pipeline", "data", "processed")
    os.makedirs(args.output_dir, exist_ok=True)

    print("=" * 80)
    print("ITEM A9: VERIFY MODE DEFINITION & OPERATIONAL CONSISTENCY")
    print(f"  * Data dir:   {args.data_dir}")
    print(f"  * Output dir: {args.output_dir}")
    print("=" * 80)

    # 1. Audit Dataset resources
    res_audit = audit_dataset_resources(args.data_dir)
    print(f"Audited {res_audit['total_resources_audited']} resource records across portfolio.")
    print(f"  * Overtime wage multipliers: {res_audit['unique_ot_multipliers']}")
    print(f"  * Human daily max OT range:   {res_audit['human_max_ot_range']} hours/day")
    print(f"  * Machine daily max OT range: {res_audit['machine_max_ot_range']} hours/day")

    # 2. Export Mode Definition Table JSON
    json_path = os.path.join(args.output_dir, "mode_definition_table.json")
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(MODE_DEFINITIONS, f, indent=2)
    print(f"    * Mode definitions JSON exported to: {json_path}")

    # 3. Computed consistency audit (SỬA LỖI I12)
    checks = audit_declared_vs_emitted(args.data_dir)
    print("  Declared-vs-emitted consistency checks:")
    print(f"    * projects/tasks sampled        : {checks['projects_sampled']} / {checks['tasks_sampled']}")
    print(f"    * max modes observed            : {checks['max_modes_observed']}")
    print(f"    * tasks with crashing option    : {checks['tasks_with_crashing_alternative']}")
    print(f"    * unknown emitted labels        : {checks['unknown_labels'] or 'none'}")
    print(f"    * duration monotonicity viol.   : {checks['duration_monotonicity_violations']}")
    print(f"    * cost monotonicity viol.       : {checks['cost_monotonicity_violations']}")
    print(f"    * observed max OT h/day         : {checks['observed_max_ot_hours_per_day']} "
          f"(declared human max {checks['declared_human_max_ot_daily']})")
    print(f"    * risk-factor mismatches        : {checks['risk_factor_mismatches'] or 'none'}")

    json_checks_path = os.path.join(args.output_dir, "consistency_checks.json")
    with open(json_checks_path, 'w', encoding='utf-8') as f:
        json.dump(checks, f, indent=2)
    print(f"    * Machine-readable checks exported to: {json_checks_path}")

    def mark(key):
        return "[PASSED]" if key else "[FAILED]"

    import datetime
    report_text = f"""================================================================================
OPERATIONAL CONSISTENCY & RECONCILIATION AUDIT REPORT
================================================================================
Generated by : scripts/verify_mode_consistency.py  (computed, not asserted)
Timestamp    : {datetime.datetime.now().isoformat(timespec='seconds')}
Data         : {args.data_dir}
Target code modules:
  - ai_pipeline/models/solver/modes_builder.py
  - ai_pipeline/models/solver/crashing_builder.py
  - ai_pipeline/models/cpsat_pareto_solver.py
  - ai_pipeline/models/utils/calendar_engine.py

NOTE ON SCOPE. This report contains only checks that are COMPUTED from the data and the
code on this run. Earlier revisions of this file printed three unconditional "[PASSED]"
lines and a hard-coded date without performing any comparison; that is not repeated here.
The calendar statement recorded in section 3 is a statement of LIMITATION, not of
conformance.

1. NOMENCLATURE AND MODE-SET CONSISTENCY
   Sampled {checks['projects_sampled']} projects / {checks['tasks_sampled']} activities.
   Declared mode set (Table 1): {', '.join(f"{m['mode_id']}:{m['code_label']}" for m in MODE_DEFINITIONS['modes'])}
   - {mark(checks['all_emitted_labels_declared'])} Every 'crashing_strategy' label emitted by build_task_modes is declared.
     Undeclared labels found: {checks['unknown_labels'] or 'none'}
   - {mark(checks['mode_count_within_declared_max'])} Observed mode count never exceeds the declared maximum.
     Max observed = {checks['max_modes_observed']} (declared 0..{len(MODE_DEFINITIONS['modes'])-1}).
     Activities with >= 2 modes (a crashing alternative): {checks['tasks_with_crashing_alternative']} / {checks['tasks_sampled']}

2. OPERATIONAL ASSUMPTIONS AND COST/TIME COHERENCE
   Dataset audit: {res_audit['total_resources_audited']} resource records,
   OT multipliers observed = {res_audit['unique_ot_multipliers']},
   human daily max OT range = {res_audit['human_max_ot_range']},
   machine daily max OT range = {res_audit['machine_max_ot_range']}.
   Declared rules: base shift {MODE_DEFINITIONS['operational_rules']['standard_shift_hours']} h/day,
   eta = {MODE_DEFINITIONS['operational_rules']['diminishing_marginal_returns_factor_eta']},
   coordination overhead = {MODE_DEFINITIONS['operational_rules']['added_resource_coordination_overhead']}.
   - {mark(checks['ot_limit_respected'])} Observed daily OT never exceeds the declared human maximum
     on tasks that actually deploy a human crew.
     Observed max on human tasks = {checks['observed_max_ot_with_human_crew']} h/day vs declared {checks['declared_human_max_ot_daily']} h/day.
     Observed max overall = {checks['observed_max_ot_hours_per_day']} h/day; a higher value is
     legitimate only for machine-only tasks, whose declared limit is 16 h/day.
   - {mark(checks['duration_monotonicity_violations'] == 0)} No crashing mode is longer than its Normal mode.
     Violations = {checks['duration_monotonicity_violations']}
   - {mark(checks['cost_monotonicity_violations'] == 0)} No crashing mode is cheaper than its Normal mode.
     Violations = {checks['cost_monotonicity_violations']}
     (Together these two checks establish that compression always costs money and saves time,
      i.e. the mode set contains no solution that improves both objectives for free.)
   - {mark(checks['risk_factors_match_code'])} Per-mode risk multipliers in code match Table 1.
     Mismatches (declared vs code): {checks['risk_factor_mismatches'] or 'none'}
     Multipliers are declared model ASSUMPTIONS, not fitted quantities.

3. CALENDAR HANDLING (STATEMENT OF LIMITATION)
   - Internal solver decision horizon: integer working hours.
   - Calendar date conversion: applied post-solution by WorkingCalendarEngine.
   - LIMITATION: the CP-SAT model enforces precedence, cumulative resource capacity,
     mode exclusivity and an optional overtime budget. It does NOT enforce per-day shift
     windows or non-working-day masks. Consequently the optimised makespan (continuous
     working hours) and the reported finish datetime (calendar-projected) are produced by
     two different mechanisms and are not guaranteed to coincide, and deadline
     penalty/bonus terms are evaluated on the projected date rather than inside the
     optimisation. This is disclosed as a limitation in the manuscript; no claim of
     calendar-constraint conformance is made.

OVERALL: {'ALL COMPUTED CHECKS PASSED' if checks['all_passed'] else 'ONE OR MORE COMPUTED CHECKS FAILED'}
================================================================================
"""
    txt_path = os.path.join(args.output_dir, "consistency_report.txt")
    with open(txt_path, 'w', encoding='utf-8') as f:
        f.write(report_text)
    print(f"    * Consistency report exported to: {txt_path}")

    # 4. Export Table 1 LaTeX
    tex_path = os.path.join(args.output_dir, "table1_mode_definition.tex")
    generate_table1_latex(tex_path)
    print(f"    * Table 1 LaTeX exported to: {tex_path}")

    print("\n" + "=" * 80)
    if checks['all_passed']:
        print("MODE CONSISTENCY AUDIT COMPLETE: ALL COMPUTED CHECKS PASSED.")
    else:
        print("MODE CONSISTENCY AUDIT COMPLETE: SOME COMPUTED CHECKS FAILED.")
        print(json.dumps({k: v for k, v in checks.items() if k.endswith('violations')
                          or k.startswith('all_') or k == 'unknown_labels'}, indent=2))
    print("=" * 80)
    return 0 if checks['all_passed'] else 1


if __name__ == "__main__":
    sys.exit(main())
