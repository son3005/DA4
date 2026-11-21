"""Consolidated evidence check for the current state of the repair work.

Run: python analysis/verify_state.py
"""
import io
import json
import os
import re
import zipfile

import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ok = True


def check(label, condition, detail=""):
    global ok
    ok &= bool(condition)
    mark = "PASS" if condition else "FAIL"
    print(f"  [{mark}] {label}" + (f"  -- {detail}" if detail else ""))


print("=" * 78)
print("1. GROUND-TRUTH REPRODUCIBILITY (REPRO-1)")
print("=" * 78)
v = pd.read_csv(os.path.join(ROOT, "ketqua", "toan_bo_ket_qua_v2",
                             "ground_truth_verification",
                             "verification_all_88_projects.csv"))
check("88 projects verified", len(v) == 88, f"rows={len(v)}")
check("all reproducible", bool(v.reproducible.all()),
      f"True={int(v.reproducible.sum())} False={int((~v.reproducible).sum())}")
check("duration_factor difference exactly zero", float(v.mae_diff_duration_factor.max()) == 0.0,
      f"max={v.mae_diff_duration_factor.max()}")
check("expected_delay difference exactly zero", float(v.mae_diff_expected_delay.max()) == 0.0,
      f"max={v.mae_diff_expected_delay.max()}")

man = os.path.join(ROOT, "analysis", "out", "label_regeneration_manifest.json")
if os.path.exists(man):
    m = json.load(open(man, encoding="utf-8"))
    check("regeneration manifest: 0 non-deterministic",
          m.get("n_nondeterministic") == 0, f"n={m.get('n_nondeterministic')}")
    check("regeneration manifest: 88 projects",
          m.get("n_projects") == 88, f"n={m.get('n_projects')}")

bak = os.path.join(ROOT, "analysis", "out", "labels_backup_pre_repro_fix")
check("pre-fix labels backed up", os.path.isdir(bak) and len(os.listdir(bak)) == 88,
      f"{len(os.listdir(bak)) if os.path.isdir(bak) else 0} files")

failing = os.path.join(ROOT, "analysis", "out",
                       "ground_truth_verification_PRE_FIX_FAILING",
                       "verification_all_88_projects.csv")
if os.path.exists(failing):
    f = pd.read_csv(failing)
    check("pre-fix failing verification archived", len(f) == 88 and not f.reproducible.all(),
          f"False={int((~f.reproducible).sum())}/88")

print()
print("=" * 78)
print("2. KAGGLE BUNDLE CONTENTS")
print("=" * 78)
bz = os.path.join(ROOT, "kaggle_package", "kaggle_upload_bundle.zip")
dz = os.path.join(ROOT, "kaggle_package", "rcpsp_88_projects_processed.zip")
cz = os.path.join(ROOT, "kaggle_package", "ai_pipeline_code.zip")
for p in (bz, dz, cz):
    check(f"{os.path.basename(p)} exists", os.path.exists(p),
          f"{os.path.getsize(p)/1024:.0f} KB" if os.path.exists(p) else "")

with zipfile.ZipFile(dz) as z:
    names = z.namelist()
    labs = [n for n in names if n.endswith("labels.csv")]
    check("dataset zip has 88 labels.csv", len(labs) == 88, f"n={len(labs)}")
    tgt = "processed/C2011-12/labels.csv"
    a = pd.read_csv(io.BytesIO(z.read(tgt))).sort_values("task_id").reset_index(drop=True)
disk = pd.read_csv(os.path.join(ROOT, "ai_pipeline", "data", "processed",
                                "C2011-12", "labels.csv")).sort_values("task_id").reset_index(drop=True)
check("zip labels == regenerated on-disk labels", a.equals(disk))

with zipfile.ZipFile(cz) as z:
    code = {n: z.read(n).decode("utf-8", errors="replace") for n in z.namelist()
            if n.endswith(".py")}
check("code zip has generate_paper_tables.py",
      any("generate_paper_tables" in n for n in code))
check("code zip has regenerate_labels.py", any("regenerate_labels" in n for n in code))
cfg = next((v for k, v in code.items() if k.endswith("config.py")), "")
for probe in ("pretrain_scope", "lp_epochs", "feature_standardization",
              "sigma_is_hours", "ci_pruning_threshold"):
    check(f"config.py has {probe}", probe in cfg)
tr = next((v for k, v in code.items()
           if k.endswith("scripts/train_universal_pipeline.py")), "")
for probe in ("LP->FT", "fold_feature_stats", "within_project_spearman",
              "skill_expected_delay", "accuracy_delay_within_5h"):
    check(f"train script has {probe}", probe in tr)
gt = next((v for k, v in code.items()
           if k.endswith("reproduce_ground_truth_targets.py")), "")
check("generator uses sorted() ordering", "ordered_task_ids = sorted(task_ids)" in gt)
check("generator tolerance tightened to 1e-9", "REPRO_TOL = 1e-9" in gt)

with zipfile.ZipFile(bz) as z:
    bn = z.namelist()
check("bundle contains patched notebook",
      any(n.endswith("rcpsp_full_benchmark.ipynb") for n in bn))
nb = json.loads(open(os.path.join(ROOT, "kaggle_package",
                                  "rcpsp_full_benchmark.ipynb"),
                     encoding="utf-8").read())
src_all = "\n".join("".join(c["source"]) for c in nb["cells"])
check("notebook has PREFLIGHT cell", "PREFLIGHT" in src_all)
check("notebook trains with pretrain_scope foldwise", "--pretrain_scope foldwise" in src_all)
check("notebook prunes with mc_ci", "--pruning_mode mc_ci" in src_all)
check("notebook has lp_epochs", "--lp_epochs" in src_all)

print()
print("=" * 78)
print("3. MANUSCRIPT")
print("=" * 78)
tex = open(os.path.join(ROOT, "Manuscript_Template.tex"), encoding="utf-8").read()
bib = open(os.path.join(ROOT, "references.bib"), encoding="utf-8").read()
cited = set()
for m in re.findall(r"\\cite[a-zA-Z]*\{([^}]+)\}", tex):
    cited |= {k.strip() for k in m.split(",") if k.strip()}
keys = set(re.findall(r"@\w+\{([^,]+),", bib))
check("all cite keys resolve", not (cited - keys), f"missing={sorted(cited - keys)}")
for pat in ("67.32", "47.70", "95.79", "89.62", "770.28", "50.97", "synergistic"):
    check(f"fabricated/overclaim '{pat}' absent", pat not in tex)
for pat in ("84.83", "skill", "objective regret", "Holm", "LP-FT",
            "fold-isolated", "strict subset", "deterministically ordered"):
    check(f"corrective disclosure '{pat}' present", pat in tex)

print()
print("=" * 78)
print("4. SOLVER STACK (decoupled from torch, risk scale, PERT bounds)")
print("=" * 78)
mb = os.path.join(ROOT, "ai_pipeline", "models", "solver", "modes_builder.py")
mc = os.path.join(ROOT, "ai_pipeline", "models", "monte_carlo_cpm.py")
se = os.path.join(ROOT, "ai_pipeline", "models", "solver", "schedule_extractor.py")
mb_src = open(mb, encoding="utf-8").read()
mc_src = open(mc, encoding="utf-8").read()
se_src = open(se, encoding="utf-8").read()
check("modes_builder no longer imports via domain_normalizers",
      "from ai_pipeline.models.domain_normalizers import" not in mb_src)
check("modes_builder imports from calendar_engine",
      "from ai_pipeline.models.utils.calendar_engine import calculate_task_total_hours" in mb_src)
check("mode risk factors are named constants",
      "MODE_RISK_FACTOR" in mb_src and "DEFAULT_CI" in mb_src)
check("PERT sampler clamps m into [a,b]",
      "m = min(max(m, a), b)" in mc_src)
check("PERT sampler guards degenerate b<=a",
      "if b <= a:" in mc_src)
check("risk no longer divided by 100 in schedule_extractor",
      "res_risk = float(solver.Value(total_risk_var))" in se_src
      and "/ 100.0" not in se_src.split("res_risk")[1].split("\n")[0])
rep = os.path.join(ROOT, "analysis", "out", "solver_stack_report.json")
if os.path.exists(rep):
    rj = json.load(open(rep, encoding="utf-8"))
    check("solver report: risk scale valid", rj.get("risk_scale_ok") is True)
    check("solver report: no duration monotonicity violation",
          rj.get("duration_monotonicity_violations") == 0)
    check("solver report: no cost monotonicity violation",
          rj.get("cost_monotonicity_violations") == 0)
    fd = rj.get("fraction_with_four_modes")
    check("solver report records measured 4-mode fraction", fd is not None,
          f"{100*fd:.1f}% of activities get 4 modes")
    check("solver report records single-mode fraction",
          rj.get("mode_count_distribution", {}).get("1") is not None,
          f"{rj.get('mode_count_distribution', {}).get('1')} activities have 1 mode")
else:
    check("solver stack report exists", False, "run analysis/verify_solver_stack.py")

smoke = os.path.join(ROOT, "analysis", "out", "cpsat_smoke",
                     "full_vs_pruned_honest.json")
if os.path.exists(smoke):
    sj = json.load(open(smoke, encoding="utf-8"))
    check("CP-SAT smoke run produced honest report", sj.get("pruning_mode") == "mc_ci")
    check("honest report separates naive vs defensible speedup",
          "naive_mean_speedup_factor" in sj and "defensible_median_speedup_factor" in sj)
    check("honest report records safety violations count",
          "n_pruning_safety_violations" in sj)
else:
    check("CP-SAT smoke run present", False, "run the benchmark smoke test")

print()
print("=" * 78)
print("5. TABLE GENERATOR")
print("=" * 78)
prev = os.path.join(ROOT, "analysis", "out", "generated_tables_preview")
if os.path.isdir(prev):
    files = sorted(os.listdir(prev))
    check("preview tables generated", len(files) >= 4, f"{files}")
    pn = os.path.join(ROOT, "analysis", "out", "prose_numbers.json")
    check("prose_numbers.json written", os.path.exists(pn))
    if os.path.exists(pn):
        pj = json.load(open(pn, encoding="utf-8"))
        check("prose flags skill score as unavailable in old run",
              "proposed_skill_delay" in pj and pj["proposed_skill_delay"] is None)
else:
    check("preview tables generated", False, "no preview dir")

print()
print("=" * 78)
print("OVERALL:", "ALL CHECKS PASSED" if ok else "SOME CHECKS FAILED")
print("=" * 78)
print()
print("REMAINING (requires the Kaggle run):")
print("  - regenerate figures/*.tex from new artifacts")
print("  - replace the illustrative numbers in Sections 4.2 and 4.4")
print("  - confirm skill scores and objective regrets from the new run")
