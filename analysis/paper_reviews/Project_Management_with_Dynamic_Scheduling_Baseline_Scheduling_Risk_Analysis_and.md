# Project Management with Dynamic Scheduling — Baseline Scheduling, Risk Analysis and Project Control (Vanhoucke, 2nd ed., Springer 2013)

Source: `C:\Users\ADMIN\AppData\Local\Temp\papers_txt\Project_Management_with_Dynamic_Scheduling_Baseline_Scheduling_Risk_Analysis_and.txt` (21,586 lines; DOI 10.1007/978-3-642-40438-2).

---

## 1. Theme and what the document contributes

This is not a method paper. It is a single-author monograph/textbook that consolidates ~15 years of Ghent University / OR-AS research and consultancy into one framework called **"dynamic scheduling"**, defined as the integration of three components (Chap. 1, Fig. 1.1):

1. **Baseline scheduling** — build a precedence- and resource-feasible timetable against an explicit scheduling objective (Chaps. 2–4 without resources; Chaps. 7–9 with resources).
2. **Schedule risk analysis (SRA)** — attach uncertainty distributions to the baseline and quantify per-activity sensitivity (Chap. 5 without resources; Chap. 10 CC/BM with resources).
3. **Project control** — measure/forecast time and cost performance during execution (EVM/ES/p-factor, Chaps. 12–13), with the whole thing packaged in software (Chap. 15, ProTrack; Table 15.1 MPE/MAPE).

Techniques are positioned on a **complexity × uncertainty** map (Fig. 1.4): complexity is driven by renewable-resource scarceness, uncertainty by activity-estimate variability. The book's central methodological claim is that *a schedule is a point of reference, not a forecast*, and that the only defensible use of it is as the reference frame for risk measurement and corrective-action triggering.

### Citable specifics that matter to a stochastic multi-mode RCPSP system

**Three-point estimates and their moments (Chap. 2, Sect. 2.4.1, Eqs. 2.1–2.2).** PERT assumes a right-skewed beta per activity and gives

- expected duration `t = (a + 4m + b)/6` (Eq. 2.1)
- standard deviation `σ = (b − a)/6` (Eq. 2.2), justified as a three-sigma interval covering 99.73%.

Worked example (Table 2.5, p. 31): activity 2 with a=3, m=5, b=13 → t=6, σ=1.67. The chapter then derives P(T ≤ 20) = 83.55% and the 90th percentile T = 20.9 for a project with E(T)=17, σ(T)=3.07 (Eq. 2.2 applied along the critical path, variance summed only over *expected-critical* activities).

**SRA simulation protocol (Chap. 5, Sect. 5.2.3, Fig. 5.2).** Explicitly: draw u ~ U[0,1), invert the activity CDF, substitute the simulated duration for the baseline duration, **recompute the critical path**, repeat. This is the exact generator the project currently lacks.

**Four sensitivity measures (Chap. 5, Sect. 5.3, Eqs. 5.1–5.12).** For activity *i* over `nrs` runs, with `tf_i` total float and `RD` the realized project duration:

- **Criticality Index** `CI = Pr(tf_i = 0)` (Eq. 5.1), estimator `(1/nrs) Σ 1(tf_i^k = 0)` (Eq. 5.2).
- **Significance Index** `SI = E[ (d_i/(d_i+tf_i)) · (RD/E(RD)) ]` (Eq. 5.4).
- **Cruciality Index** in three variants: Pearson `CRI(r)` (Eq. 5.6), Spearman `CRI(ρ) = 1 − 6Σδ_k²/(nrs(nrs²−1))` (Eq. 5.8), Kendall `CRI(τ)` (Eqs. 5.9–5.10).
- **Schedule Sensitivity Index** `SSI = sqrt(Var(d_i)/Var(RD)) · CI` (Eq. 5.11), estimator `σ̂_di · ĈI / σ̂_RD` (Eq. 5.12). SSI is attributed to PMBOK (2004).

Worked numbers are given for a 5-scenario example (Tables 5.1–5.3): for activity 2, CI=0.80, SI=0.94, CRI(r)=0.27, CRI(ρ)=0.30, CRI(τ)=0.20, SSI=0.23. For activity 9, CI=0.80 but CRI(ρ)=1.00 — i.e. *the measures disagree*, which is the point.

**Documented failure modes of the measures (Chap. 5, Sect. 5.4.2, Figs. 5.5–5.6).** These are directly load-bearing for this project:

- Parallel network (Fig. 5.5, after Williams 1992): activity 1 can push the project to 100 time units but has **CI = 1%**, while activity 2 has **CI = 99%** and negligible impact. CI conflates probability with impact.
- Serial network (Fig. 5.6): SI gives **identical values (1.0) for both activities**, and CRI shows the *opposite* risk profile, because "if the duration of an activity is deterministic (or stochastic but with very low variance), then its CRI is zero (or close to zero) even if the activity is always on the critical path."

**Merge bias (Chap. 5, Sect. 5.5.2, Fig. 5.8 / Table 5.4).** Three activities with mean 4 (values 3/4/5 equally likely): deterministic critical path = 8, but expected duration = 8.44. Chap. 10, Sect. 10.2.3 quantifies the assembly effect: with three merging predecessors each 50% likely to be on time, P(at least one late) ≈ **88%**; with each 85% on time it still approaches **40%**.

**Network topology and resource-scarceness descriptors (Chap. 8, Sect. 8.3).** Four normalised indicators in [0,1], used in the EVM accuracy study:

- **SP** (Serial/Parallel): 0 = fully parallel, 1 = fully serial; governs the maximal number of network levels.
- **AD** (Activity Distribution): width of the network across levels.
- **LA** (Length of Arcs): level distance of precedence relations.
- **TF** (Topological Float): shiftability of activities subject to the maximal level.
- Also CNC (arcs/nodes), OS (Order Strength, transitive relations over n(n−1)/2), CI (Complexity Index / reduction complexity, after Bein et al. 1992), and resource measures **RF** (Resource Factor), **RU** (Resource Use), **RS** (Resource Strength `(a_k − r_k^min)/(r_k^max − r_k^min)`), **RC** (Resource Constrainedness).

**Risk classification of activities (Chap. 5, Sect. 5.2.2).** Uncertainty can be expressed at three levels of statistical sophistication: exact distributions; **triangular with skewness** — "No risk / symmetric / skewed to the right (delays more likely) / skewed to the left (early finishes more likely)"; or a plain-language taxonomy — **Variation / Foreseen Uncertainty / Unforeseen Uncertainty / Chaos**. The book's own case data uses this taxonomy verbatim: Table 14.7 carries a "Risk class" column with values Chaos, Foreseen uncertainty (+), Foreseen uncertainty (−), Unforeseen uncertainty, Variation, alongside CI/SI/SSI/CRI per activity, for three real bridge projects (Mutum-Paraná II, Iguaçú III, Bermejo I).

**Drivers of forecast accuracy (Chap. 13, Sects. 13.3.3).** From >4,000 generated networks:
*Static:* network topology (SP) and activity criticality. "the more the project network looks like a serial network, the higher the accuracy of the EVM methods to predict the final project duration"; "the higher the activity criticality, the better the accuracy of the forecasts."
*Dynamic:* **schedule adherence (p-factor)** and the **review period / completion stage**. Early = first 30% completion, middle = 30–70%, late = last 30%. Lower p-factor → less accurate forecasts.

**Tracking-method selection (Chap. 5 Sect. 5.5.2 and Chap. 13 Sect. 13.4.3, Fig. 13.11).** SSI performs best for parallel networks, "followed by the CRI(r) and CRI(ρ) measures"; "when a project contains more and more serial activities (high SP values), the CI, SI and CRI(r) measures perform rather poor … Only the SSI performs reasonably well." Fig. 13.11: top-down EVM tracking is efficient for serial networks, bottom-up SRA-based tracking for parallel networks.

**EVM / Earned Schedule / p-factor (Chaps. 12–13).** `ES = t + (EV − PV_t)/(PV_{t+1} − PV_t)` (Sect. 12.2.4); `SPI(t) = ES/AT`; `SV(t) = ES − AT`. The book proves the classic `SPI` is structurally broken at project end — since EV = PV at completion, **SPI = 1 always**, so "SPI gives a signal that the project finishes within time although it is 3 weeks late" (Fig. 12.9, Table 12.1), while SPI(t) < 1 correctly. **p-factor** (Eq., Sect. 13.2.1): `p = Σ_i min(PV_{i,ES}, EV_{i,AT}) / Σ_i PV_{i,ES}`, with effective earned value `EV(e) = EV(p) + R%·EV(r)`. ProTrack's accuracy metrics (Table 15.1): **MPE** = mean relative signed error, **MAPE** = mean absolute relative error, over all review periods T.

**Critical Chain / Buffer Management (Chap. 10).** Six-step recipe: aggressive estimates → ALAP resource-feasible schedule → identify critical chain → buffer positions → buffer sizes → insert. Sizing: the 50% rule, or the root-sum-square rule `PB = 2·sqrt(Σσ_i²)`, with the worked example FB₄₋₆ = 1.6→2, FB₈₋₁₂ = 2·sqrt(2²+1.6²+2²) = 6.5→7, FB₁₀₋₁₁ = 3.3→4, PB = 2·sqrt(1.2²+2²+1.6²+1.2²+1.2²) = 6.6→7 (Table 10.2, Sect. 10.4). Buffer management zones (Fig. 10.15): green OK / yellow watch-out / red action, with thresholds a function of the proportion of project completed. Explicit criticism (Sect. 10.6.4): buffer sizing ignores **resource scarceness**, and "knowledge about the scarceness of resources should also be taken into account when sizing buffers."

**Robust schedules via controlled slack (Chap. 4, Sects. 4.3.3–4.3.4, Figs. 4.9–4.10).** Deliberately retain a fraction of each activity's slack: NPV(BEF) = −175,825,766.34 (ESS, 0% slack), −173,239,292.83 (25%), **−171,244,472.76 (50%)**, −169,659,672.86 (75%), −168,362,457.85 (LSS, 100%). Conclusion: "the insertion of extra slack, as a kind of safety time buffer, protects the project duration from unexpected changes in the activity duration estimates without harming the net present value too much."

**Time/cost trade-off and modes (Chap. 3, Chaps. 7–8).** Unit crash cost `UCC = (NC − CC)/(ND − CD)` (Chap. 3, Sect. 3.2.1). The discrete time/cost trade-off problem is posed under three objectives, including the **complete horizon**: "the generation of an efficient time/cost profile over the set of feasible project durations … all the efficient points (T, C)" (Sect. 3.2.2) — i.e. the same object the project's ε-constraint frontier computes. The PSG discussion states the non-obvious optimality result: because total cost = activity cost + penalty × overrun, "players who are able to schedule the project within the target deadline δ_n do not necessarily generate the best overall schedule. Indeed, depending on the value of the penalty cost, it can be advantageous to schedule the project with a completion time δ*_n longer than the target deadline" (Sect. 3.4.3, Fig. 3.9). Schedule-quality assessment via bounds (Sect. 7.4.2–7.4.3): critical-path bound, resource bound `ceil(Σ_i r_ik d_i / a_k)`, and the four-step critical-sequence bound (Table 7.5, bound 21 vs optimum 25).

**Activity assumptions, preemption, fixed work, fast tracking (Chap. 8, Sects. 8.4.1–8.4.2).** "allowing preemption in the RCPSP has almost no effect on both the lead time and the resource utilization when the resource availability a_k is fixed … the task splitting option … is no good alternative"; the shift from fixed duration to **fixed work** (DTRTP) improves lead time by **≈21%** and resource utilization from **≈75% to 94% or more**; within-activity fast tracking gives **≈15%** improvement for fixed-duration activities but adds little on top of fixed work. With setup times (0/25/50/75/100% of duration), fast tracking still yields 0.11%–1.53% average improvement at 75% setup, up to 6.40% at small setup.

**Learning effects, and why a baseline misleads (Chap. 8, Sect. 8.4.3; Chap. 9).** Three schedules SO (no learning) = 48, SL (learning-aware) = 49.26, SR (realistic, learning ignored then observed) = 50.30; only **7.53%** of instances have absolute deviation < 1% while **≈78%** deviate >10%. Early detection pays: incorporating learning at 25% progress captures 55% of the maximum achievable improvement, 37% at 50%, 13% at 75%.

**Work continuity / resource idle time (Chaps. 8–9).** Objective `min Σ_g c^w_g (FG_g − SG_g)` (Eq. 8.1). Westerschelde: crew idle time cut **165 → 107 days**, freezer idle **343 → 5 days**, identical 380-day duration, saving **€1,083,600** (freezer €3,000/day, crew €1,200/day). Table 9.3 gives the explicit trade-off surface over number of freezing machines (1–13) × (deadline, crew idle time, freezer idle time).

---

## 2. Concrete proposals

### P1 — Replace the degenerate `duration_factor` regression target with a skewness/risk-class head, and gate the continuous head on informativeness

**What to change.** DSLIB's three-point estimates (a, m, b) per activity define a *shape*, not just a scale. Add a **categorical head** predicting the risk profile implied by (a, m, b) — the book's own taxonomy: no-risk (`a = m = b`), symmetric (`m − a ≈ b − m`), right-skewed (`b − m > m − a`), left-skewed — refining it into the four operational classes used in Table 14.7 (Variation / Foreseen uncertainty / Unforeseen uncertainty / Chaos) via the normalised half-width `(b − a)/(2m)` and the skewness statistic. Replace the single Smooth-L1 target `duration_factor = E[d]/d_plan` with a **two-part target**: a 4-class softmax over risk class, plus a *conditional* continuous head trained only on the non-degenerate slice. Additionally, decouple the label from `d_plan`: the book's baseline is the estimate itself, so `E[d]/d_plan ≡ 1` by construction for symmetric profiles; instead target the **normalised dispersion** `σ/μ = (b − a)/(a + 4m + b)` (Eqs. 2.1–2.2), which is non-degenerate for every activity that has any spread at all.

**Where it lives.** predictive (+ data/label construction).

**Expected effect.** The degenerate 85% collapses into a *well-defined majority class*, which is an honest, measurable prediction problem rather than a fake regression. Classification accuracy / macro-F1 over risk class, plus the within-10% band restricted to the ~13% informative slice, becomes the headline. The continuous head stops being penalised for a label it cannot and should not move. Directly attacks the mechanism behind W1 and the "only ~13% informative" observation W5.

**Effort.** Low–medium (relabel + head swap + stratified metric plumbing).

**Risk.** Low. Worst case the class head reproduces the constant-majority baseline; that is itself a reportable, honest result.

**Validation.** Stratified CV reporting (i) macro-F1 and per-class recall for risk class, (ii) R²/MedAE/within-band on the informative slice only, (iii) a permutation/shuffle control on the (a, m, b)-derived features. Compare against (a) the book's rule-based classifier computed directly from (a, m, b) — the book's Sect. 5.2.2 rules are exact and provide a *free, strong baseline* that any learned head must beat to be worth keeping.

---

### P2 — Add Monte-Carlo SRA sensitivity and topology/scarceness features as first-class node and graph inputs

**What to change.** Implement the Chap. 5 Monte-Carlo protocol (Sect. 5.2.3): per project, sample each activity from its triangular/beta CDF, recompute the critical path, repeat `nrs` times, and compute for every activity CI, SI, CRI(ρ) and especially **SSI** (Eqs. 5.1–5.12). Feed these as (i) **additional task-node features** and (ii) **graph-level conditioning** into the HGT fusion MLP. Add the Chap. 8 Sect. 8.3 descriptors: per project **SP, AD, LA, TF** (topology) and **RF, RU, RS, RC** (scarceness); per activity, the **merge-bias exposure** = number and dispersion of its immediate predecessors' paths (Chap. 5, Fig. 5.8 / Table 5.4; Chap. 10, Sect. 10.2.3) and the total float `tf_i`. The book supplies the justification for which of these to trust: SSI is the best-performing measure and the only one that survives high SP; CI, SI and CRI(r) are documented to fail (Figs. 5.5–5.6), so SSI and CRI(ρ) should be the primary features, CI/SI secondary.

**Where it lives.** predictive + solver (the same precomputed SSI/CRI table can feed the solver's pruning, see P5).

**Expected effect.** Supplies the delay-explanation signal the HGT currently lacks — expected_delay currently has R² ≈ 0.02 because nothing in the graph encodes *where variability propagates*. SSI is a closed-form proxy for "if this activity slips, how much does the project move", which is precisely the residual the delay head should be finding. Should move delay R² above the constant baseline (attacks W2), and give `uncertainty_sigma` a physically meaningful input.

**Effort.** Medium (build the simulator; per-project cost controlled by `nrs` and caching).

**Risk.** Medium. Spearman dependence between SSI and the target is real but moderate (the book's own Table 14.7 shows SSI values of 0 for many high-SI activities); there is a leakage risk if the simulator uses the held-out project's realized outcome — it must be built *only* from (a, m, b) and the precedence DAG.

**Validation.** Ablation: HGT with vs without SRA features, per head, over the same 10 folds; report ΔR² and ΔSpearman on delay and σ. Additionally report the **skill score against the book's own PERT baseline** — i.e. against `σ_PERT = sqrt(Σ_{critical path} ((b−a)/6)²)` (Eq. 2.2) — since that is the strongest classical competitor and the one a practitioner would actually use.

---

### P3 — Redirect SSL Phase 0 from feature-masking to a risk-propagation pretraining objective

**What to change.** The current Phase 0 masks task nodes by zeroing the 18 features and reconstructs them with Smooth L1, validated on a split taken from within the masked set — and it demonstrably fails (W4). The diagnosis the book supports: reconstructing features is nearly trivial in a corpus where the dominant labels are constant, and the val split is drawn from the masked set so it measures interpolation, not transfer. Replace it with a **schedule-risk pretraining task**: for each training project, generate Monte-Carlo realizations (PERT draws, Sect. 2.4.1, or CDF inversion, Sect. 5.2.3) and pretrain the encoder to predict, per activity, the *simulated* outcomes — realized float bucket, whether the activity became critical in that realization (the CI numerator), and the realized project-duration delta attributable to that activity (the CRI numerator). Mask **edges** (set a precedence arc to absent) rather than features, and require the model to predict the resulting float/criticality change; this is a genuine graph-structure task on a DAG, and it is the task the book's own merge-bias analysis (Fig. 5.8) shows is non-trivial.

**Where it lives.** ssl.

**Expected effect.** Gives Phase 0 a target with variance and graph structure. Even a partial success turns LP-FT into a warm start with real information, which is what W4 says is currently absent. If it still shows no gain, that is a *strong, publishable* negative result, because the pretraining task is now known-nontrivial.

**Effort.** Medium (simulator reuse from P2; new masking/objective code).

**Risk.** Medium–high — this is the most likely of the six to fail, for exactly the reasons W4 already documented. Justify it by wiring the abandonment criterion up front.

**Validation.** Three-way ablation under identical folds and seeds: from-scratch / current Phase-0 MAE / new risk-propagation SSL; pre-register an abandonment rule (e.g. drop SSL if it does not beat from-scratch by >1 SE on delay R² and within-band in ≥7 of 10 folds). Report val curves against a *held-out-project* val split, not a within-masked-set split — the current split design is a plausible cause of the reported no-benefit.

---

### P4 — Rebuild evaluation around the book's accuracy protocol: stratified, stage-conditioned, and honest about degeneracy

**What to change.** Four concrete edits:

1. **Stratify every metric by informativeness.** Because CRI is structurally zero for low-variance activities even when they are always critical (Fig. 5.6), and because 85% of activities sit at `E[duration_factor] = 1.0` exactly (W1), report all metrics on three disjoint slices: `a = m = b` (no risk), symmetric, and skewed. A single unstratified R² is dominated by a subset on which no method can differ.
2. **Replace/augment the accuracy band with MAPE and MPE** as defined in Table 15.1 — mean absolute relative error and mean *signed* relative error over all review periods. MPE's sign tells you whether the model systematically over- or under-estimates, which R² cannot, and it is the measure the book's own tool reports.
3. **Report by completion stage**, using the book's exact boundaries (first 30%, 30–70%, last 30%; Sect. 13.3.3). The book's result is that accuracy is *worst early and best late* (and that SPI-family measures degrade late), so a single aggregate number conflates two regimes. For a schedule-forecast system this is the single most decision-relevant cut.
4. **Add the merge-bias correction to the baseline.** Instead of comparing to a constant and to PERT-critical-path length, compare to the PERT length **plus** the simulation-based expected elongation at merge points (Table 5.4: 8 → 8.44). The project's skill score is currently measured against an optimistic classical baseline; correcting the baseline makes the claim defensible and simultaneously quantifies how much of the "skill" was really merge bias.

Also add the book's **p-factor-style adherence diagnostic** as a data-quality statistic per project (`p = Σ min(PV_{i,ES}, EV_{i,AT}) / Σ PV_{i,ES}`, Sect. 13.2.1) if any realized/actual durations exist in DSLIB; if they do not (likely), state explicitly that this is the one evaluation axis the dataset cannot support.

**Where it lives.** evaluation.

**Expected effect.** Immediately changes conclusions for the better without touching a model: the "R² ≈ 0.02 on delay" and "near-constant baseline on duration_factor" results become quantified, slice-specific statements. Removes the largest reviewer objection available against this work — that the target and the metric are both degenerate by construction.

**Effort.** Low. **Risk.** Low.

**Validation.** Re-run the existing frozen checkpoints and report the full stratified × staged metric matrix; check that the previously reported headline numbers are recoverable as marginal aggregates of the new table (consistency check).

---

### P5 — Solver: multi-measure pruning, fixed-work modes, and a penalty-aware efficient frontier as the primary output

**What to change.** Three edits to the CP-SAT half:

1. **Replace CI-only pruning with an SSI/CRI(ρ)-based rule.** The book demonstrates with two minimal counterexamples that CI can rank the highest-impact activity at 1% (Fig. 5.5) and that CI, SI and CRI(r) "perform rather poor" on serial networks while **only SSI performs reasonably well** (Sect. 5.5.2). Prune mode alternatives by SSI (with CRI(ρ) as tie-break), keeping CI only for parallel-heavy graphs. This directly protects the pruning from the documented failure mode.
2. **Define crashing modes as fixed-work (duration, resource) pairs** rather than arbitrary mode lists, per Sect. 7.5.2 / Sect. 8.4.1. The book's numbers justify it: fixed work buys ≈21% lead time and 75%→94% resource utilisation, whereas **preemption buys almost nothing** when resource availability is fixed. So: drop preemption from the mode space (it inflates the model for no gain), keep fixed-work combinations.
3. **Emit the penalty-inclusive complete time/cost profile as the headline artefact.** The book's PSG result (Sect. 3.4.3, Fig. 3.9) is that the cost-minimising completion time is the minimiser of activity cost + penalty × overrun, and that **meeting the deadline is not always optimal** — the optimum lies at a slope breakpoint of the profile. So expose `δ*_n` (argmin over the frontier of TCC + penalty·max(0, T − δ_n)), not just the frontier. This turns the ε-constraint output from "a Pareto set" into "a decision".

**Where it lives.** solver.

**Expected effect.** (a) Lower regret at equal pruning aggressiveness, or equal regret at higher aggressiveness; (b) smaller, better-conditioned mode space and faster solves; (c) a directly actionable output that a project manager can use, matching the book's framing of the frontier as a decision tool.

**Effort.** Medium. **Risk.** Medium (pruning-rule change can regress; the fixed-work reformulation changes instance semantics and must be reported as a modelling change, not a tuning one).

**Validation.** Regret against **proven unpruned optima** on the same instance subset (already the project's methodology — keep it, it is stronger than the book's bounds), plus the book's three bounds (critical-path, resource `ceil(Σ r_ik d_i / a_k)`, critical-sequence, Sect. 7.4.2) as fallbacks on any instances where pruning changes but proof is unavailable. Ablate pruning rule (CI vs SSI vs SSI+CRI(ρ)) holding instances and budget fixed. Sanity-check the penalty-aware argmin against a brute-force sweep on small instances.

---

### P6 — Add a buffer / robustness head and a slack-fraction target, sized with resource scarceness

**What to change.** Add a fourth decoder output: a per-activity **retained slack fraction** (the book's 0/25/50/75/100% slack construction, Sect. 4.3.4, Figs. 4.9–4.10) and, at project level, a **project/feeding buffer size**. Size buffers with the RSR rule `PB = 2·sqrt(Σσ_i²)` (Sect. 10.4) or the 50% rule, then apply the book's explicit correction in Sect. 10.6.4: *scale the buffer by resource scarceness* (RC/RS from Sect. 8.3.2), for which the book states the rationale — "the impact of potential delays due to resource unavailability depends on the scarceness of these resources." Emit the buffer-management zones (green/yellow/red as a function of proportion completed, Fig. 10.15) so the output is interpretable. Replace/augment `uncertainty_sigma` with this: σ predicts a distribution, a slack fraction prescribes an action.

**Where it lives.** predictive + solver.

**Expected effect.** Converts the third head from a diagnostic into a decision variable, and gives the solver a principled robustness objective that is not simply "add float". The book documents a real, quantified trade-off (50% slack costs 2.6% of NPV range while restoring deadline protection), so the target is well-posed and bounded rather than arbitrary.

**Effort.** Medium–high (new target construction, interaction with the existing lp-FT pipeline and the solver's constraint set).

**Risk.** Medium. The DSLIB realizated outcomes may not exist, in which case slack fraction is a *schedule-derived* label (computable from the graph alone via forward/backward pass — safe), while buffer *adequacy* is not measurable and must be reported as a design choice rather than a validated result. Be explicit about that distinction.

**Validation.** Since true post-hoc buffer adequacy needs realized durations: (i) validate slack-fraction prediction the same way as the other heads (CV, within-project Spearman); (ii) validate buffer sizing via *simulation* — inject the DSLIB three-point uncertainty, run the book's Monte-Carlo (Sect. 5.2.3), and measure achieved on-time probability and mean overrun for buffer sizes {0, RSR, RSR×RC, 50%-rule}; (iii) report the deadline-protection vs cost curve in the style of Fig. 4.10 so the trade-off is visible.

### Not proposed (deliberately)

- **Rebuilding shift nodes as a learned entity.** W3 is supported, not solved, by the book: time-switch constraints and the day/d&n/dnw shift patterns (Sect. 2.2.4) are treated throughout as a *constraint/calendar* mechanism, never as a graph node with latent state, and the book never reports a case where calendar topology carried independent signal. The only cheap, low-risk action is to fold shift into **calendar-adjusted effective durations** (working-time ratio) as a feature and drop the shift node type — that is a simplification (fewer edge types, faster, cleaner), not an improvement claim. Given 62/88 projects are Mon–Fri 8h with empty holiday lists, expect no measurable gain; treat it as ablation hygiene and report it as such alongside the existing shift ablation.

---

## 3. Weakness coverage

| Weakness | Addressed by | How / strength |
|---|---|---|
| **W1** duration_factor near-degenerate (85% exactly 1.0) | **P1** (primary), **P4** (primary) | P1 removes the degenerate label by construction (target `σ/μ` and risk class instead of `E[d]/d_plan`). P4 makes the degeneracy an explicit, stratified reporting dimension rather than a hidden confound. The book explains *why* it is degenerate: symmetric triangular profiles have zero skewness, and the book's own classification treats "no risk" and "symmetric" as distinct, informationally-poor classes. **Strong.** |
| **W2** HGT ≈ constant baseline on duration_factor (delay R² ≈ 0.02) | **P2** (primary), **P4** (secondary) | P2 supplies SSI/CRI(ρ)/CI + merge-bias + topology features, i.e. an explicit encoding of "where variability propagates", which is the missing signal. P4 removes the optimistic PERT baseline that suppressed measured skill. **Partial-to-moderate** — the book gives features and baselines, not architecture; it cannot guarantee the HGT exploits them. |
| **W3** shift nodes carry no information | **P4** only, indirectly; see "Not proposed" | The book corroborates the finding (shift/time-switch is a calendar constraint, day/d&n/dnw patterns, Sect. 2.2.4) but offers no mechanism by which shift entity would gain signal. Recommendation: fold shift into effective-duration/working-time-ratio features, drop the node type, report as simplification. **Weak / negative.** |
| **W4** SSL ablation showed no benefit | **P3** (primary), **P4** (contributing) | P3 replaces the trivial feature-reconstruction task with a nontrivial risk-propagation task and fixes the within-masked-set val split, which is a plausible cause of the null result. P4's stratified metrics make a real (or null) effect visible instead of averaged away. **Partial** — this is the least likely proposal to succeed; a well-instrumented failure is the realistic floor. |
| **W5** only ~13% of activities carry informative dispersion | **P1** (primary), **P4** (primary) | P1 gates the continuous head and adds the risk-class head so the informative 13% is modelled explicitly rather than swamped. P4 stratifies every metric by dispersion class. **Strong.** This is the weakness the book is most useful for: it turns a "small data problem" into a "mis-specified target problem". |

**Not addressed by any proposal:** the underlying data scale (88 projects / 4,732 activities) is untouched — the book has no transferable corpus (its three real networks are 28-activity bridge projects, a 137-activity water plant, an 11-activity tunnel unit repeated 26 times, plus >4,000 *synthetic* networks generated by RANGEN/ProTrack, not real construction data). No proposal adds real training signal.

---

## 4. Verdict for THIS project: **medium**

**Honest reason.** This is a *textbook-and-monograph*, not a method paper, publishing no ML architecture, no graph representation learning, no self-supervised objective, and no training procedure. It therefore cannot fix the two weaknesses that are actually about the model — W2 (HGT no better than a constant) and W4 (SSL adds nothing). Anyone hoping this citation will make the HGT beat the baseline should be told plainly that it will not.

What it *does* do, and why the verdict is medium rather than low, is give the project a complete, citable, numerically specified vocabulary for the half of the system that is currently under-specified: the **targets, the features, the baselines, and the metrics**. Concretely and non-trivially:

- It proves (Figs. 5.5–5.6) that the Criticality Index used by this project's solver pruning can rank the most impactful activity at 1% and can give identical SI to activities with opposite risk — with two minimal counterexamples. That is a **direct, citable indictment of an existing design choice**, and it is fixable (P5).
- It proves (Table 12.1, Fig. 12.9) that SPI-family time measures are structurally unreliable at project end (SPI ≡ 1) and supplies SPI(t), ES, p-factor and MPE/MAPE as the repairs — directly relevant to the project's evaluation half (P4).
- It explains W1 and W5 **structurally**, not as modelling failures: symmetric triangular profiles carry no skewness, and "no risk" is a distinct class. The 85% degeneracy is a property of the label construction the book itself would have avoided (P1).
- It quantifies merge bias (8 → 8.44; 88% / 40% assembly lateness) — a systematic optimism in the baseline the project's skill score is measured against (P4).
- It supplies SSI, CRI variants, and the topology/scarceness descriptors (SP/AD/LA/TF, RF/RU/RS/RC), each with published evidence about when they work (P2, P5).
- It supplies the exact Monte-Carlo SRA algorithm the project needs to build anyway (Sect. 5.2.3), and ready-made buffer-sizing rules with a stated correction for resource scarceness (P6).

Realistic upside: P1 + P4 reframe the headline results honestly and probably improve the reported numbers immediately, without model changes; P2 is the best shot at actually beating the constant baseline on delay; P5 is a defensible correctness fix to the solver. P3 and P6 are speculative.

### What the paper CANNOT help with

- **No ML.** Nothing about GNNs, HGTConv, residual/gated message passing, readout design, LP-FT, or why a heterogeneous graph transformer underperforms. It cannot tell you how to make duration_factor or delay predictable.
- **No SSL.** No pretext-task design, no masking strategy, no transfer evidence. P3 is extrapolation from the book's *risk-simulation* content, not from any SSL result in it.
- **No stochastic RCPSP formulation or solver.** Multi-mode is treated conceptually with references (Sect. 7.5.2, Table 7.6) and the book explicitly excludes exact algorithms ("outside the scope of this book", Sect. 7.4). It offers no CP-SAT model, no ε-constraint method, no Pareto-frontier algorithm.
- **No realistic ML-scale data.** DSLIB/PSLIB is unrelated to the book's data; the book's own real cases are 3 projects of 11–137 activities plus 3 small bridge case studies, and its 4,000+ networks are synthetic.
- **Single-project, largely deterministic-baseline framing.** Multi-project stochastic scheduling is listed as *future work* (Sect. 16.5) — so it is silent on exactly the multi-project dimension of a 88-project corpus, and on cross-project transfer.
- **No realized-outcome / progress data for DSLIB.** EVM (SPI, SPI(t), ES, p-factor, MPE/MAPE) is untestable here unless DSLIB ships actual progress records; if it does not, Chapter 12–13 content is conceptual framing only, and P4's p-factor element must be dropped.

### Reference note for the write-up

When citing, use the book's own structure rather than page numbers: Chap. 5 Sect. 5.3.4 (SSI, Eqs. 5.11–5.12); Sect. 5.4.2 (counterintuitive examples, Figs. 5.5–5.6); Sect. 5.5.2 (topology dependence of the measures); Sect. 5.2.3 (Monte-Carlo protocol); Sect. 5.2.2 (risk classification of durations); Chap. 4 Sects. 4.3.3–4.3.4 and Fig. 4.10 (%slack robust schedules, NPV values); Chap. 8 Sect. 8.3 (SP/AD/LA/TF, RF/RU/RS/RC); Sect. 8.4.1–8.4.2 (fixed work ≈21%, preemption ≈0%, fast tracking ≈15%, setup-time results); Chap. 10 Sects. 10.3.3–10.3.6 and 10.6.4 (buffer sizing and its resource-scarceness gap); Chap. 12 Table 12.1 / Chap. 13 Sect. 13.3.3 (SPI ≡ 1 failure, ES/SPI(t), p-factor, static and dynamic drivers of accuracy); Chap. 15 Table 15.1 (MPE/MAPE); Chap. 2 Eqs. 2.1–2.2 (three-point moments); Chap. 3 Sect. 3.2.2 and Sect. 3.4.3 (complete time/cost profile; deadline overrun may be optimal).
