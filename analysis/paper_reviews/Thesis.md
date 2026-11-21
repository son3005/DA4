# Thesis — Van de Vonder (2006), *Proactive-reactive procedures for robust project scheduling*
K.U.Leuven, Faculteit Economische en Toegepaste Economische Wetenschappen, dissertation nr. 247 (advisor W. Herroelen).

---

## 1. Theme and what the document contributes

This is a 2006 operations-research monograph on **proactive-reactive RCPSP under stochastic activity durations**, built around a *schedule-stability* objective rather than makespan. It is not a machine-learning paper: there is no learning, no graph neural network and no multi-mode model. Its value for the present project is that it supplies (a) a fully worked, simulation-validated **objective function for the "risk" axis**, (b) cheap algorithms that convert variance estimates into concrete schedule decisions (buffers, resource allocation, execution policy), and (c) an unusually disciplined **evaluation protocol** that explains exactly the failure mode the target system is suffering from (predictive-component gains that vanish downstream).

### 1.1 The objective the thesis optimises (and the target system lacks)

- Solution robustness / stability cost, Eq. 2.2–2.3: `Δ(S⁰,Sᵀ) = Σ_j w_j |s⁰_j − sᵀ_j|`, minimised in expectation, `Σ_j w_j E|s⁰_j − sᵀ_j|`. `w_j` is the "marginal cost of starting activity j later or earlier than planned" — internal (storage, re-booking, workforce nervousness) and external (subcontractor renegotiation, penalty clauses) stability costs.
- Quality robustness, TPCP: `P(sᵀ_n ≤ δ_n)`, the probability the project does not exceed its due date `δ_n`.
- Composite objective, Eq. 2.12: `F( P(sᵀ_n ≤ δ_n), Σ w_j E|sᵀ_j − s⁰_j| )` — explicitly with `F(·,·)` **assumed not a priori known** and the relative importance unknown to the decision maker. That assumption is precisely the justification for an ε-constraint Pareto frontier.
- `w_p = w_n / w_avg` is identified as "the driving force of the trade-off between stability and makespan" (§2.3, §3.3).
- Evaluation of `Σ w_j E|s⁰_j − sᵀ_j|` is intractable analytically (PERT is #P-complete, Hagstrom 1988), so the thesis evaluates everything by **simulation**, and therefore treats the reactive execution policy as part of the objective.

### 1.2 The two-stage architecture

Initial schedule `Sᵁ` → resource allocation `R` (Ch. 4) → buffer insertion `φ` (Ch. 5) → reactive policy `χ` (Ch. 7). Ch. 6 relaxes this into an integrated one-stage metaheuristic. Ch. 8 runs a **2⁴ full factorial design over (τ, υ, φ, χ)** on 480 PSPLIB J30 + 600 J120 instances with 100 training and 100 test execution scenarios each.

### 1.3 Chapter-by-chapter specifics worth citing

| Ch. | Contribution | Headline numbers |
|---|---|---|
| 3 | Trade-off makespan vs. stability; RFDFF (resource-flow-dependent float factor) `α_i = β_i/(β_i+λ_i)`, `s_i = sᵁ_i + α_i·float(i)`; CC/BM comparison | At total buffering = 50% of critical-chain length, RFDFF's stability cost is a fraction of CC/BM's at equal due date; CC/BM's TPCP advantage *shrinks and goes negative* for large `w_p` because of "critical chain delay" (activity 2 only starts at 1.5). Penalty example: Berlaymont delivery date, 221,000 €/month of delay. |
| 4 | **MABO** myopic activity-based robust resource allocation; unavoidable resource arcs, Theorem 1 / Eq. 4.1; lower bounds LB0, LB1 (Alg. 4.2), LB2 (Alg. 4.3) | MABO "among the best on PSPLIB J30 and the very best for larger instance sizes", "< 0.6 s on PSPLIB J120" average, while MIP formulations "explode exponentially". |
| 5 | Buffer-insertion algorithms: RFDFF, VADE (`min v_j/σ_j`, tie-break `max Σ w_i`), **STC**, improvement heuristic, tabu search, exact branch-and-bound | STC: `stc(j) = γ_j·w_j` with `γ'_j = Σ_i P(d_i > s_j − s_i − LPL(i,j))` (Eq. 5.4) under two explicit assumptions — (a) predecessor starts on time, (b) only one activity disrupts at a time. Surrogate objective Eq. 5.6 with MSPF exists but "it became very difficult to obtain satisfying results" when used in search. STC ≈ 2 s on J120. Exact algorithm: stability 18.89 vs STC-D 19.00 vs STC 21.22, but **427.51 s** vs 0.02 s and <10⁻² s; 67/80 instances solved to optimality; pruning removes >99% of nodes (visits ~10⁶ of >10¹⁰). |
| 6 | All-minimum-duration-schedule branch-and-bound; Metaheuristic 1 (path relinking + STC); Metaheuristic 2 (buffer vector β integrated into the SGS representation) | J30: 120/480 instances have `RS=1` → unique optimal schedule; 25 instances have >10,000 alternative optima. Near-optimal initial schedules (Δ>0) hardly help once STC buffers are added (Fig. 6.1 vs 6.2) → recommendation: spend the budget on Δ=0 plus STC. Metaheuristic 2: 131.68 vs STC 150.07 on J120, better on >500/600 instances, 62.3 s vs 1.69 s. |
| 7 | Robust SGSs: **robust parallel SGS = railway scheduling** (`t ≥ s⁰_j`), **robust serial SGS** (schedules each activity at the feasible position closest to `s⁰_j`, ties broken toward earlier); priority lists EBST/LST/LW/LAN/RND, dynamic EPST/MC; basic sampling, time-window sampling; ILS for the weighted earliness-tardiness (WET) problem | Proof that the stability objective is a **non-regular** performance measure, so Kolisch's guarantees ("serial SGS → active set contains an optimum") **do not carry over** (§7.3.2 compared with Kolisch 1996b). Sampling uses 11 lists × 4 SGS = 44 candidates per decision time; EBST1 accounts for 64.03% of selections, yet non-robust SGSs (~7%) and backward lists (~9%) are selected often enough that "excluding them would deteriorate results substantially". TW sampling beats basic sampling; ILS is slightly better but needs >3× time. |
| 8 | 2⁴ factorial over (τ,υ,φ,χ); overfitting detection via disjoint scenario sets; sensitivity to variability, due date, `w_p` | Main effects J30: `b_φ = −119.74 (t=−142.21)`, `b_χ = −18.55 (t=−22.03)`, `b_τ = −6.12 (t=−7.27)`, `b_υ = −5.93 (t=−7.04)`. J120: `b_φ = −1540.69 (t=−146.73)`, `b_χ = −674.99 (t=−64.28)`, `b_υ = −146.82 (t=−13.98)`, **`b_τ = −2.34 (t=−0.22, NOT significant)`**. Stability gap GP: J30 341.53 → 30.04; J120 5012.37 → 110.60. Buffer insertion alone closes **94%** of GP (plain STC 93%); all non-buffer techniques together close only 34% (J30) / 59% (J120). Interaction `b_φχ = +508.31 (t=+48.41)`: buffers devalue a robust repair policy, but `b_χ + b_φχ < 0`. **`b_υ + b_υχ ≈ 0`**: resource-allocation robustness is *completely neutralised* by a robust repair policy. Overfitting (Table 8.9): STC 450.85→452.35 (train→test) vs STC-D 356.10→391.33. Low variability: buffers give a 76% reduction and reach 98% of GP. Tight due date: `b_χ` overtakes `b_φ`. `w_p = 5`: ≈10% stability improvement for all φ≠NONE procedures (row 16: 110.60 → 99.72). |
| 9 | Risk-management framework: activity *groups* (grouped by risk structure, not by WBS), slider-bar flexibility ⇒ `w_j`, scenario-based 3-point elicitation, Poisson aggregation to activity level, real construction project | Elicitation: worst case `b` with frequency `ζ(b)`, best case `a` with frequency `ζ(a)`, overall rate `q`; validation `q ≥ ζ(a)+ζ(b)`; the mode is **derived, not asked**: `c = a + (b−a)/(1 + ζ(a)/ζ(b))` (Eq. 9.1), "project managers often struggle to estimate c because of the fuzziness inherent to the 'most likely' concept. We propose to calculate c instead." Activity rates: `λ_j = (v_j / Σ_{i∈AG} v_i)·q`, `v_i = u_i` for duration-independent risks, `v_i = d*_i·u_i` for duration-dependent ones (Eq. 9.9); simulated `d_j = d*_j + Σ_l x_l` (Eq. 9.10); refit `c_j = 3E(d_j) − a_j − b_j` (Eq. 9.11). Case: activity 61 (wide slab floor plates) — `a₆₁=1, b₆₁=6, c₆₁=1`; MS Project deterministic makespan 36 working days but `P(sᵀ_n ≤ 36) = 0`; a 90% service level requires 48 days, i.e. a **12-day project buffer**; intermediate stability losses 804; `w_n=100` → stability cost 824; STC schedule → 182 but TPCP 82%; `w_n=500` → 347 and TPCP back to 90%. |

Assumptions the thesis itself declares (Table 2.2) matter for transferability: **"Activities have a single execution mode"**, only renewable resources, no generalised precedence, deterministic resources, stationary and known duration distributions.

---

## 2. Concrete proposals

### P1 — Use the learned delay probability as STC's starting-time criticality, and make buffer insertion the bridge from prediction to schedule
**Where:** solver (consuming predictive output).

**What to change.** Implement the STC heuristic (Ch. 5) on top of the CP-SAT baseline. Keep the thesis's iteration exactly: compute `stc(j) = γ_j·w_j`, list activities by decreasing `stc`, add one time-unit of buffer in front of the current activity (delaying it and its transitive successors in `G(N,A∪R)`), accept only if `s_n < δ_n` and `Σ stc` improves, terminate when `stc(j)=0`. Then change the *estimator of γ*: the thesis approximates `γ'_j = Σ_i P(d_i > s_j − s_i − LPL(i,j))` under two explicit simplifications (predecessor starts on time; only one disruption at a time). The system already has a better estimator — the cascading decoder's **hurdle head `P(delay>0)`**, computed with HGT message passing over the graph, i.e. conditioned on predecessors rather than assuming they start on time. Use `γ_j = max(hurdle_prob_j, γ'_j)` as an upper envelope (or a learned combination), keep `LPL(i,j)` over the transitive closure `T(A∪R)` as the thesis does, and report the composite objective Eq. 2.12.

**Expected effect.** This is the missing link between the predictive half and the optimisation half: `uncertainty_sigma` and `expected_delay` currently do not produce any schedule decision. Buffer insertion has the **largest measured effect of any technique in the thesis** (`b_φ = −119.74, t=−142.21` on J30; `−1540.69, t=−146.73` on J120) and closes 93–94% of the entire stability gap, at ≈2 s per 120-activity network. It also gives the "risk" axis a *behavioural* definition (realised start-time deviation, service level) instead of a proxy.

**Effort:** medium (STC itself is trivial; the work is the simulator + activity weights). **Risk:** medium — needs `w_j`, which DSLIB may not carry; and STC's quality degrades with poor σ (W5). Mitigate by gating on the informative-dispersion subset (P3) and by reporting TPCP alongside stability so quality robustness is not silently traded away (Ch. 8 shows buffers can hurt TPCP under high variability + tight due date).

**Validation.** Held-out projects, two disjoint scenario sets. Compare (i) no buffers, (ii) STC with `γ'` from Eq. 5.4, (iii) STC with the HGT hurdle probability, using railway scheduling (robust parallel SGS) as the reactive policy during simulation; report stability cost, TPCP, and the stability gap closed, with a paired test across projects. Also verify that STC does **not** overfit — the thesis shows STC has almost no train/test gap (450.85→452.35) whereas its own improvement phase does (356.10→391.33).

---

### P2 — Replace the `shift` entity with resource-flow edges, and aggregate the DAG branch over the transitive closure `T(A∪R)`
**Where:** predictive (graph construction / data).

**What to change.** Two connected edits. (1) Every stability-relevant quantity in this thesis is defined on `G(N, A∪R)`, the union of precedence arcs and the **resource flow network** `R` — RFDFF's `α_i`, STC's `LPL(i,j)` and `γ_j`, MSPF, the unavoidable-arc test of Eq. 4.1. The system's graph instead carries `shift` nodes which W3 shows are near-empty (62/88 projects are Mon–Fri 8h, holiday lists usually empty; ablation shows no gain). Drop the shift entity and spend the freed capacity on `R`: compute the one-pass resource-flow network of Artigues et al. (2003) for a baseline schedule (no solver required) and add an edge type `(task, resource_flow, task)`. (2) The DAG residual branch currently scatter-MAXes over **direct predecessors only**; widen it to the transitive closure `T(A∪R)` with an `LPL(i,j)`-style path-length weighting, matching how the thesis aggregates disruption propagation.

**Expected effect.** Adds genuinely informative edges instead of a vacuous node type, and fixes the structural reason analytic `γ'` is wrong. The thesis's evidence that resource coupling is the real second-order structure: resource allocation has a **significant** stability main effect at negligible cost (`b_υ = −5.93, t=−7.04` on J30; `−146.82, t=−13.98` on J120; MABO runs in 0.01 s on J30 and 0.85 s on J120), and the *only* relation beyond precedence that changes stability is the flow allocation (cf. §4.1: "not every feasible resource allocation implies an equal amount of stability").

**Effort:** medium. **Risk:** medium — in a multi-mode setting `R` is mode-dependent, so it must be computed per mode (or per Pareto point), which adds a data-prep loop; also the flow network is derived from a *schedule*, so it is a pseudo-label, not ground truth. Keep it as a separate edge type so it can be ablated and, if it misbehaves, dropped without disturbing the rest.

**Validation.** Four-way ablation on identical folds: (a) current `shift` graph, (b) shift removed, (c) shift removed + `R` edges, (d) as (c) + transitive-closure DAG branch. Score on the *downstream* metric from P6 (solver objective / stability cost), not on label R², since W2 shows label R² is uninformative here.

---

### P3 — Fix the degenerate label at the source: derive the mode instead of using "most probable", and make dispersion activity-specific
**Where:** data (feeding predictive and ssl).

**What to change.** Two independent corrections, both directly citable.
1. *Mode derivation.* DSLIB's symmetric triples are what make ~85% of `E[duration_factor] = 1.0` exactly (W1). Chapter 9 diagnoses exactly this pathology from the practitioner side — "project managers often struggle to estimate c because of the fuzziness inherent to the 'most likely' concept. We propose to calculate c instead" (Eq. 9.1). Critically, the relation is **invertible**: for a triangular density, `ζ(a)/ζ(b) = (b−c)/(c−a)`. So from the stored `(a,b,c)` you can *recover* the implied frequency ratio, and (i) audit how many DSLIB triples are internally consistent versus degenerate (`a≈b≈c`, or `c` pinned to the planned duration), (ii) re-derive a non-degenerate mode from the `ζ(a)/ζ(b)` implied by the dominant profiles, and (iii) where a project has an explicit "Risk Analysis" frequency, apply the thesis's consistency gate `q ≥ ζ(a)+ζ(b)` to reject impossible entries. The Poisson aggregation of Eq. 9.9 (`v_i = u_i` vs `v_i = d*_i·u_i`) additionally gives a principled way to push group-level rates down to the 4,732 individual activities instead of assigning every activity the same profile.
2. *Heterogeneous dispersion.* Chapter 8 does not give all activities one σ: realised durations are right-skewed `beta(2,5)` discretisations, with **low = 0.75×–1.625×E(d)**, **medium = 0.5×–2.25×E(d)**, **high = 0.25×–2.875×E(d)**; in a highly uncertain environment each activity is *randomly assigned* one of the three classes, in a low-uncertainty environment one of {low, medium}. This is a concrete remedy for W5 (only ~13% of activities carry genuinely informative dispersion): stop fitting one noise scale, fit a per-activity variability class, and let the model's `uncertainty_sigma` head be scored as a *classifier over classes* on the informative subset.

**Expected effect.** W1's "accuracy within 10% is pre-determined by label construction" is not a modelling failure, it is a **label-elicitation failure**, and the thesis gives a defended alternative. Chapter 8's low-variability result reinforces the payoff: buffers give a 76% reduction and reach 98% of the stability gap when dispersion is realistic and heterogeneous.

**Effort:** medium–high (needs the raw Risk Analysis sheet, not the summary profiles; the audit half is low effort). **Risk:** medium — if DSLIB stores only `(a,b,c)` with no frequencies and every triple is near-symmetric, the recoverable signal is thin; the audit itself is then the deliverable (it converts an unexplained degeneracy into a documented data property).

**Validation.** Report the distribution of `(b−c)/(c−a)` and the fraction of fully degenerate triples; retrain on (i) original labels and (ii) re-derived mode + variability classes; compare with P6's decision-relevant metrics, not R².

---

### P4 — Re-align SSL: replace feature reconstruction with a decision-aligned pretext, and validate on a held-out population
**Where:** ssl.

**What to change.** Two changes to Phase 0. (1) *Objective.* Feature reconstruction with 18 targets is a proxy whose link to the scheduling decision is unverified, and the thesis's own experience is that substituting a surrogate for the decision objective kills performance (§5.2.2: using the Eq. 5.6 surrogate inside the improvement/tabu search "became very difficult to obtain satisfying results if the ultimate objective function remained to be minimized `Σ_j w_j|s⁰_j − sᵀ_j|`"). Replace the masked-feature pretext with a **decision-aligned** one: reconstruct, for masked task nodes, the STC criticality `stc(j) = γ_j·w_j` (or its components — the transitive-closure disturbance sum and the normalised weight) computed in closed form from the 3-point estimates on all 4,732 activities. This target is (a) computable without labels we lack, (b) non-degenerate where the label is degenerate, and (c) exactly the quantity the downstream buffer algorithm consumes, so improving it improves P1 by construction. (2) *Protocol.* The current train/val split is taken **from within the masked set** and early stopping uses that val loss — the validation population is a subset of the training population's own corruption process. Adopt Chapter 8's discipline instead: hold out **whole projects** *and* a disjoint set of simulated execution scenarios, so that the early-stopping signal and the reported number are not measured on the same perturbations. Note also that masking by *setting features to 0* creates out-of-distribution inputs that a real inference pass never sees; use a learned mask token or per-feature mean imputation.

**Expected effect.** Attacks W4 head-on. The thesis's most transferable methodological claim is that a **proxy objective can be actively harmful relative to the decision objective** — the documented case being VADE and tabu search, which improve training-set stability while overfitting (Table 8.9), while STC, which optimises a decision-aligned surrogate, transfers almost perfectly (450.85→452.35).

**Effort:** medium. **Risk:** medium — the closed-form `stc` target inherits STC's own two assumptions (§5.1.3); this is still better than an unrelated reconstruction target, but the ablation must be honest about it. Low risk of harming the current setup, since the current SSL variant is documented as not helping and in one case harming (W4).

**Validation.** Ablation: from-scratch vs current masked-feature SSL vs `stc`-pretext SSL, identical folds, scored on (i) held-out-project early-stopping loss and (ii) the downstream solver metric; report the train/test gap for each, in the style of Table 8.9.

---

### P5 — Import the thesis's sound bounds so that "regret vs proven unpruned optima" survives scaling
**Where:** solver.

**What to change.** The system already reports regret against *proven* unpruned optima, which is excellent but will not scale to the 4,732-activity set. The thesis offers three cheap, **provably admissible** devices to keep the certificate meaningful:
1. **Unavoidable resource arcs (Theorem 1, Eq. 4.1)** — a closed-form test that determines, from availability and the set of activities in progress, that a strictly positive flow *must* run from `i` to `j`. `AU \ A` can be fixed as extra precedence relations *before* CP-SAT, shrinking the search space without cutting the optimum. On the worked instance `AU\A = {(7,3),(6,8)}`.
2. **Stability lower bounds LB0, LB1, LB2 (Alg. 4.2/4.3)** — `LB0 = Stability cost(A∪AU)` is allocation-independent; LB1 tightens it per-activity; LB2 combines the stability-cost-increasing activities. These give an admissible bound to divide by, i.e. a defensible "gap closed" denominator when the true optimum is out of reach.
3. **The exact buffer B&B bounds (Eq. 5.7 / 5.9)**, whose preprocessing (`minstab_j(FF_j)` from 100 simulated executions of the successor subgraph) pruned **>99%** of nodes, visiting ~10⁶ of >10¹⁰.

Also note the *caution*: LB0/LB1/LB2 and the exact buffer bounds are only valid if the resource flow network is preserved during execution (§5.1.6, §7.4.2) — so a bound-based certificate must be reported together with the execution policy it assumes.

**Expected effect.** Makes the pruning/regret story rigorous rather than empirical: MABO-style preprocessing is "small (< 0.6 s on PSPLIB J120)" while exact MIP formulations "explode exponentially", and the buffer bounds are the only mechanism in the thesis that turns an exponential space into a solvable one.

**Effort:** medium. **Risk:** low–medium — the resource-arc test assumes single-mode resource requirements, so it must be re-derived per mode combination; the LB0/LB1/LB2 machinery assumes one renewable resource type in its clean form (extends, but not for free).

**Validation.** On a subset where the unpruned CP-SAT proof completes, verify the proposed bounds never exceed the proven optimum (admissibility check) and report how much of the space the unavoidable-arc preprocessing removes; on the remaining instances, report certified LB and the gap.

---

### P6 — Change what "good" means: gap-closure metrics, a held-out scenario test set, and the execution policy as a first-class factor
**Where:** evaluation.

**What to change.** Three edits, all taken from Chapter 8's protocol.
1. **Replace/augment R²-style reporting with gap closure.** Define `(Obj_baseline − Obj_method)/(Obj_baseline − Obj_bound)` per project, with `Obj_bound` from P5 or the proven optimum, and aggregate. The thesis's GP framing (J30 341.53→30.04; J120 5012.37→110.60) is exactly this and is what exposes that a *cheap* technique can dominate an expensive one.
2. **Two disjoint simulated scenario sets per project (100 train / 100 test), with every selection-based component scored on the test set.** This is non-negotiable for the system, which selects via SSL early stopping, LP-FT, CI-guided mode pruning and ε-constraint refinement. The thesis quantifies the cost of ignoring it: STC-D's advantage over STC shrinks from 356.10 vs 450.85 (train) to 391.33 vs 452.35 (test).
3. **Add the execution/repair policy as a factor.** Currently absent from the system. In the thesis it is the **second-largest main effect** (`b_χ = −18.55, t=−22.03` on J30; `−674.99, t=−64.28` on J120), it costs 0.01–0.03 s to run, it is worth 23.6% of the stability gap on J30 and 51.8% on J120 as a single priority rule, and it becomes the *largest* effect when the due date is tight. Implement railway scheduling (robust parallel SGS) and the robust serial SGS, run the 2⁴-style factorial with a pooled-variance t-test (Eq. 8.4–8.7, `s²_p` pooled over cells, df = 16×N), and report interaction effects — especially the `φ×χ` interaction (`t=+48.41`), since a design that skips the interaction will credit buffers for work the repair policy is doing.

**Expected effect.** This is the proposal that most directly addresses W1/W2/W4 *as measurement problems*. The thesis's `b_τ = −2.34 (t = −0.22)`, insignificant, for a far more expensive initial-schedule procedure — while the same factor is significant on the smaller set — is the cleanest available demonstration that a component can be real, expensive and irrelevant. Also report the composite-objective trade-off honestly: buffers can lower TPCP under high variability and a tight due date, and the thesis argues this is often a symptom of an **underestimated `w_n`** (its real-project example: raising `w_n` from 100 to 500 raised stability cost from 182 to 347 but restored the 90% service level).

**Effort:** low–medium. **Risk:** low. **Validation:** the protocol is self-validating — it is the same factorial-plus-holdout design already validated on 1,080 PSPLIB instances.

---

## 3. Weakness coverage

| Weakness | Addressed by | How |
|---|---|---|
| **W1** `duration_factor` near-degenerate (~85% exactly 1.0) | **P3**, P6 | Eq. 9.1 derive-the-mode-instead-of-asking, invertible as `ζ(a)/ζ(b) = (b−c)/(c−a)` → audit and re-derive non-degenerate triples; consistency gate `q ≥ ζ(a)+ζ(b)`. P6 replaces label-accuracy metrics with gap closure so a predetermined label stops being scored as skill. |
| **W2** HGT ≈ constant baseline on `duration_factor` (R²≈0.02 on delay) | **P1**, P2, P6 | The thesis reframes the target: the useful output is not the duration factor but `γ_j`/`stc(j)` and σ-driven buffers. P2 adds the edge type (`R`) that carries the missing signal. P6 measures downstream value, per the `b_τ = −2.34 (t=−0.22)` lesson. |
| **W3** shift nodes carry almost no information | **P2** | Retire the shift entity, replace with resource-flow edges computed by the one-pass Artigues procedure; widen the DAG branch to `T(A∪R)`. Thesis grounding: every stability quantity is defined on `A∪R`, and resource allocation is significant at trivial cost. |
| **W4** SSL ablation showed no benefit (one variant worse) | **P4**, P6 | Replace feature reconstruction with the decision-aligned `stc` pretext; stop early-stopping on a validation split carved out of the masked set; mask with a learned token, not zeros. P6 supplies the train/test gap reporting that would have surfaced this. |
| **W5** only ~13% of activities carry informative dispersion | **P3**, P1, P4 | Chapter 8's heterogeneous variability classes (low 0.75–1.625×E, medium 0.5–2.25×E, high 0.25–2.875×E, beta(2,5)) replace a single noise scale; buffer sizing then keys off per-activity σ; the `stc` pretext target is exactly the σ-and-weight-dependent quantity. |
| *not addressed* | — | Multi-mode structure, crashing cost/time curves, the ε-constraint frontier mechanics, GNN/HGT architecture, the 18/6/5 feature schema, shift-calendar modelling, and data-driven distribution estimation. The thesis assumes a **single execution mode** (Table 2.2), stationary and known duration distributions, and it predates any learning-based estimation. |

---

## 4. Verdict for THIS project

**Verdict: medium.**

**Why medium and not low.** Although the document is a 2006 OR thesis with no ML content, three of its contributions land squarely on the target system's weakest points. (1) It provides a *measured, behavioural* definition of the risk axis — `Σ w_j E|s⁰_j − sᵀ_j|` and TPCP — together with a validated algorithm (STC) that consumes variance and weights and produces a schedule decision; the system currently predicts delay and σ and *does nothing with them*, so P1 is a genuine capability addition, not a re-tuning. (2) It supplies the exact edge type the predictive graph is missing: every stability quantity in the thesis lives on `T(A∪R)`, and the system's graph contains the vacuous `shift` entity instead of resource-flow structure (P2, P3). (3) Its evaluation protocol explains this project's documented pattern — SSL no benefit (W4), near-constant-baseline parity (W2), accuracy pre-determined by labels (W1) — as the *expected* outcome of scoring proxies with a self-selected validation set; the fix (gap closure, disjoint scenario sets, main/interaction effects, `b_τ = −2.34, t=−0.22` as precedent) is cheap and immediately actionable (P6).

**Why not high.** The transfer is methodological, not mechanical. The single-execution-mode assumption (Table 2.2) means MABO, the unavoidable-arc test and the buffer bounds all need re-derivation before they touch a multi-mode CP-SAT model; the thesis's resource-flow network is a *derived* artefact of a chosen schedule, so in a multi-mode setting it becomes mode-dependent pseudo-labels rather than a clean input; `w_j` activity weights are assumed given by an interview process and DSLIB may not carry them; and there is no work here on time–cost trade-off curves, Pareto-frontier construction, heterogeneous-graph representation learning, or data-driven estimation of the duration distributions themselves. Also, the thesis's own strongest empirical result — that buffer insertion neutralises the gains of every other technique (`b_τ` insignificant on J120; `b_υ + b_υχ ≈ 0`) — is equally a warning: after P1 lands, several of the system's existing components may be shown to be redundant.

**What the paper CANNOT help with.** The multi-mode time–cost trade-off (crashing modes, cost slopes, the ε-constraint frontier itself); the HGT architecture, node/edge typing or readout design; SSL pretext design in the abstract (only the *criterion* for choosing one); the 18/6/5 feature schema; the shift-calendar/resource-feature modelling problem (it simply assumes it away); estimation of duration distributions from data rather than from expert elicitation; and any form of representation learning. It also cannot supply ground-truth activity weights or realised durations for DSLIB.

---

## 5. Suggested ordering

1. **P6 first** (cheap, changes the interpretation of every existing number, and is a prerequisite for judging the rest).
2. **P3 audit half** (cheap; converts W1 from an unexplained degeneracy into a documented data property, and may itself be publishable).
3. **P1** (largest measured effect in the thesis; makes σ and delay actionable).
4. **P2** (structural fix for W3 and the missing-signal half of W2).
5. **P4** (SSL, once the validation protocol from P6 exists to judge it).
6. **P5** (bounds and certificates, to keep regret meaningful as instance size grows).
