"""Decisive test: is the delay loss what destroys the HGT duration head?

Runs the ablation with lambda_delay forced to 0, which the CLI cannot do (the flag lives
in the main pipeline only). If dfac recovers, the hurdle loss is the cause; if not, it is
something else and LP->FT was the wrong diagnosis.
"""

import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)

import scripts.run_controlled_ablation as A  # noqa: E402

# find the module-level config object regardless of how it was imported
cfg = getattr(A, "config", None)
if cfg is None:
    for _n in dir(A):
        _o = getattr(A, _n)
        if hasattr(_o, "loss") and hasattr(getattr(_o, "loss"), "lambda_delay"):
            cfg = _o
            print(f"  found config as A.{_n}")
            break
if cfg is None:
    print("  [ERROR] could not locate the config object")
    sys.exit(1)

print(f"  BEFORE: lambda_dfac={cfg.loss.lambda_dfac} lambda_delay={cfg.loss.lambda_delay}")
cfg.loss.lambda_delay = 0.0
print(f"  AFTER : lambda_dfac={cfg.loss.lambda_dfac} lambda_delay={cfg.loss.lambda_delay}")

A.run_controlled_ablation(
    data_dir=os.path.join(ROOT, "ai_pipeline", "data", "processed"),
    output_dir=os.path.join("E:\\temp", "abl_ld0"),
    pretrained_path=None,
    proposed_summary_path=None,
    ablation_epochs=30,
    n_splits=2,
)
