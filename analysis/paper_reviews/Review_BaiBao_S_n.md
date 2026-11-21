# Review_BaiBao_S_n — Analysis and Concrete Improvement Proposals

**Source:** `Review_BaiBao_Sơn.docx` (226 lines), a Vietnamese-language internal
manuscript audit / pre-submission review memo.

**Important framing:** this document is **not** a methodological research paper. It
contains no new model, no new theory and no new experiments of its own. It is a
structured, prioritised **reviewer-grade audit of the very system under improvement**:
the stochastic multi-mode RCPSP with an HGT uncertainty predictor plus CI-guided CP-SAT
on DSLIB. It names the same artefacts — duration factor αᵢ, disruption delay δᵢ,
88 projects, DSLIB, the single case study `C2011-07`, Criticality-Index-guided pruning,
Beta-PERT calibration, `Nmc = 10,000`, "Mode 4 Hybrid Fast-Tracking", the
`HGT scratch / GCN / SSL` baseline family, and the DAG predecessor residual. Every
"improvement" it can offer is therefore a **validity, protocol and measurement**
improvement to our own pipeline, not an injection of new modelling capability.

---

## 1. Theme / what the document contributes

The memo is organised as a gate sequence: blocking issues (A1–A10), a minimum
re-run experiment matrix, manuscript-level edits, a claim-rewrite table, a go/no-go
checklist, and an execution order. Its stated priority ordering is explicit:
**"VALIDITY → REPRODUCIBILITY → EXPERIMENTAL EVIDENCE → CLAIM DISCIPLINE → PRESENTATION"**
(line 226), and it declares the paper submittable only when A1–A7 are complete and
A8–A10 no longer threaten validity (line 224).

### The ten blocking findings (with the specifics it gives)

| ID | Finding as stated | Citable specifics in the memo |
|---|---|---|
| A1 | Provenance of the αᵢ and δᵢ ground truth is unproven; Table 2 depends entirely on it | Demands field→target mapping table, formula, units, missing/outlier handling, and an explicit **observed / derived / synthetic** label; if synthetic, publish generation process, distribution, parameters and seed (lines 6–12) |
| A2 | Train/validation/test protocol not locked; leakage risk | Outer CV at **project level** (memo says 5-fold), inner validation split of **10–20% of the training fold**, all learned preprocessing (mean/std, imputation, normalisation, threshold tuning, hyperparameter selection) fit on training only; test touched once; report seed (lines 14–22) |
| A3 | Ablation does not isolate SSL vs DAG residual contributions | Mandates a **2×2 factorial**: (1) scratch no-DAG, (2) scratch + DAG, (3) SSL no-DAG, (4) SSL + DAG full — same split and training budget; plus entity/edge ablation **Task-only → Task+Resource → Task+Resource+Shift** (lines 24–32) |
| A4 | Criticality Index derived from a precedence forward/backward pass, incompatible with resource-constrained scheduling | Requires resource-feasible schedules per Monte Carlo realisation (SGS or solver) for criticality; otherwise terminology must be narrowed to "precedence-based stochastic criticality" (lines 34–42) |
| A5 | "Exactness" claim after CI-guided pruning is out of scope | Pruning activities with CI < τ back to baseline can remove the global optimum; CP-SAT is exact **only on the reduced model**. Demands paired Full CP-SAT vs CI-guided CP-SAT with objective, best bound, optimality gap, runtime, branches/conflicts, % modes pruned (lines 44–52) |
| A6 | Optimization contribution demonstrated on essentially one instance | The predictive half uses 88 projects but the CP-SAT/pruning half is illustrated on `C2011-07` alone; requires **≥20 instances if feasible, minimum 10–15**, with small/medium/large and varying resource contention, same solver settings and time limits (lines 54–62) |
| A7 | No statistical validation of predictive comparisons | "Delay MAE differences between proposed HGT, HGT scratch and GCN are smaller than the fold standard deviation" — paired project-level (preferred) or paired fold-level tests, 95% CI, effect size, bootstrap/Wilcoxon (lines 64–72) |
| A8 | Beta-PERT calibration, MC convergence and dependence assumptions unchecked | The constants **0.5, 0.2, 0.3** are heuristic; `Nmc = 10,000` has no convergence evidence; duration samples assumed independent although shocks may correlate. Requires sensitivity on calibration + τ, convergence over **Nmc ∈ {1k, 2k, 5k, 10k}** for CI/P80/P95, and an explicit correlated-disruption limitation (lines 74–82) |
| A9 | Execution modes, units and scheduling terminology inconsistent | "Mode 4" is called *Hybrid Fast-Tracking* but is overtime + resource augmentation (that is not fast-tracking); resource-augmentation formula needs dimensional/productivity checking; overtime limit is cited as **4 h/day in one place and 2 h/day in another**; CI thresholds **0.2 / 0.7 / 0.8** lack stated purpose (lines 84–92) |
| A10 | Baseline set is not obviously fair | Static PERT sits in the same prediction table as RF/MLP/GCN/HGT with no formal mapping from PERT to α̂ᵢ/δ̂ᵢ; recommends either defining that mapping or moving PERT to a schedule-risk baseline group, and adding at least one relation-aware graph baseline (e.g. R-GCN) (lines 94–102) |

### The minimum re-run matrix (§2)

Mandatory rows: main benchmark (RF/MLP/GCN/**R-GCN**/HGT scratch/Proposed with MAE,
MAPE/tolerance accuracy, 95% CI, effect size); the 2×2 SSL × DAG ablation; Monte Carlo
convergence (1k/2k/5k/10k); threshold/calibration sensitivity (τ and the Beta-PERT
constants, measuring runtime, gap, risk and rank stability); Full vs Guided CP-SAT on
paired instances (runtime, objective, bound, gap, branches/conflicts); scalability over
≥10–20 instances with small/medium/large representation. "Recommended" only: the
entity/edge heterogeneity ablation (Task-only → +Resource → +Shift). The `C2011-07`
case study is the one row explicitly **kept** as-is (lines 104–150).

### The claim-rewrite table (§4) — directly actionable wording

- "preserving mathematical completeness / exactness" → *"CP-SAT solves the reduced model
  exactly; empirical comparison quantifies the solution-quality trade-off relative to the
  full model."*
- "superior stochastic delay prediction" → *"achieved lower mean delay MAE; paired
  statistical results are reported to assess robustness."*
- "precise probability that an activity falls on the critical path" → *"empirical
  criticality estimate under the specified stochastic scheduling assumptions."*
- "dramatically accelerating solver convergence" → *"reduced median runtime by X% across
  Y instances, with Z% median objective gap."*
- "fast-tracking" → *"hybrid crashing / hybrid acceleration."*
- "real-world operational disruptions" (if δ is synthetic/derived) → state the true source.

### Honest assessment of the document's epistemic weight

It supplies **no external empirical evidence and no thresholded effect sizes of its own**.
Its strongest concrete numeric claim about our results is a negative one: the predictive
MAE gaps are smaller than fold-to-fold dispersion (A7). Its value is that it is a
correctly-aimed, evidence-demanding checklist written against our own artefacts, and its
closing advice is a genuine scope recommendation: *"a narrow paper with good validity
usually has a better chance in rebuttal than a very broad framework with thin evidence"*
(line 225).

---

## 2. Concrete proposals

Six proposals, ordered by the memo's own priority (validity first, then evidence, then
the solver half). Each names where it lives in our codebase terms and how it is validated.

### P1 — Target provenance contract and a "degenerate vs informative" label audit for α, δ

**What to change.** Build the artefact A1 demands and make it executable, not prose: a
`dslib_field_map` table mapping every model feature and every target back to a DSLIB
sheet/column (the 18 task / 6 resource / 5 shift features, and the Risk Analysis sheet
for the 3-point estimates), with per-target `(raw variable, formula, units,
missing/outlier rule, provenance ∈ {observed, derived, synthetic})`. For δ, because the
delay target is the one most plausibly derived or simulated, publish the generator:
distribution family, parameters, seed, and the resulting marginal. Then add a
**two-population reporting split**: (a) the symmetric-majority subset where
E[duration_factor] = 1.0 exactly, and (b) the informative-dispersion subset. Report
accuracy/MAPE/MAE **separately** for each, and add a trivial reference row — the constant
predictor E[α] = 1.0 — evaluated on subset (a).

**Where.** `data` (primary), `evaluation` (secondary).

**Expected effect.** Converts our headline "within-10% accuracy on duration_factor" from a
model result into a demonstrable property of the label construction: on the symmetric
subset the constant predictor will match or beat the HGT, which is the honest and
defensible statement. Symmetrically, it isolates the ~13% informative-dispersion
activities as *the only place where a learned model can be shown to add value*, so the
one genuinely publishable predictive result becomes measurable instead of being diluted.

**Effort:** low–medium. **Risk:** low technically, high optically — headline accuracy
numbers will drop once the degenerate mass is honestly attributed.

**Validation.** Reproduce Table 2 restricted to each population; assert that subset (a)
accuracy is reproduced by the constant predictor to within noise; assert that any claimed
model gain survives **only** on subset (b); ship the target-regeneration script so a third
party can rebuild α and δ from DSLIB.

**Addresses:** W1 (directly — it is the measurement instrument that proves the degeneracy),
W5 (isolates the 13% informative subset), W2 (reframes the R² ≈ 0.02 delay result as
"model ≈ constant on a near-constant target" rather than a bare failure).

---

### P2 — Nested project-level validation for Phase 0 SSL, LP-FT and head selection

**What to change.** Lock the protocol A2 demands. Outer loop: keep graph-level
leave-one-project-out (our current 10-fold; the memo's "5-fold" is a description of an
earlier draft — the fold count must be stated once and used consistently). Inner loop:
carve a **project-level** validation split out of the training projects (10–20% of them,
never nodes), and use it for (i) Phase-0 MAE early stopping, (ii) LP-stage and FT-stage
early stopping, (iii) hyperparameter/threshold selection. Critically, **replace the
current Phase-0 validation scheme**, which draws its validation set from *within the
masked set*: masked nodes from the same projects that also supply training masked nodes
leak project-level structure (schedule templates, calendar, resource profile), so the
early-stopping signal is not independent and the selected epoch is chosen by a leaky
criterion. Fit all fold-level standardisation, imputation and any threshold on training
projects only (we already claim fold-isolated standardisation — this makes it auditable),
freeze and publish the seed, and emit per-fold train/val/test project and activity counts.

**Where.** `ssl` (the Phase-0 split and early stopping), `predictive` (LP-FT stage
selection), `evaluation` (protocol reporting).

**Expected effect.** Removes the most likely explanation for the confusing SSL ablation
(W4): if Phase 0 early-stopped on a leaky/clipped validation loss, the pretrained encoder
can be selected at a bad epoch, producing the "SSL variant *worse* than from scratch"
result. Under a clean project-level validation split the SSL comparison becomes
interpretable — either a real small gain appears, or a clean null result is reportable.
It also makes the ~0.02 delay R² trustworthy rather than possibly optimistic.

**Effort:** medium (touches the SSL train loop and the CV driver). **Risk:** medium —
results will be re-run and may get slightly worse; the SSL-no-benefit finding may survive.

**Validation.** Run the 2×2 ablation (P3) under **both** the old and the new protocol and
report the delta in delay MAE and in the SSL-vs-scratch gap. If the sign of the SSL effect
flips, the old protocol was the cause. Add an assertion test that the scaler statistics are
computed from training projects only, and a leakage test that no project ID appears in both
train and validation.

**Addresses:** W4 (primary — gives a falsifiable explanation and a clean re-test),
W2 (quantifies how much of the reported number was selection-driven).

---

### P3 — The 2×2 SSL × DAG factorial plus a heterogeneity ablation, with paired statistics

**What to change.** Run the exact four variants A3 names — (1) HGT scratch no-DAG,
(2) HGT scratch + DAG residual, (3) HGT + SSL pretrain no-DAG, (4) HGT + SSL + DAG (full)
— under one shared split and one shared training budget (same epochs/hyperparameters, no
per-variant tuning), reporting mean ± SD across folds. Then run the entity/edge ablation
**Task-only → Task+Resource → Task+Resource+Shift**. Evaluate with the paired statistics
A7 demands: per-project paired deltas on delay MAE and duration MAE, bootstrap 95% CI and
a Wilcoxon signed-rank test, plus an effect size (Cliff's δ or d_z), and raw per-project
errors archived. Enforce the memo's rule mechanically: each row in the ablation table may
differ from its neighbour in **exactly one factor**, and "outperforms" may be written only
where the paired CI excludes zero.

**Where.** `predictive` (DAG residual branch, gating MLP), `ssl` (pretraining on/off),
`evaluation` (the paired test harness and reporting).

**Expected effect.** Two concrete outcomes. First, the DAG predecessor residual gets its
own rows: currently it can only be defended against a GCN/HGT-scratch baseline, which the
memo explicitly rejects as a substitute (line 32). Second, the shift ablation is very
likely to reproduce W3 (62/88 projects Mon–Fri 8h, near-empty holiday lists) and give us
licence to **delete the shift node type and its two edge types** — a smaller graph with
fewer parameters on a 4,732-activity dataset, which should reduce variance even where it
does not raise the mean. Similarly, if Task+Resource matches Task+Resource+Shift, we can
simplify the HGT to a 2-node-type schema and say so with evidence.

**Effort:** medium. **Risk:** low–medium — the risk is a null result on the DAG residual
and on SSL, which is a scope reduction rather than a technical failure.

**Validation.** Pre-register the four comparisons before running; require that the paired
95% CI excludes zero before any word like "outperforms"/"improves" is used; if the CI
includes zero, downgrade the abstract/contribution text to "numerically lower"
(the memo's own rewrite rule, line 181).

**Addresses:** W4 (direct isolation of SSL), W3 (direct test of whether the shift entity
earns its place), W2 (a like-for-like relation-aware baseline comparison rather than a
mean-only comparison against a constant).

---

### P4 — Resource-aware stochastic criticality, and a Full-vs-Guided CP-SAT benchmark that measures the pruning price

**What to change.** Three coupled edits to the optimization half.
(a) **Criticality definition.** Today CI comes from a stochastic forward/backward pass on
the precedence network, while the problem is resource-constrained. Within each Monte Carlo
realization, construct a *resource-feasible* schedule (serial SGS, or a short time-limited
CP-SAT call) and derive criticality/sensitivity from that feasible schedule. If a cheaper
route is chosen, rename the quantity throughout to "precedence-based stochastic
criticality" and drop any claim that it identifies resource-constrained bottlenecks.
(b) **Pruning price.** On the instances where full CP-SAT still solves to proven
optimality, run paired Full vs CI-guided CP-SAT at identical time limits and report, per
instance: objective, best bound, optimality gap, runtime, branches/conflicts, and the
percentage of modes/variables pruned. Replace every "preserving mathematical
completeness/exactness" statement with the memo's reduced-model wording (line 178).
(c) **Benchmark breadth.** Replace the single-instance demonstration
(`C2011-07`) with 10–20+ DSLIB instances spanning small/medium/large and different degrees
of resource contention, selected by a stated rule before inspecting results; aggregate with
median/IQR or mean±SD.

**Where.** `solver` (criticality computation, pruning rule, CP-SAT harness),
`evaluation` (benchmark table, gap metrics).

**Expected effect.** This is the change with the highest chance of invalidating or
validating the headline optimization claim. The current regret figure is measured against
proven *unpruned* optima, which is the right instinct, but if the pruning rule itself is
precedence-derived while the schedule is resource-constrained, then the modes being pruned
back to baseline are not guaranteed to be the irrelevant ones, and the reported "regret"
may understate the true loss. Resource-aware CI makes the pruning defensible; the
full-vs-guided paired table turns "dramatically accelerating solver convergence" into an
actual two-number trade-off (X% median runtime reduction at Z% median objective gap).
Multi-instance evaluation also removes the single most obvious rejection argument.

**Effort:** high. **Risk:** high — the current CI-guided results may not survive, and
proven optimality on full instances may be unattainable for the large ones, which itself
must then be reported as a scalability limit rather than hidden.

**Validation.** Paired per-instance table with solver status; verify that guided solutions
are never *better* than the proven full optimum (a bug detector); τ sensitivity sweep with
rank stability of the Pareto frontier; confirm the reduced-model exactness wording appears
everywhere the word "exact" previously did.

**Addresses:** none of W1–W5. This is a validity repair to the optimization half and is
orthogonal to the known predictive weaknesses — worth stating plainly so it is not
mistaken for progress on W1–W5.

---

### P5 — Uncertainty calibration: Beta-PERT constant sensitivity, MC convergence, and correlated (non-independent) disruptions

**What to change.** Give the stochastic layer the treatment A8 demands, and go one step
further than the memo by making dependence a first-class modelling choice.
(i) Sensitivity analysis over the three Beta-PERT calibration constants (currently
0.5 / 0.2 / 0.3, described as heuristic) and over the pruning threshold τ; report the
rationale or the calibration procedure that produced the chosen values.
(ii) Convergence evidence for the CI / P80 / P95 estimates over
Nmc ∈ {1k, 2k, 5k, 10k} with convergence curves, so that "10,000 samples" is justified
rather than asserted.
(iii) Replace independent per-activity duration sampling with a **shared-shock** model: a
project- or phase-level risk factor (or a Gaussian/rank copula) with a tunable correlation
ρ, sampled with common random numbers / Latin hypercube across compared configurations so
that variant comparisons are variance-reduced rather than confounded by MC noise. This is
the natural home for the memo's "some shocks may cause correlation" caveat (line 78), and
it changes the tail structural property that currently makes the whole risk half additive.

**Where.** `data` (how the 3-point estimates are turned into samples), `solver`
(CI/P80/P95 and the risk dimension of the time-cost-risk trade-off), `evaluation`
(sensitivity and convergence reporting).

**Expected effect.** Two things the current design cannot express. First, if shocks are
correlated, P95 makespan and tail risk move in ways independence forbids, so the Pareto
frontier's risk axis is currently optimistic — this is a substantive modelling change, not
cosmetics. Second, a project-level shock component supplies dispersion at the *project*
level, which is exactly the level where informative dispersion is sparse (only ~13% of
activities are genuinely informative): the project-level factor can carry risk that cannot
be attributed activity-by-activity. Common random numbers additionally stop the ablation and
Pareto comparisons from being decided by Monte Carlo noise.

**Effort:** medium–high (sampling layer plus re-running every frontier). **Risk:** medium —
frontiers and reported risk numbers will change, and the change may be in the
uncomfortable direction (worse tails).

**Validation.** Convergence curves for CI/P80/P95 at the four Nmc settings; sensitivity
plots for the three calibration constants and τ; Pareto-frontier rank stability across
ρ ∈ {0, 0.2, 0.5}; report the independent case as ρ = 0 so the old result remains a
special case of the new model.

**Addresses:** W5 (dispersion is relocated to a level the data can actually support, rather
than being demanded from 13% of activities), W1 in part (correlated shocks break the
symmetry that makes E[α] = 1.0 trivially correct, so the target stops being degenerate by
construction — though the underlying DSLIB label values are unchanged, so this is a
partial address only).

---

### P6 — Mode formalisation: rename, re-derive the productivity model, unify units and thresholds

**What to change.** A9's consistency repair, done as a table rather than as prose. For each
crashing mode — including the misnamed "Mode 4 Hybrid Fast-Tracking" — publish a row with
the duration equation, the cost equation, the resource change, the assumptions and the
units. Rename Mode 4 to **hybrid crashing / hybrid acceleration** (overtime plus resource
augmentation does not overlap activities, so it is not fast-tracking). Replace the
mechanical addition of heterogeneous resources with a per-resource-type productivity model
(diminishing returns and/or a bottleneck formulation), because summing resources with
different units is dimensionally meaningless. Resolve the overtime inconsistency
(**4 h/day vs 2 h/day** in different places) to a single stated limit and propagate it.
Give each CI threshold (0.2 / 0.7 / 0.8) an explicit purpose and verify it against the
resource-aware CI from P4.

**Where.** `solver` (mode definitions and the crashing model), `data` (unit conventions in
the mode table).

**Expected effect.** This does not change model capacity; it changes whether the
optimization results mean anything. As written, the resource-augmentation term mixes
non-commensurable units and the overtime limit is ambiguous, so the reported mode
durations and costs are not uniquely determined by the manuscript. Fixing it makes
`C2011-07` reproducible and makes the Pareto frontier comparable across instances — a
precondition for P4's benchmark table.

**Effort:** low–medium (mainly re-derivation plus re-running the case study).
**Risk:** low technically; the frontier may shift qualitatively, which is itself the signal.

**Validation.** A dimensional-analysis/consistency checklist for every mode equation; a
parameter-consistency checklist across the whole manuscript (overtime, thresholds,
units); re-run the `C2011-07` Pareto frontier and report whether the frontier membership
changes under the corrected productivity model.

**Addresses:** none of W1–W5 directly. It is an internal-consistency precondition for the
optimization half.

---

## 3. Mapping to the known weaknesses

| | W1 label degeneracy | W2 HGT ≈ constant on delay | W3 shift nodes uninformative | W4 SSL no benefit | W5 only ~13% informative dispersion |
|---|---|---|---|---|---|
| **P1** target provenance + population split | **Direct** — proves the degeneracy is a property of DSLIB, not of the model | Partial — reframes R² ≈ 0.02 as parity on a near-constant target | — | — | **Direct** — isolates and measures the informative subset |
| **P2** nested project-level validation | — | Partial — removes selection-driven optimism | — | **Direct** — tests whether the SSL-worse result was a leaky early-stopping artefact | — |
| **P3** 2×2 factorial + heterogeneity ablation + paired stats | — | **Direct** — replaces mean-only comparison with paired CI/effect size | **Direct** — decides whether the shift entity stays | **Direct** — isolates SSL from DAG residual | Indirect — reports variance honestly per fold |
| **P4** resource-aware CI + Full-vs-Guided + ≥10 instances | — | — | — | — | — |
| **P5** calibration sensitivity, MC convergence, correlated shocks | Partial — correlated shocks break the symmetry that makes E[α] = 1.0 trivially right | — | — | — | **Direct** — project-level shock carries dispersion the activities cannot |
| **P6** mode/unit formalisation | — | — | — | — | — |

**Coverage:** all five weaknesses are touched — W1 (P1, partly P5), W2 (P1, P2, P3),
W3 (P3), W4 (P2, P3), W5 (P1, P5). **W3 and W4 are the two where this document is most
likely to change an actual conclusion**, because both are decided by a clean ablation that
we can run cheaply.

**Not addressed at all:** no proposal here raises the predictive ceiling. Nothing in this
documents adds signal to a task-level duration or delay target. P4 and P6 are entirely
outside W1–W5 (they repair the optimization half's validity and internal consistency).

---

## 4. Verdict for THIS project

**Verdict: HIGH.**

**Why.** This is not a paper we would mine for a technique — it is a review of *our own*
artefacts by an adversarial reader, and it is unusually well aimed: A1 attacks exactly the
label-construction issue behind W1, A3 prescribes the precise 2×2 factorial that W4 needs,
A4/A5/A6 attack the pruning claim where our measured "regret against proven unpruned
optima" is only meaningful if the criticality definition matches the scheduling model, A7
supplies the statistical instrument that turns W2 from an embarrassment into an honest
parity finding, and A8 opens the one genuinely new modelling direction available to us
(correlated shocks / project-level risk), which is also the only route to giving W5's
sparse dispersion somewhere to live. Cost is low relative to payoff: P1, P3 and P6 are
mostly re-running analyses we already have code for, and P3 in particular can either
delete two node types and two edge types (a simpler, better-conditioned HGT) or justify
keeping them. Its closing advice — narrow to one contribution with solid evidence rather
than keep every module with a single case study — is the correct strategic read of this
system.

**What it CANNOT help with.** It cannot improve predictive accuracy. It offers no new graph
architecture, no better SSL objective, no new feature source, no additional label
information. Specifically: it cannot make E[duration_factor] = 1.0 non-degenerate (W1) —
only the underlying DSLIB label data or a different target definition could; it cannot make
the shift entity informative when 62/88 projects are Mon–Fri 8h with near-empty holiday
lists (W3) — the best it can do is license deleting it; it cannot manufacture activity-level
dispersion (W5). It has no external baselines, no reported effect sizes of its own, and,
being a memo about our draft rather than a peer-reviewed method, it carries no independent
evidence for any of its recommendations. Every proposal above therefore buys **validity,
claim discipline and scope clarity — not performance.** If the goal is a higher R² on
delay, this document is not the source; if the goal is a paper whose conclusions survive
review, it is close to the complete worklist.

**Recommended execution order** (the memo's own, and I agree): P1 target provenance and
population split → P2 protocol lock → P3 2×2 + heterogeneity ablation with paired tests →
P4 resource-aware CI and the full-vs-guided multi-instance benchmark → P5 calibration,
convergence and correlated shocks → P6 mode/unit formalisation → then rewrite
Abstract/Contributions/Conclusion so they contain only claims the new tables support.
