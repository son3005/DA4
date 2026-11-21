"""
Empirical test of the ground-truth reproducibility defect.

Hypothesis: both target generators iterate over `task_ids`, a Python `set` of strings.
String hashing is randomised per process unless PYTHONHASHSEED is fixed, so set
iteration order changes between processes. Because each task consumes a known number
of numpy RNG draws (one Beta variate per simulation), a different iteration order
assigns a DIFFERENT slice of the random stream to each task. The per-task sample means
therefore change, and because `expected_delay` accumulates along precedence paths the
discrepancy grows with chain length.

Run with different PYTHONHASHSEED values to observe the effect:
    python analysis/test_hash_order.py
"""
import os
import subprocess
import sys

PROBE = r'''
import sys, numpy as np
# Task ids shaped like the real DSLIB identifiers.
ids = {"C2011-01_%d.%d" % (i, j) for i in range(1, 12) for j in range(1, 5)}
task_ids = set(ids)
order = list(task_ids)            # <-- set iteration, as in both generators
print("ORDER", "|".join(order[:6]))

# Mimic the generator: 5 simulations, one Beta draw per task per simulation.
np.random.seed(42)
results = {t: [] for t in task_ids}
for _ in range(5):
    for tid in task_ids:
        results[tid].append(float(np.random.beta(2.0, 3.0)))
means = {t: np.mean(v) for t, v in results.items()}
import hashlib
# A stable digest of the result, independent of dict ordering.
key = ";".join("%s=%.10f" % (t, means[t]) for t in sorted(means))
print("DIGEST", hashlib.sha256(key.encode()).hexdigest()[:16])
print("MEAN_OF_MEANS %.10f" % np.mean(list(means.values())))
print("HASHSEED", os.environ.get("PYTHONHASHSEED", "unset") if False else "n/a")
'''

import os
probe_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_hash_probe.py")
with open(probe_path, "w", encoding="utf-8") as f:
    f.write(PROBE)

print("=" * 74)
print("Re-running an identical seeded probe under different hash seeds")
print("=" * 74)
results = []
for seed in ["0", "1", "2", "12345"]:
    env = dict(os.environ)
    env["PYTHONHASHSEED"] = seed
    out = subprocess.run([sys.executable, probe_path], capture_output=True,
                         text=True, env=env)
    lines = {}
    for line in out.stdout.strip().splitlines():
        if " " in line:
            k, v = line.split(" ", 1)
            lines[k] = v
    results.append(lines)
    print(f"  PYTHONHASHSEED={seed:>6s}  first6_order={lines.get('ORDER','')[:58]}")
    print(f"  {'':>17s}  result_digest={lines.get('DIGEST','?')}  mean_of_means={lines.get('MEAN_OF_MEANS','?')}")

digests = {r.get("DIGEST") for r in results}
orders = {r.get("ORDER") for r in results}
print()
print(f"distinct iteration orders : {len(orders)}  -> order is {'NON-deterministic' if len(orders) > 1 else 'deterministic'}")
print(f"distinct result digests   : {len(digests)}  -> results are {'NON-reproducible' if len(digests) > 1 else 'reproducible'}")
print()
print("Interpretation: if the digest differs across hash seeds while the seed passed to")
print("numpy is identical (42), then the labels cannot be reproduced across processes.")
print("The fix is to iterate over a deterministically ordered sequence, e.g. sorted(task_ids).")

os.remove(probe_path)
