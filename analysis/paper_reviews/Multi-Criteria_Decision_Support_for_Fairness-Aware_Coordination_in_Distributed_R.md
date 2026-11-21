# Review: *Multi-Criteria Decision Support for Fairness-Aware Coordination in Distributed Resource-Constrained Multi-Project Scheduling*

Yang, Wang, Wang, Wang & Li, **Symmetry 2026, 18, 1426** (MDPI), https://doi.org/10.3390/sym18091426
Reviewed against the target system: **stochastic multi-mode RCPSP with time-cost-risk trade-off on DSLIB/PSLIB** (HGT predictive half + OR-Tools CP-SAT optimisation half).

---

## 1. Theme / what the paper contributes

**One line:** it inserts an explicit, auditable *fairness screen over project-level relative deterioration* plus an *MCDM ranking layer* into a two-stage distributed multi-project RCPSP, and demonstrates — with a stratified Wilcoxon design over 105 MPSPLIB instances — that the gain is real only under high resource contention.

### 1.1 The mechanism (citable specifics)

The problem is the **DRCMPSP** (Distributed Resource-Constrained Multi-Project Scheduling Problem), modelled as a MAS: Project Agents (PAs) schedule their own projects locally, a Coordination Agent (CA) arbitrates shared *global* resources (Section 3.1, Figure 1). Six assumptions are listed at p.5, notably **assumption 7: "Each activity has a fixed duration and execution mode"** — the model is deterministic and single-mode.

**Stage 1 — local scheduling.** A **Chaotic Genetic Algorithm (CGA)** with elitism, permutation encoding decoded by a **Serial SGS** (SSGS chosen because PSGS "may exclude optimal solutions", p.12). PMX crossover (`pc = 0.7`), binary tournament selection, elitist replacement. The distinctive part is adaptive chaotic mutation (Algorithm 2, p.13):

- population fitness variance `v_g = Var(φ_1g, …, φ_Ng)`, bounded `d_g = min{d_max, max{d_min, v_g}}`
- `p_g = min{p_max, max{p_min, p_m^0 (1 − α g/G_max) d_g}}` — mutation rate driven jointly by *evolutionary progress* and *population diversity*
- Logistic map `x_{i,h} = µ x_{i,h−1}(1 − x_{i,h−1})`, `µ = 4`, with thresholds `τ1 = 0.3, τ2 = 0.6` selecting **swap / insertion / inversion**.

Tuned values (Section 6.2): 200 generations, population 50, `p_m^0 = 0.9`, `α = 0.7`, `d_min = 0.5`, `d_max = 2.0`, `p_min = 0.01`, `p_max = 0.8`, stagnation stop at 30 generations.

**Stage 2 — global coordination.** Five project objectives (Eq. 1, Table 3) map to five priority rules that generate five schedule *alternatives*: `min FT_i`, `min PD_i`, `min PTD_i = |FT_i − D_i|`, `min DT_i = max{0, FT_i − D_i}`, `min DC_i = C_i^Delay DT_i`.

The fairness core is **relative objective deterioration** (Eq. 8, p.8):

```
δ_im = [OBJ_i(S_m) − OBJ_i^0]⁺ / PD_i^0        for OBJ ∈ {FT, PD, PTD, DT}
δ_im = [DC_i(S_m) − DC_i^0]⁺ / DC_i^ref       for OBJ = DC
```

normalised against **each project's own initial independent schedule** `(OBJ_i^0, PD_i^0)`, hence dimensionless. A tolerance `ρ_max` screens alternatives (Eq. 9): `δ_im ≤ ρ_max ∀i ∈ MP`, which the authors frame as "translating inequity aversion into project-level loss protection" (p.9, grounded in Fehr–Schmidt [7] and Karsu–Morton [3]).

**Criteria and weights.** Five schedule-level attributes, all cost-oriented (Table 4): `MFT = max_i FT_i`, `MPD = Σ PD_i`, `MPTD = Σ PTD_i`, `MDT = Σ DT_i`, `MDC = Σ DC_i`. Weights are **adoption-frequency weights** (Eq. 10): `ω_n = f_n / Σ_{l∈ATR} f_l`, i.e. each PA contributes one equal representation unit; unused attributes get `ω_n = 0` (removed before CoCoSo to avoid a zero exponent).

**Ranking.** **TOPSIS** (Algorithm 3): vector normalisation `r_mn = b_mn / √(Σ_m b_mn²)`, weighted matrix `z_mn = ω_n r_mn`, PIS/NIS as per-attribute min/max (Eqs. 12–13), Euclidean distances (14–15), relative closeness `C_m = D_m⁻ / (D_m⁺ + D_m⁻)` (16). **CoCoSo** (Algorithm 4) as comparative MCDM: min–max cost normalisation, `Q_m^WSM`, `Q_m^WPM`, strategies `K1/K2/K3`, `EV_m = (K1 K2 K3)^{1/3} + ⅓(K1+K2+K3)`, `λ_co = 0.5`. Table 5 gives a crisp decision-theoretic contrast: **TOPSIS = weak compensation / weakest-link; CoCoSo = structured compromise / robust to extremes.**

**Feasibility guarantee.** Proposition A1 (Appendix A) proves the residual-capacity update `R̄^G_{q+1,gt} = R̄^G_{q,gt} − D^G_{p_q,gt} ≥ 0` preserves feasibility, with termination in ≤ |MP| − 1 fixing rounds.

### 1.2 Reported numbers

- **Case study** (Section 5, UAV series R&D, 4 parallel projects sharing one external test platform capped at **28 engineer-equipment hours/day**; critical paths 91/121/110/97 days; arrival days 0/7/7/14; tardiness costs 42/38/38/33; `ρ_max = 1.0`). Evaluation matrix Table 6; TOPSIS relative closeness **`[0, 0.492, 0.981, 0.978]` → Scheme 3** (prioritises Project 2); the single-criterion `min FT` rule instead produces "excessive delays for Project 1" (Figure 3c).
- **Experiments:** **105 MPSPLIB instances**, 9 subsets MP{30,90,120}_{5,10,20}, average OLF from **0.826** (MP30_5) to **3.532** (MP90_5); 80 high-contention + 25 low-contention. `ρ_max` calibrated per subset from preliminary runs: MP30 = (1, 3, 6), MP90 = (4, 6, 9), MP120 = (4, 8, 9).
- **Headline result:** TA-TOPSIS has lower dispersion of project-level outcomes than the auction baseline DMAS/ABN and than TA-CoCoSo. Wilcoxon signed-rank (Table 9): under **HIGH contention**, SD `p = 0.0073` vs DMAS/ABN and `p = 0.0067` vs CoCoSo (**), mean `p = 0.0141 / 0.0123` (*), max `p = 0.0151 (*) / 0.0088 (**)`. Under **LOW contention almost nothing survives**: mean `p = 0.7103 / 0.0768` (ns), SD `p = 0.3458` (ns) vs DMAS/ABN and only `p = 0.0424` (*) vs CoCoSo.
- **Complementary trade-off:** "TA-TOPSIS places greater emphasis on outcome balance, whereas TA-CoCoSo can attain lower mean objective values in some problem settings" (Section 7). Efficiency gap of TA-TOPSIS vs best reported is **0** for MP30_10, MP90_5, MP90_10, MP120_5, MP120_10, MP120_20, and ≤15% elsewhere (5.8% MP30_5, 7.0% MP30_20, 6.0% MP90_20, 3.6% MP120_20).
- **Dispersion of δ** (Appendix B, Table A1): e.g. MP30_5 TOPSIS **0.1601** vs DMAS/ABN **0.2175**; MP120_5 **0.6435** vs **0.8621**; but on MP30_10/MP30_20/MP90_5 TOPSIS is *not* best (0.9414 / 1.5423 / 0.6991).
- **Local runtime** (Table 10): CGA significant only at HIGH contention with ≥90 activities — HIGH/90: CGA 1893.3 s vs GA 1944.6 / PSO 1937.4 (**); HIGH/120: 3740.7 vs 3856.0 / 4232.6 (**). Everywhere else gap <1% and ns.

### 1.3 Explicit limitations (verbatim, Section 7)

> "The proposed method currently relies on **deterministic parameters and static decision weights**. Future work will extend the model to **stochastic environments** to address uncertainties in activity durations and resource availability. Additionally, exploring **adaptive weight adjustment** mechanisms and parallel computing architectures…"

Also: no game-theoretic baselines were run (p.21) because a controlled comparison needs a common strategy space/payoff/protocol.

### 1.4 Why this matters for the target project

Two things stand out as directly relevant, and I state them plainly:

1. **The paper contains a degeneracy proof that is the exact structural analogue of W1/W5.** In Section 3.3 the authors note that in the reported MPSPLIB instances each project has a constant unit delay cost, so `DC_i(S) = C_i^Delay · DT_i(S)` and `DC_i^ref = C_i^Delay · PD_i^0`, hence "**the delay-cost deterioration is therefore algebraically equivalent to the delay-time deterioration under this setting**". They then give the general non-constant-marginal form `DC_i(S) = Σ_{τ=1}^{DT_i(S)} c_{iτ}^Delay`. That is the same pathology as `E[duration_factor] = 1.0` exactly for the 84% of DSLIB activities with symmetric profiles: two nominally distinct criteria collapse because of a structural property of the data. The paper's *handling* (prove the collapse, then give the general form that restores dispersion) is transferable methodology even though the paper knows nothing about DSLIB.
2. **Its statistical design is a template for falsifying W2.** The paper's central methodological move is to split instances into HIGH/LOW contention strata and report that the effect exists in one stratum and vanishes in the other (Table 9: `p = 0.0073` vs `p = 0.3458`). The target currently reports `R² ≈ 0.02` for the delay head as a pooled number.

---

## 2. Concrete proposals

Throughout, `δ_im` denotes the paper's Eq. (8) construct, computed against **each project's own deterministic independent baseline** (its uncoordinated PERT/CPM or unpruned CP-SAT optimum), so that `PD_i^0` is the project's baseline duration and `OBJ_i^0` its baseline objective.

### P1 — Put the paper's relative-deterioration screen (Eq. 8–9) on the CP-SAT Pareto frontier, and report the *price of fairness*

- **Where:** solver (+ evaluation reporting)
- **What to change:** (a) Compute, for every candidate schedule `S` in the current ε-constraint Pareto archive, the per-project vector `δ_i(S) = [OBJ_i(S) − OBJ_i^0]⁺ / PD_i^0` using the DSLIB project partition of the 88 projects. (b) Add the paper's Eq. (9) screen as a hard constraint in the CP-SAT model, `δ_i ≤ ρ_max ∀i`, and sweep `ρ_max` over a calibrated grid — the paper calibrates per subset from preliminary runs (MP30 = 1/3/6, MP90 = 4/6/9, MP120 = 4/8/9) rather than picking one global value. (c) Report the **price of fairness** `PoF = (fair optimum − unconstrained optimum) / unconstrained optimum` on makespan and on total crashing cost. The paper's Supplementary File S1 does exactly this ("a centralized reference for assessing the efficiency loss associated with distributed coordination", p.23) and cites Bertsimas et al. [31].
- **Expected effect:** a *new, quantified Pareto axis* on top of time–cost–risk: "how much makespan/cost must I give up to guarantee no project absorbs more than `ρ_max` relative deterioration?" This is a genuine decision-support deliverable the current system cannot state. It also produces a per-project fairness profile for all 88 projects at essentially no extra modelling cost (one extra variable + one linear constraint per project, since `δ_i` is linear in the objective once the `[·]⁺` is reified).
- **Effort:** medium (reify the `max{0,·}`, define `PD_i^0`/`OBJ_i^0` consistently per objective, calibrate `ρ_max`).
- **Risk:** medium. The main risk is `ρ_max` being set so tight that the model is infeasible for some projects (the paper explicitly warns "A lower value represents stronger inequity aversion through tighter project-level loss protection"; their case study had to relax to `ρ_max = 1.0` "to retain a nonempty candidate set"). Mitigate by reporting the infeasibility boundary itself as a result.
- **Validation:** compare regret against **proven unpruned optima** with and without the screen (the target already has this machinery — strictly stronger than the paper's "Gap" which is only relative to the best *reported* competitor). Report `Δ` makespan, `Δ` cost, SD(`δ`), Jain's index, and max-min worst-off; paired Wilcoxon across the 88 projects, stratified HIGH vs LOW contention following Table 9.
- **Addresses:** none of W1–W5 directly (it is an optimisation/evaluation contribution). **Does not address** any predictive weakness.

### P2 — Baseline-relative targets and a constant-baseline-adversarial skill score

- **Where:** predictive (+ evaluation)
- **What to change:** the paper never scores a predictor against a corpus-wide z-score; every quantity is expressed **relative to that project's own independent baseline** (`OBJ_i^0`, `PD_i^0`, Eq. 8) and is therefore dimensionless and scale-free. Mirror this in the HGT: re-express the `duration_factor` and `expected_delay` targets as *baseline-relative deviations from the project's own deterministic PERT/CPM baseline* rather than corpus z-scores, and make the constant/PERT baseline the **explicit zero point** of the reported skill score, so that "beat the baseline" means the model's output is a non-trivial residual. Fold this into the existing "skill score vs constant/PERT baselines" metric but compute it **per contention stratum and per informative-dispersion stratum**, not pooled.
- **Expected effect:** two things. (i) It removes a normalisation leak: pooling z-scores across 88 projects with very different duration scales lets a model earn signal from scale alone. (ii) It makes W2 falsifiable in the way the paper makes its own claim falsifiable — the paper finds mean/SD/max differences *only* under HIGH contention (Table 9: `p = 0.0073`, `0.0141`, `0.0151` for HIGH; `0.7103`, `0.3458`, `0.1454` for LOW). If the HGT's `R² ≈ 0.02` is a genuine null, this proves it; if the model wins on a high-contention or high-dispersion stratum, the current pooled headline is understating it.
- **Effort:** low–medium (target redefinition + stratified reporting harness).
- **Risk:** low. Worst case the stratified numbers confirm the null — which is still a better paper.
- **Validation:** 10-fold graph-level LOPO CV unchanged; assert the constant baseline scores exactly 0 skill under the new definition; paired Wilcoxon signed-rank per stratum; report `ρ_max`-style calibrated cut-points for the contention split.
- **Addresses:** **W2** (directly — it makes the HGT-vs-constant comparison honest and stratified), **W1 partly** (a relative target is no longer pre-determined at 1.0 for the symmetric majority, because the *residual* is the learning target; but it does not create dispersion where the data has none). Fails to address **W3, W4**.

### P3 — Replace the self-referential SSL with an externally-validated, ranking-based pretext

- **Where:** ssl
- **What to change:** W4 is not just "SSL gave no benefit" — it is that the current Phase 0 has **no externally verifiable success criterion**: nodes are masked by *setting features to 0*, the train/val split is taken **from within the masked set**, and early stopping is done on **that val loss**. The paper's governing principle is the opposite: every criterion is *pre-declared and independently checkable* (Eq. 9's `δ_im ≤ ρ_max` screen is auditable by any PA, and Proposition A1 proves the procedure preserves feasibility regardless of which alternative wins). Three changes: (a) mask **graph structure** (drop `(task,precedes,task)` edges / mask predecessors) in addition to features, so the pretext tests the relational inductive bias rather than a per-node autoencoder; (b) **select the SSL checkpoint by the downstream, fold-isolated skill score**, never by masked-reconstruction loss on the masked set; (c) add a **pairwise ranking pretext** — for two candidate mode assignments of the same activity, predict the sign of the `δ` difference. This label is non-degenerate even when 85% of durations are symmetric, whereas masked-feature reconstruction is near-trivial on the 84% of projects following 'standard - symmetric' / 'standard - no risk'.
- **Expected effect:** either a measurable SSL gain, or a clean, publishable negative with the contamination removed. The current "one SSL variant was WORSE than from scratch" is uninterpretable precisely because the selection criterion is self-referential.
- **Effort:** medium.
- **Risk:** medium–high — the honest prior, given W4, is that SSL still does not help on this dataset. Structure masking is however a genuinely different pretext, so a null here is informative rather than redundant.
- **Validation:** 3-arm ablation (no SSL / current masked-feature MAE / new structure+ranking pretext) × 10 LOPO folds with paired Wilcoxon; require *both* the pretext's own held-out metric *and* downstream skill to move; verify the pretext's label entropy is non-degenerate on the symmetric-profile subset (this is checkable before training).
- **Addresses:** **W4** (directly — supplies an external validation criterion), **W1 partly** (the ranking pretext has dispersion where the regression target does not). Does not address **W2, W3, W5**.

### P4 — Retire the shift node type by adopting the paper's local-vs-global resource partition (W3)

- **Where:** predictive (+ data)
- **What to change:** the paper's model separates constraints strictly — local resources (Eq. 3) constrain only their own project, global resources (Eq. 4, and the aggregate Eq. 7) are the *only* channel of inter-project coupling (assumption 1: "Projects interact only through shared global resources"). The target's HGT instead carries a third node type (`shift`) whose own ablation shows no gain (W3: 62/88 projects are Mon–Fri 8h, holiday lists usually empty). Do the structural analogue: (i) reclassify the 6 resource features and the shift entity into **project-local** vs **portfolio-shared**, (ii) keep `(task,uses,resource)` / `(resource,rev_uses,task)` edges **only for shared resources**, (iii) fold shift/holiday columns into a per-project **calendar feature vector** on task nodes. This removes an inert node type and prevents the resource edge type from being a mixture of two structurally different relations (local contention vs global coupling).
- **Expected effect:** smaller, cleaner graph; message passing concentrated on the edges that actually couple projects. Given W3 already shows the shift ablation is flat, this is mostly a *simplification with a proof obligation* rather than a gain — which is the right framing, and cheap to state.
- **Effort:** low–medium (resource reclassification heuristic + ablation harness).
- **Risk:** low. The paper's own structural argument supports the split; the ablation is decisive either way.
- **Validation:** 3 arms — current 3-node/5-edge graph; 2-node graph (local+shared resources, no shift); 2-node + calendar features. 10-fold LOPO, report skill score on the informative stratum and a paired test. Confirm the shared-resource edge set is non-empty and that the split reproduces the "unique coupling channel" property of Eq. 7.
- **Addresses:** **W3** directly (by removing rather than fixing the shift entity). Does not address **W1, W2, W4, W5**.

### P5 — Add the paper's MCDM decision layer over the non-dominated set, with adoption-frequency weights

- **Where:** solver (+ evaluation)
- **What to change:** keep CP-SAT ε-constraint for *generating* the time–cost–risk Pareto archive, then add the paper's ranking layer as a decision-support stage on top: build a decision matrix over the archive using time/cost/risk plus the SD(`δ`) fairness criterion from P1, normalise (vector normalisation for TOPSIS, Eq. 11; min–max cost normalisation for CoCoSo), derive weights by **objective-adoption frequency** (Eq. 10, `ω_n = f_n / Σ f`) or by explicit stakeholder vote, and report the relative-closeness `C_m` (Eq. 16) / `EV_m^CoCoSo`. Run both methods, as the paper does, and report their **agreement rate** — the paper's honest finding is that they are *complementary*, not ranked: "TA-TOPSIS places greater emphasis on outcome balance, whereas TA-CoCoSo can attain lower mean objective values in some problem settings" (Section 7), and Table 5 gives the reason (TOPSIS = weakest-link, CoCoSo = robust compromise).
- **Expected effect:** replaces an implicit scalarisation choice with an explicit, reproducible, auditable operating point; yields a ranked shortlist a planner can defend, and quantifies the TOPSIS-vs-CoCoSo sensitivity. Also gives a natural home for the `ω_n = 0` edge case the paper handles explicitly (unused attribute removed before CoCoSo to avoid a zero exponent).
- **Effort:** low (~100 lines of NumPy over the existing archive).
- **Risk:** low. Note that CP-SAT's proven optima remain the ground truth; MCDM only orders the archive.
- **Validation:** rank stability under ±10% attribute perturbation; TOPSIS/CoCoSo Spearman agreement with the CP-SAT scalarisation ordering; check whether the selected operating point differs from the current pick and by how much makespan/cost/risk.
- **Addresses:** none of W1–W5. Pure solver/evaluation contribution.

### P6 — Fairness metric suite, stratified significance testing, and a formal degeneracy audit that *constructs* an informative stratum

- **Where:** evaluation (+ data)
- **What to change:** three linked additions, all low-risk:
  1. **Fairness metric suite.** Add SD(`δ`) (the paper's own balance indicator, Appendix B / Table A1), **Jain's index** and the **Gini coefficient** (the paper notes Jain's index is "a monotone transform of the coefficient of variation", Section 2.1, citing Chen–Hooker [33]), and **max-min worst-off**. These sit alongside the existing skill score / R² / tolerance-band accuracy / within-project Spearman / MedAE rather than replacing them. They are dimensionless because of the `PD_i^0` denominator, so they are comparable across projects of very different size.
  2. **Stratified reporting + paired Wilcoxon**, mirroring Table 9: split the 88 projects by contention (OLF analogue) and by size, report every headline metric per stratum, and test with Wilcoxon signed-rank instead of only pooled point estimates. The paper's whole result hinges on this: the effect is `p = 0.0073` in the HIGH stratum and `p = 0.3458` in the LOW stratum. Applying the same discipline to `R²` for `duration_factor`/`delay` converts a weak pooled claim into either a defensible per-stratum claim or a properly powered null.
  3. **Degeneracy audit.** Copy the paper's move in Section 3.3: they *prove* that `DC`-deterioration is algebraically equivalent to `DT`-deterioration under constant unit delay cost, then give the general non-constant-marginal form `DC_i(S) = Σ_{τ=1}^{DT_i(S)} c_{iτ}^Delay` that restores the distinction. Do the same for W1/W5: formally characterise the DSLIB label construction that forces `E[duration_factor] = 1.0` exactly under a symmetric profile (68% 'standard - symmetric' + 16% 'standard - no risk'), quantify the resulting ceiling on "accuracy within 10%", and define the **informative stratum** (the ~13% of activities with genuine dispersion, W5) as a first-class evaluation split. Optionally use the general piecewise-linear marginal-cost formulation to *synthesise* dispersion-bearing instances — explicitly labelled as synthetic — as a separate stress-test track.
- **Expected effect:** converts W1 and W5 from hidden failures into a measured, publishable diagnostic with an exact characterisation, and turns W2 from a pooled "R² = 0.02 ≈ baseline" into a per-stratum claim with confidence intervals. This is the highest value-per-effort item in this review because it needs **no new model**, only reporting discipline that the paper supplies a citable precedent for.
- **Effort:** medium.
- **Risk:** low. Only risk is that the audit *confirms* the ceiling — which is the correct scientific outcome and should be reported.
- **Validation:** demonstrate that the audited degeneracy condition reproduces the observed "~85% at exactly 1.0" figure analytically; report all headline metrics on the informative stratum with CIs; report the tolerance-band accuracy achievable by the trivial constant predictor as an explicit ceiling; Wilcoxon per stratum.
- **Addresses:** **W1, W5** (directly, via the degeneracy-audit pattern), **W2** (stratified testing). Does not address **W3, W4**.

---

## 3. Coverage of W1–W5

| Weakness | Addressed by | How strongly |
|---|---|---|
| **W1** `duration_factor` near-degenerate (85% exactly 1.0) | P6, P3, P2 | P6 is strong: the paper's Section 3.3 degeneracy proof + general non-constant-marginal form is the exact methodological analogue (prove the collapse, then restore dispersion). P3's ranking pretext and P2's residual target are partial mitigations |
| **W2** HGT ≈ constant baseline on `duration_factor` (R² ≈ 0.02) | P2, P6 | Strong: stratify HIGH vs LOW contention and per-dispersion-stratum, exactly as the paper's Table 9 (`p = 0.0073` HIGH vs `p = 0.3458` LOW). P2 additionally removes the cross-project z-score normalisation leak |
| **W3** shift nodes carry no information | P4 | Direct but modest: the paper's strict local (Eq. 3) vs global (Eq. 4/7) constraint separation justifies deleting the inert node type and re-partitioning resources. It is a *removal*, not a fix — the paper has no calendar/shift concept |
| **W4** SSL ablation showed no benefit (one variant worse) | P3 | Strong: the paper supplies the governing principle (pre-declared, externally checkable criteria — Eq. 9, Prop. A1) that the current Phase-0 early stopping violates by validating on the masked set. The concrete ranking/structure-masking pretext is my construction, not the paper's |
| **W5** only ~13% of activities carry informative dispersion | P6 (P2 partly) | Strong: same pattern as the paper's `DC ≡ DT` equivalence under constant marginal cost — audit it, characterise it exactly, then define and evaluate on the informative stratum |

**Not addressed at all by this review:** nothing in the paper helps with the stochastic 3-point estimates themselves, the hazard/uncertainty-sigma heads, the multi-mode crashing structure, or the CI-guided mode pruning. P1 and P5 address *none* of W1–W5 by construction — they are optimisation/evaluation additions offered because they are cheap and genuinely new capability.

---

## 4. Verdict for THIS project: **MEDIUM**

**Honest reason.** This is a close *methodological neighbour* of the target's **optimisation half** and it is well executed there: RCPSP under resource constraints, multi-criteria selection, an ε-type screening constraint, a feasibility proof, a calibrated threshold, and — the part I would actually steal — a significance-testing design that splits instances by contention and reports that the effect exists in one stratum and vanishes in the other (Table 9). Four of my six proposals (P1, P2, P5, P6) are low-to-medium effort and reusable almost verbatim.

But it is **not** a paper about the target's weaknesses. The target's W1–W5 are all *predictive/label-structure* failures, and this paper has no learning component, no stochasticity, and no multi-mode structure at all — assumption 7 is explicit: **"Each activity has a fixed duration and execution mode."** The authors themselves list "extend the model to stochastic environments to address uncertainties in activity durations and resource availability" as *future work*. So the paper cannot supply a single one of the 3-point estimates, dispersion labels, or uncertainty calibrations that W1/W5 are about. Its own empirical weakness is also relevant to how much weight to give it: its headline comparison (Table 8) is against **DMAS/ABN, a baseline built for a *different* objective (cash-flow, p.21)** — the authors concede "This objective difference may affect the interpretation of its performance" — and its "Gap" is deviation from the *best reported competitor*, never from a proven optimum. The target's regret-vs-proven-unpruned-optima machinery is strictly stronger, and the paper would benefit from it more than the reverse.

**What the paper CANNOT help with:**
- The stochastic layer: no 3-point estimates, no scenario sampling, no chance constraints, no uncertainty calibration (explicitly deferred to future work).
- The multi-mode / crashing structure: single execution mode per activity by assumption, so nothing on mode alternatives, crashing cost curves, or the CI-guided pruning of mode alternatives.
- The predictive architecture: no GNN/HGT, no readout, no residual/gating design, no decoder head coupling, no gradient-detachment strategy, no SSL pretext or evaluation protocol.
- Any new DSLIB features, labels, or shift/holiday data — W3's emptiness is a data property this paper has no contact with; P4 only justifies *deleting* the entity, not populating it.
- Its fairness machinery is **project-level and deterministic**; it cannot be lifted to per-activity stochastic dispersion without substantial re-derivation, and the `δ_im` construct requires an "independent baseline schedule" per project, which in a stochastic setting is itself a random variable — the paper offers no guidance there.

**What it CAN help with, concretely:** (i) the Eq. (8)–(9) relative-deterioration screen and the price-of-fairness accounting on the CP-SAT Pareto frontier; (ii) a TOPSIS/CoCoSo ranking layer with adoption-frequency weights over the non-dominated archive; (iii) SD(`δ`)/Jain/Gini/max-min fairness metrics and, above all, its **stratified paired-Wilcoxon evaluation template**; (iv) the degeneracy-audit *pattern* of Section 3.3, which is the single most transferable idea here because it is the exact structural analogue of W1/W5 — prove that the collapsed criterion must collapse, then write down the general form that un-collapses it.
