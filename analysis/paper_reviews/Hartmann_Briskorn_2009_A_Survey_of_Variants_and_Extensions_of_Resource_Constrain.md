# Hartmann & Briskorn (2009), *A Survey of Variants and Extensions of the Resource-Constrained Project Scheduling Problem* (to appear, European Journal of Operational Research)

Reviewed against: **Stochastic multi-mode RCPSP with a time-cost-risk trade-off** — DSLIB/"PSLIB" (88 projects, 4,732 activities), PyG HGTConv predictive stack + OR-Tools CP-SAT epsilon-constraint optimiser.

---

## 0. What this document is — and the one thing to read first

This is a **taxonomy/modeling survey, not an empirical paper**. Two consequences that must be stated up front, because they shape the verdict:

1. **It reports no numbers.** There is no table, no benchmark, no R², no runtime, no case-study result anywhere in the 29 pages. Unlike a methods paper, there is nothing here to cite as "they achieved X on Y". The only quantitative claims are *complexity* and *structural* results:
   - RCPSP is strongly NP-hard (Blazewicz et al. [21], §1).
   - MRCPSP **feasibility** is NP-complete **if at least two nonrenewable resources are present** (Kolisch & Drexl [107], §2.4).
   - Feasibility of RCPSP/max (minimal **and** maximal time lags) is NP-complete; maximal lags "typically lead to cyclic network structures" (Franck & Neumann [70], §3.2).
   - The survey proposes **notation extensions** to the α|β|γ scheme of Brucker et al. [31]: `TtrPS` and `TtcPS` (§2.5), `MPS;R;N` (§4.1), `PS;PR` (§4.2), `PS;Cu` (§4.3), `PS;Co` (§4.4), `PS;Rm,1,1` (§4.5), `PS;Rm,·,·` (§4.6). The base string is `PS|prec|Cmax` (§1).
2. **It is explicitly deterministic.** §1: *"We restrict ourselves to deterministic approaches (for an introduction to stochastic problems, the reader is referred to Neumann [133] and Herroelen and Leus [86])."* The word *stochastic* in our problem statement is the part this paper deliberately abandons. It cannot help with 3-point estimates, chance constraints, risk measures, or any distributional modelling.

**Therefore value here is not "a result to reuse" but "a specification to conform to".** The survey is the authoritative map of what a correct RCPSP model looks like once you leave the textbook case, and our system has three places where it is demonstrably off the map (shift nodes as learnable entities, mode alternative enumeration, robustness proxy). Three of the six proposals below are near-free conformance fixes; one deletes an entire node type.

---

## 1. Theme / what the paper contributes

The paper classifies RCPSP **extensions** along the four structural axes of the basic model — activity concept (§2), temporal constraints (§3), resource constraints (§4) — plus objectives (§5), multiple projects (§6), and instance generators (§7). Its contribution is a *completeness of vocabulary*: it tells you the canonical name, formalisation, and complexity of nearly every practical restriction a real project imposes, and it supplies the reference implementation of each.

The pieces that matter for us, with citable specifics:

**Activity concept and modes (§2.4–2.5).**
- MRCPSP: activity *j* must be performed in one of modes `1..M_j`; `p_jm`, `r_jmk`; no mode change, no preemption; MRCPSP = `MPS|prec|Cmax`; with renewable + nonrenewable resources the survey proposes `MPS;R;N` (§4.1).
- **Erenguc et al. [68] "crashable modes"**: a mode's duration can be shortened at additional cost — *"essentially a special case of the mode concept"* (§2.4). This is exactly the vocabulary of our crashing modes, and it means our crashing alternatives need no special status in the model.
- **Discrete time-resource tradeoff (§2.5)**: workload ψ_j is given; activity *j* may be run in any (p_j, r_jk) with `p_j · r_jk ≥ ψ_j`; crucially, *"a combination of p_j and r_jk must be considered only if it is efficient, that is, (p_j − 1)·r_jk < ψ_j and p_j·(r_jk − 1) < ψ_j."* The survey notes tradeoff problems are special cases of MRCPSP (one mode per efficient combination) and proposes `α = TtrPS` / `α = TtcPS`.
- Other mode semantics we could borrow: per-mode quality γ_jm with `Σγ ≥ Γ` (Li & Womer [121]); maximise quality subject to deadline **and budget-as-nonrenewable-capacity** (Tareghian & Taheri [171]); rework modes (Tiwari et al. [173]); mode-identity constraints (Salewski et al. [158], Drexl et al. [64]).

**Temporal constraints (§3).**
- Minimal time lags `d^FS_ij` (`temp` in β); negative lags ⇒ overlap. Written citation-value caveat: the four lag types are mutually transformable — *"these transformations are not applicable if a multi-mode problem is considered"* (§3.1). **We are multi-mode, so we cannot freely rewrite SS/SF/FF into FS.**
- **Calendar / time-switch constraints (§3.4)**: Yang & Chen [196] divide the horizon into cycles of work and rest windows, activity may start only in a work window — *"e.g., working is allowed from Monday till Friday but not on weekends"*. Brucker & Knust [30], cited there, give the canonical encoding: **add a renewable resource with capacity 1 during each work window and 0 otherwise.**
- **Partially renewable resources (§4.2)**, Böttcher et al. [24]: set Π_k of *period subsets*; resource *k* has availability `R^π_k(Q_ki)` over `Q_ki ⊆ {1..T}`. The survey's worked example is a calendar: each Mon–Fri day is its own period subset with availability 1, plus a subset {Sat, Sun} with capacity 1 → "work Mon–Fri and either Saturday or Sunday, not both".
- **Resource capacities varying with time (§4.6)**: `R_kt`, α = `PS;Rm,·,·`; disjunctive resources have `R_kt ∈ {0,1}` (Brucker & Knust [30]); and *"the RCPSP with time-varying resource capacities is a special case of the RCPSP with partially renewable resources, since we can define a period subset for each period with an individual capacity"* (§4.6).
- Bartusch et al. [16] transformation (§4.6): time-varying capacity → constant capacity by defining an artificial activity per reduced-capacity interval and pinning it with a minimal *and* maximal time lag. Useful only if we accept `temp`.
- Release dates/deadlines (§3.3) are exactly min-FS-lag from the dummy source and max-FF-lag from the dummy source. Forbidden periods (Drexl et al. [64], §2.6).

**Alternative objectives (§5).** This is where the survey pays for itself for us:
- Precise separation of **lateness** `L_j = C_j − d_j`, **tardiness** `T_j = max{0, C_j − d_j}`, **earliness** `E_j = max{0, d_j − C_j}` (§5.1), with γ symbols `Lmax`, `Σw_jT_j`, `Σ(w^e_jE_j + w^t_jT_j)`.
- **Robustness-based objectives (§5.2)** — Al-Fawzan & Haouari [5] define **free slack** `sl_j` as *"the amount of time the completion of j can be delayed without affecting any other activity"* and propose a bi-objective makespan + max `Σsl_j`; Kobylanski & Kuchta [105] reduce it to **max min_i sl_i** as the sole objective with a deadline constraint; **Chtourou & Haouari [41]** add weights (free slack × number of immediate successors and/or × sum of resource requests) and a **binary variant** `α_j = 1[sl_j > 0]` *explicitly to avoid bias from very large slack values*.
- Rework risk as cost: Icmeli-Tukel & Rom [93] assume expected rework time `RT_jt` and rework cost `RC_jt` that **increase with completion time t**, objective = min sum of rework times and costs (§5.2). A ready-made formalisation of delay-induced risk cost.
- **Resource renting problem (§5.4)**, Nübel [143]: renting *a* units of resource *k* for *t* periods costs `a·(c^f_k + t·c^v_k)`; `c^v_k = 0` recovers the resource investment problem `Σ_k C_k(R_k)`; with deadline.
- Start-time-dependent costs `c_jt` (§5.6): Möhring et al. [128, 129] show this **subsumes** makespan, earliness–tardiness, and NPV as special cases. NPV: `Σ c^F_j β^{C_j}` (§5.7).
- **Multiple objectives / Pareto (§5.8)**: γ as a vector. **Dörner et al. [60]** is the closest published analogue of our problem: three objectives *within a variant of the time-cost tradeoff problem* — (i) a function of project makespan, (ii) a function of **monetary** crashing costs, (iii) a function of **non-monetary** crashing costs. That is precisely a time–cost–**risk** trade-off, already formalised.
- Reactive/perturbation objectives (§5.3); Zhu et al. [197] penalise changes in resource utilisation and in the **selected modes**.

**Multiple projects (§6).** The canonical treatment is a **super-network**: super-source + super-sink, common resource pool (Pritsker et al. [150]); per-project due dates on the sink activities. Metric definitions we currently lack (§6.2): **Kurtulus & Davis [118]** define a project's delay as *"the difference between completion time in the actual schedule and completion time in the resource-unconstrained case"*; Kurtulus [117] adds unequal delay penalties; **Browning & Yassine [27]** add *average delay per project*, *average percentage delay per project* (**as a percentage of the critical path length**), and percentage delay of the super-network. Lova et al. [123] add *project splitting* (periods in which a started project has no activity running).

**Test instance generators (§7).** ProGen (Kolisch et al. [113]) + **PSPLIB** (Kolisch & Sprecher [112]; Kolisch et al. [114]); ProGen/max (Schwindt [161]); **ProGen/πx** (Drexl et al. [64]) covering **partially renewable resources, mode identity, mode-dependent and sequence-dependent setup times, mode-dependent minimum time lags, and forbidden periods**; DAGEN (Agrawal et al. [3], activity-on-arc); RanGen (Demeulemeester et al. [54]) and **RanGen2** (Vanhoucke et al. [186], adding **topological network measures**); a multi-project generator with due dates (Browning & Yassine [28]). These are parameter-driven, i.e. they let you *hold architecture fixed and vary the data property you suspect is the bottleneck*.

---

## 2. Mapping: where the survey lands on our system

| Our component | The survey's relevant standard | Status |
|---|---|---|
| `shift` node type + 2 shift edge types (W3) | §3.4 time-switch; §4.2 partially renewable; §4.6 `R_kt ∈ {0,1}` | **Off-model.** A hard calendar is being learned instead of constrained. |
| CP-SAT crashing modes + "CI-guided pruning" | §2.5 **efficiency criterion** for (p, r) pairs; Erenguc et al. [68] | **Off-model.** Pruning should be *proven-complete*, not heuristic. |
| Two nonrenewable-ish constraints (budget, risk contingency?) | §2.4 Kolisch & Drexl [107]: feasibility NP-complete with ≥2 nonrenewables | **Unchecked.** Silent INFEASIBLE risk on some of the 88 projects. |
| `uncertainty_sigma` head + risk axis | §5.2 free slack / max-min slack / binary slack | **Weak proxy.** Replaceable by a solver-computable robustness label. |
| `duration_factor` / `expected_delay` targets | §5.1 lateness vs tardiness vs earliness | **Conflated.** The objective consumes T_j; we predict an undifferentiated deviation. |
| 10-fold leave-one-project-out CV, within-project Spearman, MAE | §6.2 Kurtulus & Davis [118]; Browning & Yassine [27] | **Non-comparable across projects.** Raw errors are on incompatible scales. |
| Homogeneous DSLIB labels (W1, W5) | §7 ProGen/πx, RanGen2 | **No controlled stress test exists.** |
| DAG residual branch (scatter-max over direct predecessors) | §3.2 maximal lags ⇒ cyclic networks | **Justified only while we stay FS-only, min-lag-only.** |

---

## 3. Proposals

### P1 — Stop learning the calendar: encode shifts as a partially renewable / time-varying resource, and delete the `shift` node type

**What to change.**
- In the DSLIB loader, transcribe each project's Shift sheet into **period subsets** exactly as §4.2 specifies: one subset per working day with availability 1; one subset per holiday/furlough block (or per calendar break) with availability 0; if a Saturday/Sunday-either rule exists, a subset {Sat, Sun} with capacity 1. Emit them as `R^π_k(Q_ki)` rather than as shift-node features.
- In the CP-SAT model, add the §3.4/§4.6 canonical constraint: a renewable resource with **capacity 1 during work windows and 0 otherwise**, so an activity may only be *started* (and, if preemption is allowed, continued) inside a work window. This is a hard constraint, not a learned one.
- Then **delete `shift` from the HGT**: 3 node types → 2 (`task`, `resource`), 5 edge types → 3, and drop the `constrained_by` / `rev_constrained_by` relations from the metadata and from the per-type projection and HGTConv kernels.
- If the heterogeneous graph's calendar information must survive somewhere, do it as a **task feature** (e.g. the activity's feasible-start-window indicator, or its shortest legal duration in working periods), not as an entity. Note the survey's warning in §2.1 (Franck et al. [73]) that with calendars an activity typically carries a minimum processing time ε_j during which it may not be interrupted — so keep the calendar-break model and the min-run-length concept distinct in the code.

**Where it lives:** data (loader + CP-SAT model), with the graph surgery propagating into predictive.
**Expected effect:** directly closes W3. The already-measured "no gain from shifts" stops being an anomaly and becomes the predicted outcome of removing an entity that was a hard constraint in disguise; 62/88 projects are Mon–Fri 8h with empty holiday lists, so those projects lose **nothing** by the deletion, and the 26 with non-trivial calendars gain a *correct* (rather than approximated) feasible set. Secondary effect: fewer node/edge types means fewer parameters and a shorter CP-SAT model.
**Effort:** medium.
**Risk:** low. The encoding is standard and the survey cites the exact construction. Main risk is a subtle off-by-one between "activity may not *start*" (time-switch, §3.4) and "activity may not *continue*" (calendar break, §2.1) — these are different constraints and §4.2 forces the choice explicitly.
**Validation:** (a) re-run the existing shift-entity ablation — the target result is that the no-shift model is *statistically indistinguishable* and cheaper; (b) for the 26 projects with non-trivial calendars, assert that every schedule produced by the new model is calendar-feasible under an independent checker, and that makespan equals the old model's on the 62 trivial ones; (c) report CP-SAT wall-clock and node/edge-type counts before/after; (d) assert the model outputs a schedule for the weekend-restricted instance family from §4.2 (Mon–Fri plus one weekend day) that the naive model violates.
**Addresses:** W3. Does not address: W1, W2, W4, W5.

---

### P2 — Replace the learned `uncertainty_sigma` with a solver-computable robustness label: free slack (+ max-min-slack as the solver's risk axis)

**What to change.**
- In the optimiser, for each activity in the **unpruned proven optimum** of each of the 88 projects, compute **free slack** `sl_j` per the §5.2 definition (Al-Fawzan & Haouari [5]): the amount the completion of *j* can be delayed without affecting any other activity. Because we are multi-mode, define it *mode-conditionally* — fix the optimal mode vector, then compute slack in the resulting single-mode instance — and document that choice, since §3.1 warns multi-mode breaks the lag transformations.
- Add `free_slack` as a **fourth cascading decoder head**, following the existing pattern: MLP → linear, z-scored target, seeing the detached `dfac` and detached `delay`. Prefer the **binary variant** `α_j = 1[sl_j > 0]` (Chtourou & Haouari [41], §5.2) as the primary head — the survey states the reason explicitly: it "avoids a bias caused by very large free slack values", which is exactly the failure mode we would otherwise import.
- Keep `uncertainty_sigma`, but demote it to a secondary/ablation arm so the comparison is clean.
- In the solver's epsilon-constraint, **swap the risk axis**: replace "minimise predicted σ" with the literature's own robustness objective — maximise `Σ sl_j` (Al-Fawzan & Haouari [5], bi-objective with makespan) or, the cleaner single-objective form, **maximise `min_i sl_i`** subject to a project deadline (Kobylanski & Kuchta [105]). Optionally use the weighted variant (slack × number of immediate successors and/or × resource demand, Chtourou & Haouari [41]) — note this needs *no new data*: successors and resource demands are already in the graph.

**Where it lives:** predictive (new head), consuming solver-generated labels.
**Expected effect:** attacks W5 head-on. Only ~13% of activities carry informative dispersion, but **100% of activities have a well-defined free slack**, so the label is dense where σ was sparse. It also gives the Pareto frontier a *provably* meaningful third axis instead of a predicted quantity with no ground truth, and it makes the "risk" dimension auditable (slack is recomputable by anyone from the schedule).
**Effort:** medium.
**Risk:** medium. (i) Free slack of every activity on the critical path is 0 by construction, so a trivial baseline can score well — the head must be compared against a criticality-index baseline, not against zero. (ii) "Free slack of the optimum" is a *conditional* label; if folds disagree on the mode vector the label is unstable, so report label stability across the 10 folds before training. (iii) It does not make the model stochastic — see §6 of this review.
**Validation:** (a) label density 100% vs ~13% (W5) and label stability across folds; (b) within-project Spearman of predicted vs solver-computed slack, **against a CI baseline** and against the constant baseline; (c) the concrete frontier test: report the spread of the robustness axis per project and show it is non-degenerate on ≥80/88 projects where the σ-driven axis was not; (d) hypervolume of the 2-objective (makespan, robustness) frontier before/after; (e) regression check that the makespan axis is unchanged.
**Addresses:** W5 primarily; W2 and W4 partially (it changes what the detach-cascade is asked to predict, which is the apparent cause of the SSL ablation's null result).

---

### P3 — Generate crashing modes from the *proven-complete efficient frontier*, and handle the ≥2-nonrenewable infeasibility hazard

**What to change.**
- Replace Criticality-Index-guided pruning with the §2.5 exhaustion rule. Derive workload `ψ_j` from the DSLIB Risk Analysis triple (e.g. ψ_j ≈ p^most_likely · r_j for the mode-independent demand ratio, or ψ_j = p^optimistic · r_j^max if the optimistic estimate is the "full resource, no waiting" reading), then keep **only efficient (p, r) pairs**: `(p_j − 1)·r_jk < ψ_j` **and** `p_j·(r_jk − 1) < ψ_j`. Build one CP-SAT mode per retained pair. The survey states this is *lossless* — tradeoff problems are special cases of MRCPSP with one mode per efficient combination (§2.5, α = `TtrPS`/`TtcPS`) — so the resulting "pruned" set is not a heuristic subset but the **exact** feasible alternative set under the workload model. That upgrades the current "regret measured against PROVEN unpruned optima" from an empirical claim to a proof obligation you can discharge per instance.
- Use the §2.4 vocabulary explicitly: label these **crashable modes** (Erenguc et al. [68]) so that the mode is unremarkable in the model and no special-case code path is needed.
- **Audit the nonrenewable count.** §2.4 (Kolisch & Drexl [107]): feasibility of MRCPSP is NP-complete when **at least two** nonrenewable resources are present, and infeasibility is possible. If our model has budget plus a second project-wide (nonrenewable) constraint — e.g. risk contingency, total crashing budget, total overtime — then for some of the 88 projects the model may be **silently INFEASIBLE** and the current code may be reporting only on the feasible subset. Add an explicit slack/unmet-demand variable (or demote the second constraint to partially renewable, §4.2) and log the slack on every solve.
- Where a deadline/budget pair is awkward, use the survey's dual objective form (§5.5): fix the deadline, minimise nonrenewable consumption (Akkan et al. [4]; Demeulemeester et al. [52]).
- Optionally adopt §5.6 (Möhring et al. [128, 129]): model start-time-dependent costs `c_jt` once, and recover makespan / earliness–tardiness / NPV as parameter choices instead of three code paths.

**Where it lives:** solver.
**Expected effect:** makes the regret numbers defensible (the comparison baseline is provably complete), typically shrinks the mode set, shortens CP-SAT time, and — most importantly — removes a class of silent infeasibilities that would otherwise corrupt the optimisation-half evaluation on an unknown subset of the 88 projects.
**Effort:** low–medium.
**Risk:** low. The efficiency criterion is quoted verbatim from the survey; the infeasibility check is a few lines. The only real risk is that ψ_j is not recoverable from DSLIB, in which case the frontier degenerates and you must fall back to explicit mode enumeration — report that outcome rather than hiding it.
**Validation:** (a) on all 88 projects, solve both the CI-pruned and the efficient-frontier mode sets and **assert identical optima** (this is the direct test of the losslessness claim); (b) report mode-count reduction, solve time, and any instance where the two disagree — a disagreement means the CI pruning was not lossless and is itself a finding; (c) scan all 88 projects for nonrenewable count ≥ 2, and for those, verify the slack variable reports 0 slack or a certified infeasibility bound; (d) sanity-check that the frontier is non-degenerate (≥2 efficient pairs) on the activities where crashing is meaningful.
**Addresses:** none of W1–W5. This hardens the solver and the regret methodology; it is independent of the predictive half.

---

### P4 — Adopt the α|β|γ classification as per-project metadata, split lateness/tardiness/earliness, and normalise the LOPO metrics per §6.2

**What to change.**
- **Emit a classification string per project** using Brucker et al. [31] as extended by this survey: base `PS|prec|Cmax`; multi-mode `MPS|prec|Cmax`; +`R;N` for renewable+nonrenewable; crashing reading `TtcPS`; calendars as `PS;Rm,·,·` (time-varying capacity, §4.6) or `PS;PR` (partially renewable, §4.2); `temp` for time lags; `r_j`/`d_j` for release dates/deadlines. Store it in the per-project record (alongside the 6 resource / 5 shift feature blocks) and add a **CI assertion** that every field of the CP-SAT model is represented in the string. Any model feature not expressible in the notation is, by construction, a modelling deviation the survey's scheme does not sanction — this is a cheap, permanent bug detector.
- **Split the delay target.** §5.1 distinguishes `L_j = C_j − d_j`, `T_j = max{0, C_j − d_j}`, `E_j = max{0, d_j − C_j}`. Our `expected_delay` head currently predicts an undifferentiated deviation. Since the optimiser's objective consumes **tardiness**, either (a) predict tardiness as the primary head and keep lateness only as an auxiliary diagnostic, or (b) predict the pair (lateness, tardiness) and accept that tardiness = max(0, lateness) makes this a censored/rectified regression — which is a legitimate finding given the existing hurdle design, because the hurdle's "probability of delay" is exactly the indicator `1[T_j > 0]`. Reframing the hurdle in these terms makes the head citable rather than ad hoc.
- **Fix the cross-project metric.** Within-project Spearman is scale-free, but MAE and the tolerance-band accuracy are not: the 88 projects differ in size and critical-path length. Add, per §6.2: (i) delay vs the **resource-unconstrained (CPM) completion** of the same project (Kurtulus & Davis [118]); (ii) delay as a **percentage of the critical path length** (Browning & Yassine [27]); (iii) optionally *project splitting* (Lova et al. [123]) if the optimiser can fragment a project's execution. Report all three alongside raw MAE.

**Where it lives:** evaluation (with a small data-schema addition for the metadata string), with a predictive consequence for the delay head.
**Expected effect:** directly reframes W1 — if ~85% of activities have `E[duration_factor] = 1.0` exactly, then under the survey's own definitions most of those activities have **zero earliness and zero tardiness under the planned schedule**, so the "accuracy within 10%" claim was measuring the label construction, not the model. Reporting lateness/tardiness/earliness separately makes that visible *and* leaves a non-degenerate residual task (the tardiness sub-population) on which the model can be honestly compared. The normalised LOPO metrics make the 10-fold leave-one-project-out result comparable across projects, which is the minimum condition for the CV to mean anything.
**Effort:** low.
**Risk:** low. The main risk is cosmetic churn in reported tables; mitigate by reporting old and new metrics side by side for one release and checking whether the *ranking* of models (HGT vs constant/PERT baselines) is stable. If the ranking flips, the old numbers were partly a scale artefact — that is a result worth having.
**Validation:** (a) notation strings: 88/88 parse, and the CI assertion fires on an intentionally mis-specified model variant (inject a constraint not in the string, confirm failure); (b) recompute the full 10-fold LOPO and publish the metric table in both raw and normalised form; (c) verify that the set of activities with `T_j > 0` is the same set the hurdle's probability head is meant to detect, and report its prevalence — this is the honest replacement for the W5 "13% informative dispersion" statistic.
**Addresses:** W1 (reframes the degenerate metric), W2 (gives a metric on which the model can lose honestly). Does not address W3, W4, W5.

---

### P5 — Build a controlled stress-test suite from ProGen/πx and RanGen2 to break the W1/W5 label degeneracy and give the SSL ablation a fair trial

**What to change.**
- Use §7 as the shopping list: **ProGen/πx** (Drexl et al. [64]) for partially renewable resources, mode identity, mode-dependent and sequence-dependent setup times, mode-dependent minimum time lags, and forbidden periods; **RanGen2** (Vanhoucke et al. [186]) for controllable topological network measures; ProGen/PSPLIB (Kolisch et al. [113], Kolisch & Sprecher [112]) for the standard baseline family.
- Define **two sweeps** and pre-register them:
  1. **Dispersion sweep** — a parameter driving the fraction of activities with non-degenerate duration dispersion, from the DSLIB-observed ~13% up to ~50–90%. (ProGen-family generators parameterise duration distributions, so this is a knob, not a hope.)
  2. **Topology sweep** — network complexity / topological measures via RanGen2, since W2 suggests the HGT may be fitting graph structure rather than durations.
- Re-run on the sweep: (i) the `duration_factor` head; (ii) the **masked-autoencoder Phase 0 + LP-FT** pipeline exactly as configured today, versus from-scratch, on identical folds and identical seeds. That is the fair test W4 says has not been run: the null SSL result may be a property of a dataset where 85% of the reconstruction targets are constant, in which case the mask-and-reconstruct objective is being asked to learn from ~15% informative signal.
- Keep DSLIB as the **primary** benchmark. Generated instances are a **diagnostic**, not a replacement: they are synthetic, and construction/IT-project realism is not preserved. State this in the text.

**Where it lives:** data (new evaluation suite), feeding predictive and ssl.
**Expected effect:** this is the only proposal here that can *disentangle* W1/W2/W4/W5 into a falsifiable statement. Two clean outcomes: (A) if the HGT beats the constant baseline as dispersion rises, then the architecture is fine and DSLIB's label degeneracy is the binding constraint — which converts W1/W2 from "our model is weak" into "our dataset is weak", a publishable and much stronger claim; (B) if it fails at every dispersion level, that is a real negative result about the architecture, and the sweep removes the ambiguity currently preventing anyone from saying which it is. Same logic for the SSL ablation.
**Effort:** medium–high (obtaining/porting the generators and building the harness is the bulk).
**Risk:** medium. Generated instances may be criticised as a side quest; the framing must be "controlled diagnostic for a measured null result", and the DSLIB numbers must remain the headline. Also, the generators target *deterministic* RCPSP — the survey is explicit about that — so the sweep controls label degeneracy, not stochastic realism.
**Validation:** (a) pre-registered sweep with ≥5 seeds per cell, reporting R² (and the P4 normalised metrics) **as a function of dispersion fraction**, with error bars and the constant/PERT baselines drawn as horizontal lines; (b) the SSL-vs-scratch gap plotted on the same axis — the claim to test is monotonicity, not a single win; (c) reproduction of the DSLIB numbers as the dispersion→13% endpoint of the curve, so the sweep and the real dataset are on one plot. A sweep whose 13% endpoint fails to reproduce DSLIB is a harness bug.
**Addresses:** W1, W2, W4, W5 (jointly, by separating data properties from architecture properties).

---

### P6 — Instantiate the "risk" axis as a non-monetary crashing cost (Dörner et al. [60]) and monetise resources via the renting model (§5.4)

**What to change.**
- Our headline is a **time–cost–risk** trade-off. §5.8 / Dörner et al. [60] already formalise a tri-objective variant of the time-cost tradeoff problem: objective 1 a function of makespan, objective 2 a function of **monetary** crashing costs, objective 3 a function of **non-monetary** crashing costs. Adopt that exact three-axis structure for the epsilon-constraint frontier, defining the third axis from the DSLIB Risk Analysis triple (e.g. non-monetary crashing cost ∝ (p^pess − p^opt) × the amount of crashing applied) instead of from a learned σ. Optionally add Icmeli-Tukel & Rom's [93] `RT_jt`/`RC_jt` (rework time and cost increasing in completion time t, §5.2) as the delay→cost conversion, which gives the cost axis a principled delay dependence rather than a flat rate.
- **Give the resource and shift features a price.** §5.4 resource renting (Nübel [143]): renting *a* units of resource *k* for *t* periods costs `a·(c^f_k + t·c^v_k)`; `c^v_k = 0` recovers the resource investment problem `Σ_k C_k(R_k)` with a deadline. Currently the 6 resource features and 5 shift features are latent inputs to the HGT with no objective consequence. Under this model they become a **cost objective in the solver** — which is both more honest (resources cost money in real construction/IT projects) and gives the predictive half a target with a real gradient instead of a decorative input. Note §4.1's statement that a **doubly constrained** resource adds no expressive power over renewable + nonrenewable, so monetising does not inflate the model class.
- If quality/reliability is the intended meaning of "risk", use §2.4: per-mode quality `γ_jm` with `Σγ ≥ Γ` (Li & Womer [121]) or maximise quality subject to deadline **and budget** (Tareghian & Taheri [171]). If risk means "better to leave buffer", then P2's free-slack axis is the right one and this proposal's role is to supply the *cost* side.

**Where it lives:** solver (objective/constraint construction), with a data requirement for cost coefficients.
**Expected effect:** turns a two-and-a-half-axis frontier into a genuine three-axis one, and — via the same mechanism as P1 and P2 — replaces learned/latent quantities (σ, resource node embeddings) with quantities that exist in the optimisation model. Also creates the first objective in the system that could **differentiate the 5 shift features** without needing the shift node (W3), namely as capacity cost rather than as graph structure.
**Effort:** medium.
**Risk:** low–medium. The dominant risk is data availability: DSLIB may not carry cost or rental rates, in which case you must either adopt the spread-based proxy and say so explicitly, or scope this to the delay-cost axis (Icmeli-Tukel & Rom [93]) only. Secondary risk: a third objective inflates frontier size; mitigate by reporting hypervolume rather than the full point set.
**Validation:** (a) confirm the makespan axis is **unchanged** when the third axis is disabled (a no-op regression test on the boundary solver); (b) report 3-objective hypervolume and per-project spread, and require non-degeneracy on a majority of the 88 projects; (c) check that the risk axis correlates with the analytic spread from the Risk Analysis sheet and **not** with the learned σ (i.e. that it is a different, defensible construct); (d) document every cost coefficient's provenance in the project metadata string from P4.
**Addresses:** W3 (monetising rather than embedding shift/resource features), W5 (an analytic non-monetary risk axis instead of a learned σ). Does not address W1, W2, W4.

---

## 4. W1–W5 coverage

| Weakness | Addressed by | How |
|---|---|---|
| **W1** duration_factor ~85% exactly 1.0; tolerance accuracy pre-determined | P4, P5 | P4 splits the target into L/T/E per §5.1, exposing that "1.0 exactly" ⇒ zero E and zero T under the plan, and moves the honest task onto the tardy sub-population. P5 varies the dispersion fraction under control to test whether the label degeneracy is the cause. |
| **W2** HGT ≈ constant baseline on duration_factor (R² ~0.02 on delay) | P5, partly P2, P4 | P5 gives the architecture a fair, controlled trial across dispersion and topology; P4 supplies metrics on which it can be judged without a scale artefact; P2 changes what the cascade is asked to predict. None of these *assert* the HGT will improve; they make the null result interpretable. |
| **W3** shift nodes carry no information | P1, P6 | P1 removes the entity and encodes the calendar as the hard constraint the literature says it is (§3.4, §4.2, §4.6). P6 makes shift/resource features matter as a cost objective rather than as graph structure. |
| **W4** SSL ablation showed no benefit (one variant worse) | P5 | The masked-autoencoder's targets are ~85% constant on DSLIB; P5 re-runs the exact SSL configuration on data where the reconstruction target has controlled information content. This is the fair trial the current ablation lacks. |
| **W5** only ~13% activities with informative dispersion | P2, P6, P5 | P2 substitutes a 100%-coverage, solver-computable robustness label (free slack) and a provably meaningful solver axis (max-min slack). P6 substitutes an analytic non-monetary crashing cost. P5 varies the informative fraction directly. |

**Not addressed by anything here:** the stochastic foundation (3-point estimates as distributions), the expected-delay hurdle's probabilistic semantics, and any claim about the HGT's representational power *per se*.

---

## 5. Verdict for THIS project: **medium**

**Honest reason.** This paper cannot move the headline number. It is a deterministic survey that explicitly hands the stochastic half to other references (§1: Neumann [133]; Herroelen & Leus [86]); it reports no experiments, so there is no result to build on and nothing to reproduce; and it contains nothing about graph neural networks, HGTConv, masking-based self-supervision, LP-FT, hyperparameter transfer, or cross-validation design. If the goal were "raise HGT R² on duration_factor", this paper is close to useless.

What earns it the *medium* rather than *low* is that three of our components are **specification-level wrong**, and this survey is the reference that says so, with the canonical fix attached:

1. **W3 is killed outright, cheaply, and with a citable construction.** A calendar is a hard constraint, not an entity. §3.4 gives the work-window renewable resource (Brucker & Knust [30]); §4.2 gives the period-subset formalisation with the weekend example; §4.6 states time-varying capacity is a special case of partially renewable. Deleting a node type and two edge types from the graph is a *reduction in complexity* that also happens to be correct — the rare fix where the honest model is the smaller one. Given 62/88 projects have trivial calendars, this either costs nothing or exposes a real bug.
2. **The solver's mode-generation story becomes provable.** §2.5's efficiency criterion `(p_j−1)·r_jk < ψ_j` and `p_j·(r_jk−1) < ψ_j` converts "CI-guided pruning, regret vs proven unpruned optima" from a heuristic with an empirical excuse into an exact reduction with a per-instance proof obligation. And §2.4's Kolisch & Drexl [107] result (feasibility NP-complete with ≥2 nonrenewable resources) is a live hazard: any project in the 88 with two project-wide budgets may be silently infeasible today, which would silently poison the optimisation-half evaluation.
3. **The degenerate robustness proxy has a drop-in replacement with 100% label coverage.** §5.2 supplies free slack (Al-Fawzan & Haouari [5]), max-min free slack (Kobylanski & Kuchta [105]), and the explicit binary-variant warning against large-slack bias (Chtourou & Haouari [41]) — the exact remedy for the sparse, unstable `uncertainty_sigma` target. This is the single highest-leverage item in the paper for this system.

Two further things that raise confidence without being headline features: §6.2 supplies the multi-project delay definitions that make leave-one-**project**-out CV actually comparable across 88 heterogeneous projects (Kurtulus & Davis [118]; Browning & Yassine [27]) — a current methodological gap independent of this paper's topic — and §5.8's Dörner et al. [60] is a published tri-objective *time-cost*-**non-monetary-cost** crashing formulation, which is the formal precedent for calling our third axis "risk" at all.

The reason it is not **high**: the survey's material is tangential to the *predictive* half, which is where the measured weaknesses concentrate (W1, W2, W4 are all learning-side). It supplies no architecture, no training method, no uncertainty quantification, and no numbers. Its influence is on correctness, framing, and metrics — real, worth doing, load-bearing for defensibility, but not the thing that will make the HGT learn.

**Recommended order of execution:** P1 and P3 first (both are correctness fixes, low risk, and P3's feasibility audit could invalidate existing optimisation-half results), then P4 (pure evaluation hygiene, cheapest way to make W1 honest), then P2 (the substantive methodological upgrade), then P6, then P5 (highest effort, do it once the other findings are settled so the sweep is designed to answer a specific question rather than to explore).

---

## 6. What this paper CANNOT help with

- **Anything stochastic.** Explicitly out of scope (§1). No 3-point estimate handling, no distribution fitting, no chance constraints, no risk measures, no stochastic RCPSP formulation — the reader is referred elsewhere (Neumann [133]; Herroelen & Leus [86]). Our problem statement's first word is *stochastic*; the paper's scope excludes it.
- **The expected-delay hurdle, dispersion modelling, and `uncertainty_sigma` as a statistical object.** §5.2's robustness objectives are deterministic surrogates; they replace a predicted σ, they do not model it. Adopting P2/P6 means *changing the claim* from "we predict uncertainty" to "we compute a certified robustness margin" — a legitimate but different contribution.
- **The entire predictive stack.** No GNN, no heterogeneous message passing, no readout/pooling design, no residual-gating, no cascading heads with gradient detachment, no LP-FT, and nothing on the DAG residual branch. §3.2 mentions that maximal time lags produce cyclic networks (Franck & Neumann [70]) — a useful *justification* for a DAG-only branch, not an improvement to it.
- **Self-supervised learning.** Nothing on masking, reconstruction objectives, or pretext tasks. §7's generators are the only lever the paper offers on W4, and only indirectly.
- **Evaluation methodology for learned models.** §6.2 gives *domain* delay metrics, not skill scores, calibration, tolerance bands, or cross-validation design.
- **Reported numbers of any kind.** There are no empirical results in this document to adopt, compare against, or reproduce. Every number in this review is a structural or complexity claim from the paper, and should be cited as such.
