# PSPLIB — A Project Scheduling Problem Library
Kolisch, R. & Sprecher, A. (1996). *Manuskripte aus den Instituten für Betriebswirtschaftslehre der Universität Kiel*, No. 396.

## Theme / what the paper contributes

This is not a modelling or learning paper. It is the **benchmark-infrastructure paper** that defined how the resource-constrained project scheduling community measures algorithmic progress, and it is the origin of the "PSPLIB/PSLIB" name your dataset invokes. Four contributions matter for us.

**1. A formal MMRCPSP model with three resource categories.** The LP uses binary variables `x_jmt` ("activity *j* performed in mode *m* and completed at end of period *t*") with constraints (1)–(6): assignment (2), precedence (3), per-period renewable capacity (4), total nonrenewable consumption (5). The paper distinguishes **renewable** (per-period, constant availability — "manpower, machines, fuelflow and space"), **nonrenewable** (total-project budget — "money, energy and raw material"), and **doubly constrained** resources, noting the third can be folded into the first two. Crucially it states the problem is NP-hard, and that **"if |N| > 1, then the feasibility problem (1)–(6) is already NP-complete"** — i.e. just finding a feasible mode assignment under nonrenewable budgets is itself hard.

**2. Mode coupling makes instances infeasible, and infeasible instances were deleted.** §4: "due to mode-coupling via resource constraints, some of the multi-mode instances do not have a feasible Solution… Infeasible instances detected so far have been removed from the instance sets."

**3. A parametrised generator (ProGen) and a designed experiment, not a sample.** Instance sets are a **full factorial design** over network complexity `NC ∈ {1.5, 1.8, 2.1}`, resource factor `RF ∈ {0.25,0.5,0.75,1.0}`, resource strength `RS ∈ {0.20,0.50,0.70,1.00}` with **10 replications per cell** → 480 instances per single-mode set (J30, J60); 25 multi-mode sets (J10…N3) with up to 640 instances each. Two definitions are directly reusable as features: **resource strength** `RS^r` is a convex combination of a minimum availability `K^min` (the lowest level allowing resource feasibility) and a maximum `K^max` (peak usage of the resource-dependent earliest-start schedule), so **RS = 1 means the resource constraint is non-binding**; **resource factor** `RF^r` is the average portion of resources actually used/consumed.

**4. Proven optima and a maintained best-known table.** All sets except J30 were "optimally solved with the branch-and-bound procedure presented in [30, 31]"; J30 was heuristically solved with a 60-second truncated B&B and a local search [15]. J30 single-mode optima came from Demeulemeester & Herroelen [6] at **33.68 s average**. Reported heuristic deviations are the calibration reference: worst-case-slack rule **4.27 %** vs LFT **4.83 %**; Kolisch & Drexl adaptive search **0.71 %**; Naphade et al. local search **0.28 %**; multi-mode J30 truncated B&B reaches only **30.84 %** above the precedence-based lower bound with **519/640** feasible solutions, and Kolisch & Drexl get **550/640** at **21.01 %** deviation.

Also useful: the network is **acyclic, numerically labelled** (an activity always has a higher label than its predecessors), with a **single source and single sink**, both dummy zero-duration single-mode activities; time windows `[EF_j, LF_j]` are computed by forward/backward recursion using minimal durations. The paper explicitly offers **no stochastic durations, no time–cost trade-off** (except citing Ahn & Erenguc's separate crashable-mode work), **no shift/calendar modelling** (per-period availability is "assumed as constant"), and instances of only 10–60 activities.

## Concrete proposals

### P1. Replace feature-masking SSL with *structural* pretext tasks (masked mode-sets)
**What to change.** Phase 0 currently masks task nodes by setting the 18 features to 0 (rate 0.25) and reconstructs them with Smooth L1. Reconstructing features that are largely deterministic functions of a handful of generator parameters is a near-trivial pretext task — that is a plausible reason one SSL variant was *worse* than from scratch. Replace/augment it with targets the model cannot guess from constants: (a) mask a whole activity's **mode set** (the crashing alternatives that the CP-SAT half actually chooses among) and predict the number of modes and the resource-vector sums; (b) mask **resource-consumption edges** (`task,uses,resource`) and predict total nonrenewable consumption; (c) predict the project-level generator parameters itself, in the spirit of `NC`, `RF`, `RS` — the paper's own instance-characterisation vector.
**Where.** ssl
**Expected effect.** A pretext task with actual residual entropy; should fix the observed "SSL gives no benefit / hurts" outcome rather than merely retuning it.
**Effort.** medium. **Risk.** medium (targets must exist in DSLIB; if per-mode resource consumption is absent, (a)/(b) must be derived from the Risk Analysis sheet).
**Validation.** Compare from-scratch vs old-mask vs new-mask on identical folds; report the *pretext* val loss alongside downstream R²/delay, and check that the new task's loss is not saturated within a few epochs.

### P2. Parameter-cell-aware evaluation: stratify folds and metric reporting by generator cell
**What to change.** With only 88 projects, 10-fold graph-level leave-one-project-out CV is close to noise, and every reported aggregate is dominated by whichever parameter cell is most populated. The paper's design gives the template: define cells over a small set of instance parameters (for DSLIB: profile type, mode count, resource factor, resource strength proxy), then **stratify folds by cell and report per-cell metrics plus a cell-balanced macro average** rather than a single pooled number. Add a leave-one-cell-out variant to quantify distribution shift.
**Where.** evaluation
**Expected effect.** Separates "the model is near-constant" from "the metric is averaging over cells where the target is constant by construction"; makes gains attributable and honest.
**Effort.** low. **Risk.** low.
**Validation.** Re-report all existing numbers as pooled vs cell-balanced; a proposal only counts as an improvement if it wins on the cell-balanced macro average, not just pooled.

### P3. Mode-feasibility presolve before the epsilon-constraint sweep
**What to change.** The solver prunes modes with a Criticality Index, but the paper shows the binding difficulty is **mode coupling under total (nonrenewable) budgets**, and that feasibility alone is NP-complete for ≥2 such resources. Add a presolve: per project, compute for each activity the set of modes that can coexist with *minimum feasible consumption of all other activities*; drop provably infeasible mode combinations; if the reduced problem has no feasible mode assignment, mark the instance infeasible-in-this-model and exclude it (exactly the library's own policy of deleting infeasible instances rather than reporting spurious regret). This both speeds up the Pareto sweep and prevents comparing against an infeasible reference.
**Where.** solver
**Expected effect.** Smaller CP-SAT search space on multi-mode projects; removal of mathematically infeasible "Pareto points"; faster frontier generation.
**Effort.** medium. **Risk.** low–medium (presolve must be conservative; an over-aggressive relaxation silently cuts true optima).
**Validation.** On instances small enough to brute-force the mode-combination space, confirm the presolve never excludes a feasible combination and that the frontier is unchanged; report pruning ratio and solve-time delta.

### P4. Resource-strength / resource-factor hardness features and hardness-stratified reporting
**What to change.** Compute the paper's two exact constructs per project on DSLIB data: `RS` (availability as a convex combination of the feasibility-minimum and the peak of the resource-dependent earliest-start schedule, so **RS ≈ 1 ⇒ resources non-binding**) and `RF` (average portion of resource types actually used). Feed them in as project-level features and use them to split the error analysis into resource-binding vs precedence-dominated subsets.
**Where.** data (feature engineering), consumed by evaluation
**Expected effect.** Exposes whether the near-constant baseline reflects a metric artefact or a genuine prevalence of non-binding projects; explains the concentration of informative dispersion. Directly supports the paper's own finding that exact-solver CPU time is **negatively correlated with `RS` and positively with `RF`** — the same axes should govern where prediction is hard.
**Effort.** low–medium. **Risk.** low (definition must be adapted: DSLIB has no explicit mode sets, so `K^min`/`K^max` need a proxy).
**Validation.** Correlation between `RS`/`RF` and per-project model error; report whether accuracy-within-tolerance on `duration_factor` collapses to 1.0 exactly on the `RS ≈ 1` subset.

### P5. Audit effective dimensionality of the 29 features before adding more architecture
**What to change.** The paper varies **five** parameters (`J`, `|R|`, `NC`, `RF`, `RS`) to generate an entire library; several feature families are strongly coupled by construction. Run a variance/correlation audit on the 18 task + 6 resource + 5 shift features: effective rank, redundancy clusters, and how much variance is explained by a few generator-like factors. Then merge or drop the redundant blocks — particularly the shift block, which is structurally uninformative here because the paper's model assumes **constant per-period availability** and has no calendar concept at all.
**Where.** data (with immediate architectural consequence: remove the `shift` node type and its two edge types)
**Expected effect.** A 3-node-type HGT reduces to 2 node types / 3 edge types; less parameters to overfit on 88 projects; a defensible explanation for why the constant baseline is hard to beat.
**Effort.** low. **Risk.** low–medium (dropping shift nodes must be justified by the audit, not assumed).
**Validation.** Ablation with the shift type removed on identical folds; report parameter count, per-fold variance, and whether the effective-rank finding predicts the observed ablation results.

### P6. Proven-optimal subgraph certificates to extend the regret baseline
**What to change.** Regret is currently measured only against **proven unpruned optima**, which is credible but limited to small cases — mirroring PSPLIB, where J30 needed heuristic best-knowns while J10/J20 were solved to optimality. Push the frontier: CP-SAT on precedence-closed sub-blocks of ≤ ~30 activities to proven optimality, aggregate a "share of activity-time under a proven-optimal certificate" statistic, and report regret only over the proven share. The paper's own numbers give the sanity reference (30.84 % / 21.01 % deviations for multi-mode heuristics vs 0.28–0.71 % for single-mode).
**Where.** evaluation (with solver support)
**Expected effect.** A regret metric with a stated coverage denominator instead of an unknown-bias subset; sub-block time-window recursion also yields tighter mode pruning.
**Effort.** medium. **Risk.** medium (sub-block optima do not compose into whole-project optima — must not be reported as one).
**Validation.** Compare sub-block optima against full-project optima wherever both are computable; verify the certificate share is stable across folds.

## Which weaknesses are addressed

| Weakness | Addressed by | How |
|---|---|---|
| **W1** duration_factor degenerate (85 % exactly 1.0) | P2, P4, P5 | Cell-stratified and RS-stratified reporting isolates the exactly-1.0 subset; P4 predicts it from non-binding resource strength; P5 shows the label is a low-dimensional artefact |
| **W2** HGT ≈ constant baseline | P1, P5 | A harder pretext task (P1) and removal of uninformative/over-parameterised structure (P5) are the two levers left once the target is admitted to be weak |
| **W3** shift nodes uninformative | P5 | Directly: audit, then delete the shift node/edge types; the paper's constant-availability model is the theoretical justification |
| **W4** SSL ablation gave no benefit / hurt | P1, P2 | Replaces the near-trivial feature-reconstruction pretext with structural prediction, and measures it on cell-balanced macro metrics so a real gain cannot hide in a pooled average |
| **W5** only ~13 % of activities informatively dispersed | P2, P4, P6 | Locates *where* the 13 % live (resource-binding cells), reports metrics on that subset, and confines regret to certified regions |

**Not addressed:** W1's root cause (DSLIB's own profile prevalence) is a data property; no proposal here changes the label distribution — P2/P4 only stop the metric from hiding it.

## Verdict for THIS project: **medium**

**Why it is worth using.** PSPLIB is the shared reference frame for the exact half of this system and supplies three things this project currently lacks: (i) a **principled definition** of resource strength and resource factor as computable per-project quantities, which is precisely the axis that separates degenerate from informative projects in your data — an unusually good match to W1/W5; (ii) the **designed-experiment mindset** (full factorial cells, 10 replications per cell, cell-level reporting) that your 88-project setup badly needs in place of pooled leave-one-project-out aggregates; (iii) the authoritatively stated **feasibility trap of mode coupling under nonrenewable budgets**, plus the library's own remedy of deleting infeasible instances — directly actionable for a CP-SAT Pareto sweep that reports regret.

**Why not high.** Nothing in the paper touches stochastic durations, three-point estimates, uncertainty propagation, or risk — the paper's model is deterministic, single-objective makespan minimisation with **constant** per-period resource availability. It cannot validate your uncertainty head, your PERT baselines, or your fallback probability.

**What it CANNOT help with.** (1) Any stochastic or distributional claim: three-point optimistic/most-probable/pessimistic estimates, `expected_delay`, `uncertainty_sigma`, calibration and skill scores against PERT have no analogue here. (2) The time–cost trade-off itself: crashing is only cited as external related work (Ahn & Erenguc [1, 2]), never formulated, so the epsilon-constraint Pareto frontier and the cost side of the trade-off get no guidance. (3) Shift/calendar modelling — explicitly excluded, so it cannot rescue the shift node type; it only justifies removing it. (4) Scale: 10–60 activities vs your 4,732; nothing transfers to your instance sizes. (5) Realism: instances are synthetic generator output, not real construction/IT projects, so it offers no evidence about the real-data generalisation your DSLIB evaluation depends on. (6) Learning methods: the paper predates any ML content; it supplies benchmarks and diagnostics, never architectures or training objectives.
