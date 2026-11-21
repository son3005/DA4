# Paper analysis — Yuan, Han, Su, Liu & Song (2018), *A Dynamic Scheduling Method for Carrier Aircraft Support Operation under Uncertain Conditions Based on Rolling Horizon Strategy*

**Source:** *Applied Sciences* **8**(9):1546, MDPI, 3 Sep 2018, doi:10.3390/app8091546, 23 pp., CC BY.
**Extraction:** `A_Dynamic_Scheduling_Method_for_Carrier_Aircraft_Support_Operation_under_Uncerta.txt` (1808 lines). Citations below are given as `L<line>` into that extraction, plus the paper's own equation/table numbers.

---

## 1. Theme — what the paper actually contributes

The paper takes **carrier-aircraft pre-flight support on a flight deck** and formulates it as a **multi-resource-constrained multi-project scheduling problem (MRCMPSP)**, i.e. a multi-project RCPSP with three distinct resource classes, then attacks the *dynamic* version of it with a **rolling-horizon (RH) rescheduling policy** driven by a **dual-population genetic algorithm (DPGA)**. Four contributions:

**(a) An integer-programming model with a three-class resource taxonomy** (L285–400). Sets, parameters and decision variables at L286–321; objective `Min F = min(Cmax)` at Eq (1), L326. Precedence is Eq (4), `S_ij ≥ S_ih + d_ih`. The resource classes are kept separate and this is the most reusable part of the formulation:

- **Renewable, per-crew-type capacity:** Eq (7) `Σ_i Σ_{j∈J(t)} rp_ijk ≤ |Lp_k|` (mechanics, avionics, special-equipment, ordnance crews; counts `|Kp1|=8, |Kp2|=6, |Kp3|=8, |Kp4|=6`, L889).
- **Renewable, per-station capacity:** Eq (8) `Σ re_ijk ≤ |Lr_k|` (power/oil/hydraulic/nitrogen/oxygen stations; `|Kr1|=8, |Kr2|=6, |Kr3|=5, |Kr4|=5, |Kr5|=5`, L897–899).
- **Operational-space exclusivity:** Eq (6) `Σ_{O_ij∈I_it} rs_ijk ≤ 1` for `k ∈ Ks` — a *mutual-exclusion* constraint: four cockpit inspections cannot overlap (L229–230, L885–886).
- **Non-renewable / consumable capacity:** Eq (9) `Σ rw_ijk ≤ |Lw_k^t|`, with `Kw = [6, 5, 2, 4, 2]` (L907).
- **Coverage constraints:** Eq (12) plus Table 1 (L908–993) give, for every station type, the *explicit set of aircraft it is allowed to serve* — e.g. aircraft 1 is servable only by station 1 of each type, aircraft 12/13 by station 8/6/5/5/5. A station is *not* a fungible pool; it is a pool with a coverage set.
- **Assignment equalities:** Eqs (10)–(11) tie allocated units to demand exactly.

**(b) A dynamic rescheduling model whose second objective is *schedule stability*, not cost** (L401–424). Eq (13):

```
δ = min Σ_{i∈I} Σ_{j∈J_i*} | D*_ij − D_ij |
```

where `J_i*` is the **set of incomplete activities** (L290–291: "including the affected activities in the same time window and activities that start after a disruption ends"), `D_ij` the baseline start time and `D*_ij` the recovery start time. Note what this is: a **frozen-prefix / non-anticipativity constraint** (committed work is fixed) plus a **total-absolute-deviation penalty** on everything still movable. The objective is lexicographic: makespan first, then δ (L420–424).

**(c) A periodic + event-driven rolling-horizon policy** (Section 3, L425–584, Algorithm 1 at L557–584). Inspired by RH predictive control. Baseline schedule first (Step 1), then periodic windows roll forward (Step 2, Fig. 2a), event-driven windows open at each disruption (Step 3, Fig. 2b), and a stoppage rule ends the roll (Step 4). The event-driven arm is explicitly *improved* over textbook trigger-on-any-deviation: L455–458 — "The traditional event-driven dynamic scheduling strategy makes it easy to ignore the condition that the schedule can buffer partial disturbance and produce unnecessary rescheduling. The event-driven strategy is improved by building a profit and loss model as seen in Equation (13)." Disruption taxonomy: **machine breakdown, operator downsizing, tasks added/changed/removed, duration deviation** (L446–448, L278–281).

**(d) DPGA with a two-dimensional activity-list chromosome, left/right populations and a dual schedule generation scheme** (Section 4, L590–857). Chromosome `X = [(aircraft i, activity j), …]` (L634–638, Fig. 4). Decoding uses **SSGS** and **PSGS** with two priority rules: **MAPTF** (minimum accumulated processing time first) for crews and **MTPTR** (minimum total processing time remaining) for covering stations (L678–688). Fitness is a linear-ranking function (Eq 14, L694–698), selection is roulette (Eq 15). Crossover is one-point with a *repair* step that restores precedence feasibility (Steps 1–3, L715–736). Mutation is **adaptive in the population-diversity statistic** (Eqs 16–17, L800–819):

```
P_i = P_i^m − (P_i^m − P_i^n) · G_i / G_max ,   G_i = (1/N) Σ_n (C^n_max − C̄_max)²
```

Local search is a simulated-annealing pass inside each generation (Algorithm 3, L839–857). The left population schedules *right*-shifted and vice versa, so the two populations bound the schedule space from both sides (L602–604, L1320–1321).

### Headline reported numbers (all on a 2.4 GHz i5 / 4 GB RAM, MATLAB 2017a, L861–863)

| Result | Evidence |
|---|---|
| Instances: 5, 9, 13 carrier aircraft × ~16 activities (~208 activities max), 30 runs each, pop 50, 100 generations, p_c 0.8, p_m 0.2, LS p 0.1 | L1220–1236 |
| **DPGA beats GA/DE/Memetic on makespan, mean and variance at n=9 and n=13**; n=5 all tie at M=43. n=13: DPGA **M=64, A=68.28, Var=4.0213, CG=40** vs GA 69/73.44/5.182/67, DE 69/73.56/5.0236/72, Memetic 68/72.98/4.9045/52 | Table 3, L1237–1309 |
| **DPGA converges fastest**: CG 5/21/40 vs 6/61/67 (GA) at n=5/9/13 | Table 3 |
| **Window-size sweep** WS=15/20/25/30/35 min → rolls R=5/4/3/3/2, M=77/72/66/67/66 min, total time TT=93.91/104.31/**101.44**/109.16/106.89 s, per-window time AT=18.78/26.08/**33.81**/36.39/53.45 s; **WS=25 min selected** | Table 4, L1349–1417 |
| **RH costs a little makespan, buys a lot of compute**: n=13 no-roll M=65, TT=171.55 s → rolling M=66, TT=101.44 s (**+1.5 % makespan, −41 % compute**); n=9 TT 106.75→71.45; n=5 M 43→48 | Table 5, L1427–1477 |
| **Event-driven RH vs reactive rescheduling** (9 disruption cells: 1/2/series disruptions × n=5/9/13) | Table 6, L1530–1610 |
| ↳ **δ (instability) is 3–8× smaller for RH in all 9 cells**: e.g. n=13 two disruptions δ=**512** vs **2405**; n=5 series δ=**42** vs **526** | Table 6 |
| ↳ **TT is 1.3–4.3× smaller for RH in all 9 cells**: e.g. n=13 single disruption **77.07 s** vs **127.28 s** | Table 6 |
| ↳ **Makespan is roughly a wash, and reactive often wins**: reactive wins M in 4 cells (n=5: 43 vs 48, 45 vs 48, 48 vs 51; n=13 two-disruption 68 vs 69), RH wins 1, ties 4 | Table 6 |

The honest reading of Table 6 is the opposite of a slam dunk on the paper's own headline: **on makespan alone, reactive rescheduling is at least as good; RH wins on stability δ and on recovery compute.** That trade is the transferable finding.

---

## 2. What is and is not transferable to our system

Our system is: **stochastic *multi-mode* RCPSP with a time–cost–risk trade-off**, 88 DSLIB projects / 4732 activities, an HGT predictor over a 3-node/5-edge heterogeneous graph, a cascading decoder with a hurdle delay head and a σ head, masked-feature SSL, and a **CP-SAT** multi-mode solver with crashing modes, an **ε-constraint Pareto frontier**, **criticality-index mode pruning**, and a **regret metric against proven unpruned optima**.

Where this paper speaks directly:

- **Frozen-prefix + δ stability objective.** Our solver re-optimises whole projects. There is no committed/committed-vs-movable distinction and **no schedule-stability metric anywhere in our evaluation**. Eq (13) supplies both, and Table 6 proves δ is a *discriminating* axis (3–8× separation), not decoration.
- **Rolling-horizon decomposition.** Our regret metric is only computable where a proven unpruned optimum exists. RH is the citable mechanism for trading a small, *measurable* optimality loss for tractability (Table 5: +1.5 % M for −41 % TT), and gives a principled way to report quality on the large projects where the proven optimum is unavailable.
- **Window-size as a first-class evaluated hyperparameter.** Table 4 is a ready-made experimental protocol we have not run in any analogous form.
- **Structural SSL targets.** Eqs (4) and (12) + Table 1 establish that the binding information in this problem family is *relational* (precedence sets, coverage sets). Our SSL reconstructs 18 numeric features from a zeroing mask and validates inside the masked set — a much weaker pretext.
- **Priority-rule primal heuristics.** MAPTF/MTPTR (L680–683) are cheap feasibility generators usable as warm starts, upper bounds and gap certificates for the ε-constraint subproblems.

Where it does **not** speak:

- **No stochastic model at all.** Durations are deterministic: Eq (3) `E_ij = S_ij + d_ij`, and `d_ij` is a single scalar per activity (L308). Uncertainty enters *only ex post*, via assumption (iv) — "When disruptions occur in the operational process, the support time of the disruption activities becomes longer" (L880–882). There is no distribution, no expectation, no risk measure, no chance constraint, no 3-point estimate anywhere in the paper. DSLIB's optimistic/most-probable/pessimistic triples have no counterpart here. This is a *reaction policy*, not an *uncertainty model*.
- **No multi-mode, no cost.** There is no mode index `m` in the Sets list (L286–300), no mode decision variable (L318–321), and assumption (iii) explicitly fixes activities in static scheduling (L880). "Cost" in the paper means **completion-time earliness/tardiness cost**, never money — the objective contains no monetary term at all. So the paper offers **zero** leverage on our cost axis, our crashing modes, or our ε-constraint Pareto frontier. The authors admit this: future work should extend to "more developed dynamic scheduling methods for large projects and **multimodal** research" (L1636–1639).
- **Scale.** Max instance ≈ 208 activities and 13 aircraft (L1232–1234); TT up to 171.55 s. Ours is 4732 activities / 88 projects. The paper provides an argument for *why* to decompose; it provides no evidence that RH quality holds at our scale.
- **Modelling caveat.** Eq (9) caps non-renewable consumption *per period* (`|Lw_k^t|`) rather than cumulatively, which makes the "non-renewable" resources behave like renewable ones in different units (L904–907 concedes the totals are "unlimited"). Do not copy Eq (9) verbatim if DSLIB has genuine consumable budgets.

---

## 3. Concrete proposals

### P1 — Frozen-prefix rolling-horizon CP-SAT with an explicit δ (schedule-stability) objective, and use δ as a rescheduling trigger

**What to change.** Three coupled edits to the optimisation half:

1. At decision epoch `t`, partition activities into *committed* (`S_ij ≤ t`, frozen) and *movable* (`J_i*`, the analogue of Eq (13)'s incomplete set). Keep mode choice free only over `J_i*`; committed activities keep their realised start times and modes.
2. Add `δ = Σ_{j∈J_i*} |S*_ij − S_ij|` where `S_ij` is the pre-disruption baseline. Handle it as (a) a lexicographic second stage after the ε-constraint time/cost solve, or (b) a fourth ε-axis. Exact linearisation: `δ = Σ (a_j + b_j)` s.t. `S*_ij − S_ij = a_j − b_j`, `a,b ≥ 0`.
3. Adopt the paper's "profit and loss model" trigger (L455–458): **re-solve only if the predicted/observed deviation would exceed the schedule's buffered slack**; otherwise absorb it. Feed the HGT's `uncertainty_sigma` and `expected_delay` heads into that test.

**Where it lives:** solver (primary), evaluation (report δ alongside makespan/cost).

**Expected effect.** A currently unreported third axis on the frontier; on the paper's evidence expect δ reductions of roughly 3–8× versus full re-optimisation at comparable or better makespan (Table 6: 512 vs 2405, 42 vs 526, 504 vs 2419). Plus a measurable reduction in CP-SAT re-solve count from the trigger, which converts `uncertainty_sigma` — currently judged only by R2 — into an instrumentally scored head.

**Effort:** medium. **Risk:** medium — δ is in minutes and its scale is project-dependent, so it must be normalised (e.g. δ / Cmax or δ / Σd_ij) or the ε-frontier will be dominated by project size. Baseline definition must be fixed project-wide.

**Validation.** Leave-one-project-out: for each of the 88 projects, run (i) global re-optimisation, (ii) frozen-prefix RH with δ. Report hypervolume of the (time, cost, δ) front and the paired δ distribution; confirm the RH front is a dominated-or-equal approximation of the global front within a stated tolerance. For the trigger: correlate predicted σ with *realised* benefit of re-solving (Δmakespan + Δδ), and report trigger precision/recall against an oracle trigger. A weak σ head that beats a random trigger is a publishable result even at R2 ≈ 0.02.

**Addresses:** W2 (by changing the criterion the predictive half is judged on, not by raising R2), W5 (δ is driven by the dispersed few).

---

### P2 — Window size ΔT as an evaluated hyperparameter, with the full compute/quality/rolls curve (do this first)

**What to change.** Introduce the window length ΔT as an explicit solver hyperparameter for the rolling-horizon CP-SAT and reproduce Table 4's protocol on DSLIB: for ΔT in a grid (e.g. 5–35 % of mean project duration), record rolls `R`, makespan `M`, total solve time `TT`, per-window solve time `AT`, and convergence generation / node count `CG`. Then adopt a *stated selection rule*, not a hand-picked value.

**Where it lives:** solver + evaluation.

**Expected effect.** The paper's own curve shows the trade is non-monotone and that the best makespan is *not* at the smallest window: M = 77 (ΔT=15) → 66 (ΔT=25) at R = 5 → 3, TT flat near ~100 s while AT triples (18.78 → 33.81 s) (Table 4). A small ΔT makes each window trivially converge (CG = 1,1,1,1,1 at ΔT=15) at the cost of global quality — exactly the failure mode to expect if we naively decompose 4732 activities. Expect a knee, and expect the knee to be worth 20–40 % solve time (Table 5: −41 % TT for +1.5 % M at n=13).

**Effort:** low. **Risk:** low.

**Validation.** Reproduce the table per project fold; select ΔT by a rule such as "minimum TT subject to M within 2 % of the best no-roll M", then check that the rule generalises across the 88 projects (report the rule's regret distribution). Report per-window CP-SAT status (OPTIMAL/FEASIBLE) so the frontier's provenance is auditable.

**Addresses:** nothing in W1–W5 directly; it is infrastructure that makes P1/P6 defensible. Highest expected-value-per-hour item in this review.

---

### P3 — Replace the degenerate `duration_factor` regression with a disruption-profile event model plus a conditional magnitude head

**What to change.** W1's root cause is that `E[duration_factor] = 1.0` exactly for ~85 % of activities because the dominant DSLIB profiles ('standard – symmetric' 68 %, 'standard – no risk' 16 %) are symmetric. The paper's whole approach to uncertainty is **event-based**: it enumerates disruption *types* (machine breakdown, operator variation, duration deviation, activities changed — L446–448) and then models the prolonged duration of the affected activity (19 min for activity 8 of aircraft 2; 15 min for activity 14 of aircraft 9; +3 min for all inertial-alignment activities — L1490–1509). Mirror that structure:

- Head A: **4-class profile classifier** — symmetric / right-skewed / left-skewed / no-risk — over the DSLIB profile taxonomy, with class weights to handle the 68 % majority.
- Head B: **magnitude regression only on the non-symmetric subset**, i.e. predict `(p−m)/m` or `(m−o)/m` conditioned on the class from Head A. Keep the existing hurdle head for `expected_delay`; move the skew class out of the continuous regression.
- Report the paper's disruption taxonomy as the scenario generator: DSLIB's `(o, m, p)` triple *is* the duration-deviation disruption, so sample realised durations from it and feed them to P1's trigger.

**Where it lives:** predictive + data (label engineering).

**Expected effect.** The headline target stops being pre-determined by label construction, so "accuracy within 10 %" becomes a per-class, defensible number instead of a restatement of the profile mix. Concentration of the regression onto the 16–32 % non-symmetric activities should raise effective sample difficulty and make the constant-class baseline an honest (and beaten-or-not-beaten) comparator. Nothing here fixes `duration_factor` accuracy on the symmetric majority — that is unfixable, and the paper cannot fix it.

**Effort:** medium. **Risk:** medium — class imbalance plus small per-class counts; macro-F1 may be noisy at 88 projects.

**Validation.** Stratified 10-fold LOPO; report macro-F1 / balanced accuracy for Head A against a majority-class baseline, and skill-score for Head B *only* on non-symmetric activities. Pre-register the W1 caveat: the symmetric class is reported as a labelling artefact, not as model skill.

**Addresses:** W1, W5 (partially), and W2 indirectly (it changes what "good" means for the predictive half).

---

### P4 — Structure-prediction SSL: mask *edges*, not features; validate on held-out projects

**What to change.** The current Phase 0 masks task nodes by setting features to 0 (rate 0.25) and reconstructs the 18 z-scored features with Smooth L1, then takes the train/val split *from within the masked set*. Three defects, and the paper supplies the fix by identifying what the real information is:

- The reconstruction target is largely the degenerate duration/profile signal — i.e. SSL is being asked to relearn the same low-entropy labels that make W1 and W4 bite.
- Masking features to 0 destroys the *topology*, which is where the signal is: precedence Eq (4) and coverage Eq (12)/Table 1.
- A val split inside the masked set is leakage-adjacent and cannot detect a pretext that only helps within-fold.

Replace/augment with an **edge-prediction pretext**: hide 25 % of `(task, uses, resource)` and `(task, precedes, task)` edges while leaving node features intact, and score with a bilinear/dot-product decoder. Add coverage-set features to resource nodes — per resource, `|coverage set|` and a coverage-set embedding, directly motivated by Table 1 (station→aircraft lists) and Eq (12). Split train/val **by project fold**, never within the masked set. Keep feature-masking as an ablation arm.

**Where it lives:** ssl (+ light data work on resource node features).

**Expected effect.** A well-posed pretext with nonzero mutual information with the downstream tasks, replacing a pretext that is expected to be near-useless given W1's label degeneracy. This is the most plausible route to a positive SSL-ablation result — and if the edge pretext *also* fails, that is a strong, publishable negative result about DSLIB rather than an ambiguous one. Also gives the HGT structural grounding for the resource node type, which the shift node currently does not provide.

**Effort:** medium–high (PyG edge-level masking + decoder + new node features). **Risk:** medium — edge prediction can be too easy if coverage sets are near-deterministic (every task of type X uses resource of type Y), so the masking must be stratified by edge rarity.

**Validation.** Same 10-fold LP-FT protocol, three arms: scratch / feature-mask SSL / edge-mask SSL. Report edge-prediction AUROC and average precision *per edge type and stratified by edge rarity*, and downstream R2 / skill / Spearman. Also report a project-level permutation control (shuffle project assignment of edges) to prove the pretext is not learning a global constant.

**Addresses:** W4 (primary), W2 (partially, via better node representations), W5 (by concentrating the pretext on structural rather than distributional signal).

---

### P5 — Dispersion-adaptive pretext difficulty (the Eq 16–17 analogue)

**What to change.** The paper's adaptive mutation is a *measured-diversity-driven operator schedule*: `P_i = P_i^m − (P_i^m − P_i^n)·G_i/G_max` with population diversity `G_i = (1/N)Σ(C^n_max − C̄_max)²` (Eqs 16–17, L800–819), and the reported payoff is convergence speed (CG 21/40 vs 61/67, Table 3). Our SSL uses a **fixed** mask rate of 0.25 for every project, even though W5 says only ~13 % of activities carry genuinely informative dispersion and projects differ wildly in dispersion. Make the pretext difficulty a function of measured per-project dispersion:

```
mask_rate_p = clip(α + β · CV_p , lo, hi),   CV_p = dispersion of the 3-point estimates within project p
```

with the existing fixed-0.25 run as the control, and (optionally) dispersion-weighted sampling so high-dispersion activities are masked more often.

**Where it lives:** ssl + evaluation.

**Expected effect.** Directly analogous to the adaptive-operator result: the operator strength should track the information available. Low-CV projects (the symmetric majority) get a harder pretext that forces structural learning; high-CV projects get an easier pretext that does not destroy the little signal they have. Expected effect is modest but *diagnostic*: the sign of the correlation between per-project dispersion and the SSL-versus-scratch gap becomes a reported quantity either way.

**Effort:** low–medium. **Risk:** medium — this adds a hyperparameter; with 88 projects it can easily be over-tuned, so α and β must be fixed on a held-out set of projects and frozen.

**Validation.** Fix α, β on 20 % of projects, freeze, evaluate LOPO on the rest. Report the per-project SSL−scratch gap as a function of CV_p with a confidence interval; a flat slope falsifies the mechanism cleanly. Report mask-rate sensitivity as a one-dimensional curve, not a search.

**Addresses:** W4, W5.

---

### P6 — Left/right-shift dual bounds and MAPTF/MTPTR primal heuristics as a gap certificate, plus dispersion-stratified reporting

**What to change.** Two coupled changes, both aimed at the *evaluation* half's honesty problem ("regret measured against PROVEN unpruned optima" is only computable on the small subset where the optimum is provable):

1. **Dual schedule bounds.** The paper's DPGA deliberately runs both a left-shifted (SSGS earliest-start) and a right-shifted (PSGS latest-start) schedule per chromosome, with the two populations cross-feeding (L602–604, L678–688, L1320–1321). Do the analogue for each ε-subproblem: compute a left-shift and a right-shift feasible schedule with priority rules — use the paper's **MAPTF** for crew-like resources and **MTPTR** for coverage-limited station-like resources (L680–683) — and use them as (a) CP-SAT warm starts, (b) valid primal upper bounds, (c) a **certified gap band** for instances where the proven optimum cannot be obtained. If CP-SAT returns within `[left-shift, right-shift]` envelope and inside the reported bound, the ε-point is auditable without an unpruned optimum.
2. **Dispersion-stratified metrics.** W5 says only ~13 % of activities carry genuinely informative dispersion, yet skill / R2 / within-tolerance accuracy / within-project Spearman / median absolute error are all currently pooled over 4732 activities. Partition activities into dispersion terciles and report every metric per tercile, with the top-tercile cohort as the headline. This mirrors the paper's own evaluation choice of picking *disruption scenarios that matter* rather than sampling uniformly (L1490–1509: the 8th activity of aircraft 2, the 14th of aircraft 9, and a fleet-wide +3 min on inertial alignment).

**Where it lives:** solver + evaluation.

**Expected effect.** The regret study extends from the provable subset to all 88 projects, with a *stated* gap band rather than a blank cell. Stratified metrics should expose whether the reported near-baseline performance is (i) uniformly mediocre or (ii) genuinely competitive on the ~13 % that matter — a materially different claim and a much stronger paper either way. Expect the top tercile to show real signal where the pooled number does not.

**Effort:** medium. **Risk:** low for stratification; low–medium for the bounds — the right-shift envelope must be a *valid* bound (it bounds the set of active schedules, not the objective), so it certifies feasibility structure, not optimality. Do not overclaim it as an optimality gap without a dual (LP/CP) bound.

**Validation.** Report, per ε-point and per project: provable-optimal flag, left-shift makespan, right-shift makespan, CP-SAT makespan, and the derived band. Report all predictive metrics pooled *and* per dispersion tercile with paired tests between terciles, and confirm the tercile split is computed per project (not globally) so it is not confounded with project identity.

**Addresses:** W5 (primary), and structurally the regret/evaluation weakness.

---

## 4. Coverage of W1–W5

| Weakness | Addressed by | How, and how far |
|---|---|---|
| **W1** — `duration_factor` near-degenerate, 85 % exactly 1.0 | **P3** | Reformulates the target as a 4-class profile event + conditional magnitude, the paper's own disruption-type-then-magnitude structure (L446–448, L1490–1509). Removes the degeneracy from the *headline metric*; cannot remove it from the data — the ~85 % symmetric mass is a labelling property of DSLIB and no paper can fix it. |
| **W2** — HGT ≈ constant baseline on `duration_factor`, R2 ≈ 0.02 on delay | **P1, P4** (partial, indirect) | Not fixed by better regression. P1 changes the criterion: a weak σ head is scored by *decision value* as a rescheduling trigger (does re-solving pay off?), which is the paper's "profit and loss model" (L455–458). P4 improves structural representations. **Nothing here raises R2 on delay.** |
| **W3** — shift nodes carry almost no information | **nothing** | Not addressed. The paper has no calendar/shift entity. Its "operational space" constraint (Eq 6) is a *mutual-exclusion* constraint over co-located activities, and its Table 1 coverage sets are resource→task admissibility, not calendars. At best it hints that a *coverage/location* node would carry more information than a shift node in this problem family — but our graph already encodes resource usage, so that is a re-labelling exercise with no evidence behind it. |
| **W4** — SSL ablation showed no benefit, one variant worse than scratch | **P4, P5** | P4 replaces the degenerate feature-reconstruction pretext with edge prediction over exactly the relations the paper shows are binding (Eq 4 precedence, Eq 12 coverage) and removes the within-masked-set val split. P5 ports the measured-diversity adaptive-operator idea (Eqs 16–17) to the mask rate. Both are *testable hypotheses with a clean falsifier*, which is what W4 currently lacks. |
| **W5** — only ~13 % of activities carry informative dispersion | **P3, P5, P6** | P6 is the direct fix: report every metric per dispersion tercile with the top tercile as headline, instead of pooling over 4732 activities. P3 concentrates the continuous head on non-symmetric activities. P5 ties pretext difficulty to per-project dispersion. |

---

## 5. Verdict for THIS project: **MEDIUM**

**Why medium and not high.** This paper is a *formulation-and-evaluation* paper, not a *learning* paper, and the parts of our system that are weakest are the learning parts. It contains no stochastic model whatsoever — durations are deterministic scalars in Eq (3), and uncertainty enters only as an ex-post disruption under assumption (iv) — so it offers no distributional or risk machinery for DSLIB's 3-point estimates. It contains no mode index, no monetary cost term, and no Pareto machinery, so it is **silent on our entire time–cost trade-off and on every part of the CP-SAT ε-constraint + crashing-mode apparatus**. It operates at ~208 activities against our 4732, on 2018 hardware, and its own numbers show the method losing on makespan to the naive reactive baseline in 4 of 9 disruption cells. The authors themselves list multimodal scheduling as future work (L1636–1639). So its headline claim — "our approach is effective" — is *conditionally* true: it wins on stability δ (3–8×, all 9 cells) and recovery compute (1.3–4.3×, all 9 cells) while makespan is a wash.

**Why medium and not low.** The two halves it does address are exactly the halves of our project that are currently least defensible. Our evaluation rests on a regret metric defined only where a proven unpruned optimum exists, and we report no schedule-stability axis at all; P1, P2 and P6 fix both with citable mechanisms and a ready-made experimental protocol (Table 4's ΔT sweep is directly reproducible). Our SSL is a feature-reconstruction pretext with a within-masked-set validation split, and the paper's structure — precedence sets and coverage sets as the binding constraints (Eqs 4, 12, Table 1) — is a principled reason to switch to edge prediction. And P1's rescheduling trigger is the one idea in this paper that could make our weak `uncertainty_sigma` head *useful*, which matters more than its R2. None of this requires abandoning our architecture; all of it is additive.

**What it CANNOT help with.** (i) Anything stochastic: no distribution fitting, no risk measure, no chance constraint, no use of the (o, m, p) triples — the paper's uncertainty is a reaction policy, not a model. (ii) The multi-mode / crashing-mode dimension and the ε-constraint Pareto frontier: single-mode by construction, and its "cost" is earliness/tardiness in minutes, not money. (iii) W3: no calendar or shift entity exists in the model. (iv) W2's core symptom: nothing here will raise HGT R2 on delay or make `duration_factor` learnable. (v) Scale: no evidence that rolling-horizon quality or the DPGA convergence advantage survives a 20× larger activity count, and its metaheuristic is not a competitor to CP-SAT on the exact subproblems we already solve — treat DPGA as a source of *priority rules and warm starts* (MAPTF/MTPTR), not as a replacement solver.

---

## 6. One-line action ordering

**P2** (ΔT sweep, low effort, immediate) → **P6** (stratified reporting + left/right bounds, cheap and improves every other result) → **P1** (frozen-prefix + δ + trigger, the substantive coupling) → **P3** (event-model labels) → **P4 / P5** (SSL rework). W3 is out of scope for this paper and should be attacked from a different source.
