# Review for our system: *Scheduling Mitigations to Protect Critical Infrastructure under Resource Constraints*
**A. Peper, PhD dissertation (Industrial & Systems Engineering), University of Wisconsin–Madison, 2025.**
Committee: Luedtke, Albert, Linderoth, Ferris. NSF Award 2000986.

---

## 0. Reading scope — stated up front (matters for every citation below)

The supplied text file is a **PREVIEW**: it terminates mid-§2.3 at extracted line 974 with the watermark *"Reproduced with permission of copyright owner. Further reproduction prohibited without permission"* — i.e. at **p. 24** of a ~103-page dissertation. Chapters 3, 4, 5 and Appendix A exist in my reading only through the **abstract (p. vii), the introduction (pp. 1–3), the table of contents, and the lists of tables/figures**.

Consequence I refuse to paper over: **every number I cite is one the author asserts in the front matter, not one I verified in a results table.** Tables 2.3–2.5 (instance parameters, pp. 30/36), 3.1–3.6 (pp. 57–62), 4.1–4.4 (pp. 84–87) and 5.1–5.5 (pp. 90–92) are visible only as captions. I flag the two places where this limits what I can recommend (P4, P6).

---

## 1. Theme: what the paper actually contributes

**One line.** The dissertation extends *mitigation-selection* (budget-constrained max-coverage) into *mitigation selection **and** deployment*, by coupling it to a Resource-Constrained Project Scheduling Problem (RCPSP), and shows the coupling pays: integrated selection+scheduling beats decoupled baselines by **~7% on average**, with an interval-based relaxation and a rolling-horizon heuristic that beat a general-purpose MIP solver on **33 of 35 larger instances under a 30-minute limit** (pp. 2, 7).

### 1.1 The gap it claims (and the exact wording to cite)

- "While the selection of mitigations is a well studied area, **planning the deployment of mitigations is a topic that remains unstudied**" (p. 1).
- "as noted in Albert (2023), what is lacking in existing models is **a consideration of the effort required to enact the plans they choose**" (p. 1).
- The failure mode is *temporal*, and this is the sentence our project should steal: a selected portfolio "may be **difficult to implement simultaneously**, resulting in delays in the completion of all mitigations. **The time the system is vulnerable while mitigations are being implemented is worth considering**" (p. 1).

### 1.2 Chapter 2 — the model that matters most to us (fully readable in the preview)

An integer program (2.1a)–(2.1i), p. 10, over jobs (mitigations) `j ∈ J`, vulnerabilities `n ∈ N`, renewable resources `r ∈ R` over periods `t ∈ T = {1..T}`, a non-renewable monetary budget `B`, and precedence set `P`:

- **Objective (2.1a):** `max Σ_t Σ_n α_t · f_n(z_nt)` — time-weighted coverage, where `f_n` is a **concave piecewise-linear** function of the coverage accumulated at node `n`, modelling **diminishing returns of multiple coverage** (pp. 5, 9).
- **Constraints:** per-period renewable resource capacity (2.1b), total monetary budget (2.1c), precedence (2.1d), each job at most once (2.1e), no completion before `τ_j` (2.1f), coverage accumulation `z_nt = Σ_j w_jn x_jt + z_{n,t−1}` (2.1g).
- **The paper's own statement of why this leaves the RCPSP canon:** "By including the effect of diminishing returns for node coverage, we deviate from an RCPSP in that **the effect of completing a job is dependent on what other jobs have been completed**" (p. 7). This is a *non-additive, set-dependent* objective — a point I use in P5.

**Time weighting — the most transferable algebra in the document (pp. 11–12).** The author gives an equivalent "only reward coverage in the period it is gained" form,

```
(2.2)  Σ_n Σ_t a_t · [ f_n(z_nt) − f_n(z_n,t−1) ]
```

and proves the two are the same objective with

```
(2.3)  α_t = a_t − a_{t+1},   a_{T+1} := 0
```

(dropping the constant `Σ_n a_1 f_n(0)`). She then enumerates **three** concrete weighting schemes, two of which are *zero-parameter*:

| scheme | `a_t` | implied `α_t` |
|---|---|---|
| Exponential decay | `γ^t`, `γ < 1` | `α_t = (1−γ)γ^t` for `t ≤ T−1`, and **`α_T = γ^T`** |
| Duration-to-horizon | `T − t + 1` | `α_t = 1` for all `t` (no explicit weighting; *implicit* weighting from longer time-in-effect) |
| No time weighting | `1` | `α_t = 0` for `t < T`, `α_T = 1` |

Two details worth quoting in our own methods section: the terminal term is deliberately **not** `(1−γ)γ^T` — "while we desire to complete mitigations earlier in the horizon, **these mitigations will remain in effect after the horizon**" (p. 12); and to promote earliness one needs `a_t ≥ a_{t+1}` (p. 11). The author adopts **exponential weighting** in her study (p. 12).

**§2.3 Interval-based relaxation and rolling horizon (pp. 13–15).** Adapting Hall et al. (1997) and Carrasco et al. (2022): group periods into `K` intervals with **exponentially growing lengths** `T̂_k = ⌊β^{k−1}⌋`, so `β = 1` recovers the period model and larger `β` scales the model down "in a well-scaling way" that matches the exponential objective weights (p. 14). Two ingredients are needed for the relaxation to be **valid**:

1. **Extended precedence set `P̂` with longest-path lags `ρ_ij`.** Direct precedence `P` is *provably insufficient*: for a chain `i→j→ℓ` of two-period jobs, all three can be placed in one 3-period interval, and "**considering only precedences in `P` allows infeasible solutions (2.1) to be feasible to the interval model**" (p. 14). The fix is to take the transitive closure `P̂` and, for each `(i,j) ∈ P̂`, the **longest path `ρ_ij`** on the `P`-graph edge-weighted by `τ_ℓ`, then constrain `Σ_{ℓ≤k} x_jℓ ≤ Σ_{ℓ≤κ(t̂_k−ρ_ij)} x_iℓ`.
2. **Min-resource-usage counting across interval boundaries.** Interval resource budget `b̂_rk = Σ_{t=t̂_{k−1}+1}^{t̂_k} b_rt`, and each job counts its **least possible** usage in each interval (a job finishing in interval `k` is assumed to consume a single period of it; a job finishing later is assumed to finish at the end of its interval), "so that no job accounts for more resources from an interval `k` … than it would truly take" (p. 15).

On top of this relaxation sits a **rolling-horizon heuristic** that repeatedly re-solves the interval model over a rolling window (Fig. 2.1, p. 22; solution-over-time behaviour in Fig. 2.8, p. 38).

### 1.3 Chapters 3–5 (front matter only)

- **Ch. 3 (attackers with projects).** Bilevel defender/attacker problem in which mitigations *delay arcs* of attacker projects. The model uses a **time-indexed network tracking arc lengths over time** as a function of defender choices, then **reformulates to "improve linear programming relaxation bounds"** and "greatly improve the solvability of the model" (pp. 2–3). Heuristics average a **5–10% optimality gap** (p. 3). The key conceptual claim — central to my P3 — is: "**the timing of when mitigations are completed affects whether or not they are even useful. If the adversary has already completed an action, delaying that action has no benefit**" (p. 2).
- **Ch. 4 (shortest-path attack graphs).** Max–min structure, hard; a simpler **approximate model "generally finds optimal or near optimal solutions,"** supporting the conclusion that "**a full consideration of simultaneous scheduling between the attacker and defender may not be necessary**" (p. 3).
- **Ch. 5.** Cross-model comparison on one worked example (Tables 5.1–5.5).
- **Reporting conventions worth adopting** (see P6): Table 3.5's caption reports "**Gap to best solution found computed instead when all exact methods reached time limit**", and Table 3.6 reports gaps to the **LP relaxation bound, both Initial and Best-after-30-minutes**; Table 4.2 counts "**how many of the 45 instances failed to solve in a 20 minute time limit**". And Appendix A.1 defines the **decoupled "select-then-schedule" / "schedule-then-select" benchmark methods** whose 7% deficit is the paper's headline evidence.

### 1.4 What the paper deliberately gives up (critical for our verdict)

"While their [Zheng et al. (2019)] paper gets more complex by **adding stochasticity to the problem, our more simple problem becomes difficult to solve via the addition of an RCPSP** to the mitigation decisions" (p. 2). **The author traded away stochasticity to buy scheduling.** Job durations `τ_j` are fixed integers (p. 8, Table 2.1); there are no modes, no distributions, no recourse. There is **no** machine learning, no graph neural network, no calibration, no uncertainty quantification anywhere in the accessible text.

---

## 2. Concrete proposals

Numbering is mine. "Where it lives" uses our project's own axes.

---

### P1 — Replace the degenerate `duration_factor` target with an `a_t`-weighted **risk-exposure** target built from the 3-point *spread*, not the mean

**What to change.**
Stop letting the predict-then-score pipeline be anchored on `E[duration_factor]`, and add/replace it with a horizon-summed exposure label derived from DSLIB's Risk Analysis sheet:

```
E_i = Σ_{t = s_i}^{s_i + p_i − 1} a_t · r_i ,      r_i := (pess_i − opt_i) / p_i  (per-period spread rate)
```

with `s_i` the activity's start in the **planned/CPM schedule from planned durations** (deterministic, label-free, fold-safe), `p_i` its planned duration, and `a_t` one of the paper's three schemes — exponential `a_t = γ^t` (her choice, p. 12) or duration-to-horizon `a_t = T − t + 1`. Z-score `E_i` and train a head on it, keeping the current `duration_factor` head as a control. Two implementation points lifted straight from §2.2: keep a **non-zero terminal weight** (the paper's `α_T = γ^T` term exists precisely because value persists past the horizon — p. 12), and if you optimise directly in `α_t` space rather than `a_t` space use `α_t = a_t − a_{t+1}` (eq. 2.3, p. 11) so the head's coefficients and the solver's objective coefficients are the *same numbers by construction*.

**Why this specifically attacks W1 rather than restating it.** W1's degeneracy comes from using a *mean* functional: DSLIB's dominant profiles ('standard – symmetric', 68%; 'standard – no risk', 16%) are symmetric around plan or risk-free, so any expectation-based label is pinned at 1.0 for ~85% of activities. A **spread-based** functional is invariant to that symmetry: the symmetric 68% has `r_i > 0` and therefore `E_i ≠ 0`, while the 'no risk' 16% correctly stays at 0. You move from ~85% structurally-degenerate mass to ~16% — and you can state the residual 16% as *known and by construction*, not as model failure.

**Where it lives:** data (label construction) — with a predictive head and an evaluation consequence.

**Expected effect.**
- Target variance/entropy rises materially; the "accuracy within 10%" metric stops being pre-determined by profile symmetry (W1).
- `E_i` is by construction the same time-weighted scalar the CP-SAT `ε`-constraint consumes, so predictive and optimisation halves become commensurable — no more arbitrating between an R² on a ratio and a cost in the solver's own units.
- Because `Σ_t a_t` over the risk window grows super-linearly as `s_i` moves earlier, the label is genuinely **schedule-aware**, which is information the current `duration_factor` head can never express.

**Effort:** medium (recompute labels, re-standardise per fold, add one head, retrain; the three `a_t` baselines are ~20 lines).
**Risk:** medium. Two real ones: (a) *objective laundering* — `E_i` is built from the same 3-point numbers the solver already uses, so it may add no new information; (b) `γ` becomes a free knob that can be tuned until a metric moves. Both are controlled by making the **three zero-parameter `a_t` schemes the mandatory baselines** — the paper itself treats them as three legitimate variants of one objective (pp. 11–12), so reporting skill score against each is the paper's own experimental design, not an invention of mine.

**Validation.** (i) Report pre-training saturation: the fraction of activities with `E_i = 0` vs the current ~85% at `duration_factor = 1.0`. (ii) Skill score / R² / MAE against all three no-learning `a_t` baselines, on the same 10-fold leave-one-project-out split. (iii) Report accuracy-within-tolerance **restricted to the ~68% symmetric mass** — that is where the current metric is uninformative and where any real gain must appear. (iv) Check the induced ranking of activities by predicted exposure against the solver's realised cost savings (Spearman, within project).

**Addresses:** W1 (primary), W5 (secondary — the spread-based label is non-zero exactly for the dispersed mass), W2 (reframed — the question becomes whether the graph beats the `a_t` baseline on a target with signal). **Not:** W3, W4.

---

### P2 — Max-plus (longest-path) precedence aggregation, `ρ_ij` lag features, and float-weighted delay loss

**What to change.** Three coupled edits to the predictive half, all justified by §2.3:

1. **Compute CPM longest-path quantities and feed them in as task features:** longest path from project source to each task, longest path from each task to sink, and **total float** (slack). These are exactly the `ρ_ij` / extended-precedence quantities the paper needs (p. 14).
2. **Put `ρ` on the edges:** add the longest-path lag as an edge feature on `(task, precedes, task)`, and optionally add a `(task, transitive_precedes, task)` edge type carrying `ρ_ij` for a bounded ancestor set.
3. **Replace the DAG branch's `scatter-MAX over DIRECT predecessors` with max-plus aggregation over a depth-limited ancestor closure**, `m_v = max_{u ∈ Anc_≤d(v)} (W h_u + φ(ρ_uv))` (the log-sum-exp softening of `max` is a drop-in if you want gradients to flow to non-critical paths). Keep the learned sigmoid gate, but gate on `m_v` computed this way.
4. **Weight the delay loss by inverse total float** (or mask out zero-informative positive-float activities), because delay on an activity with positive float is absorbed by the schedule and should not dominate a median-absolute-error-style objective.

**Why.** The paper's interval relaxation is *invalid* without transitive, longest-path-lagged precedences — "considering only precedences in `P` allows infeasible solutions (2.1) to be feasible to the interval model" (p. 14). The GNN defect is the same one level down: a single-hop `scatter-MAX` over **direct** predecessors cannot represent an accumulated critical-path length, which is the dominant determinant of whether an activity's duration variance reaches the project makespan. In our system the gate is learning to re-derive information (path position, slack) that one deterministic pass of CPM hands over for free.

**Where it lives:** predictive.

**Expected effect.** This is the most plausible route out of W2 (`R² ≈ 0.02` on delay; HGT ≈ constant baseline): critical-path length and total float are the standard RCPSP predictors of delay absorption, and their absence is a concrete, checkable reason for a graph model to be no better than a constant. Secondary: float-weighting the loss concentrates capacity where delay is destructive, which plausibly overlaps the ~13% informative-dispersion set (W5).

**Effort:** medium (one CPM pass per project — `ρ` from source, `ρ` to sink, float; plus feature/edge plumbing and a loss weight; the ancestor closure is optional and the only O(V²)-risky part — cap depth or cap ancestors per node).
**Risk:** low. The quantities are deterministic and correct by construction; the worst case is a null gain, which is itself a citable negative result that sharpens W2.

**Validation.** Ablation against the current direct-predecessor branch under identical folds: R² / within-project Spearman / median absolute error on `expected_delay`, reported separately for the high-float and low-float strata (a gain only in the low-float stratum is the predicted signature and is a *stronger* result than a small aggregate gain). Inspect the learned gate's distribution — if it stays ~0.5 while a hand-computed CPM feature carries the signal, report that honestly as the graph being unnecessary. Check the ancestor-closure cost per project against the 4,732-activity total.

**Addresses:** W2 (primary), W5 (secondary via float-weighting). **Not:** W1, W3, W4.

---

### P3 — Gate the delay and `σ` heads on **schedule actionability** (the paper's "delaying a completed action has no benefit")

**What to change.** The `expected_delay` hurdle and the `uncertainty_sigma` head are currently **schedule-blind**: they see `detached dfac` (resp. `detached delay`) and nothing about *when* a crashing intervention would land. Add an actionability gate taken from the paper's Ch. 3 logic: a delay is only realisable if the intervention completes **before** the protected activity's scheduled start. Concretely:

- Input a deterministic **planned/CPM schedule** (safe: planned durations + precedence only, no labels) giving each activity a start `s_i`.
- Learn `p_action = σ(MLP(h_i, structural features))` and define the delay target as `actionable · magnitude`, i.e. a **zero-inflated / hurdle-on-actionability** parameterisation: mass at zero for structurally moot delays, magnitude head trained only on the actionable subset.
- Train the `σ` head **only on the actionable subset** — this is where dispersion can actually propagate (the W5 13%).
- Route the magnitude through the same `a_t` weights as P1, so a delay realised early in the horizon is valued more than the same delay at the end (p. 11: reward accrues in the period gained; `a_t ≥ a_{t+1}` promotes earliness).

**Why.** This is the paper's strongest *conceptual* transfer: "the timing of when mitigations are completed affects whether or not they are even useful. **If the adversary has already completed an action, delaying that action has no benefit**" (p. 2). In our system the analogous moot case — crashing an activity whose window has already passed in the current schedule — is currently indistinguishable from a real delay in training, which forces the hurdle's probability head to explain noise and pushes the magnitude head toward predicting a mixture that is mostly structural zeros.

**Where it lives:** predictive (with a solver round-trip).

**Expected effect.** The delay head stops spending capacity on structurally moot delays; the `σ` head is trained on the ~13% of activities where dispersion is real, plausibly improving calibration and within-project Spearman *on that subset*; the solver receives a delay estimate that is already time-consistent with its own incumbent schedule, reducing the predict-then-optimise mismatch that shows up downstream as regret.

**Effort:** medium. **Risk:** medium — circularity (labels depend on a schedule produced downstream). Mitigation, stated as a hard rule: derive the schedule **once** from planned durations + precedence only, freeze it, and never regenerate it from model outputs inside a fold; verify explicitly that no gate label touches held-out project data.

**Validation.** Gated vs ungated hurdle ablation on identical folds. Calibration (ECE / reliability) plus Spearman **on the actionable subset**, and separately the count of activities flipped from "delay predicted" to "structurally moot". Downstream: regret delta when the solver consumes gated vs ungated delays (ties into P6). If the gate is trivially satisfied for ~95% of activities, report the gate as inert rather than claiming a win.

**Addresses:** W5 (primary), W2 (secondary). **Not:** W1, W3, W4.

---

### P4 — Interval relaxation + rolling-horizon heuristic as the CP-SAT frontier engine, and its bound as the certified regret reference

**What to change.**
1. **Implement the interval model of §2.3 as a relaxation of our multi-mode time-cost-risk model**: `K` intervals with `T̂_k = ⌊β^{k−1}⌋` (`β = 1` recovers the period model — a free sanity check), an **extended precedence set `P̂` with longest-path lags `ρ_ij`**, and **aggregated resource budgets `b̂_rk` with minimum-usage counting** for jobs that straddle an interval boundary (pp. 14–15). Map mode `m` of activity `j` to a "job" `(j,m)` with `τ_{jm}, c_{jmr}, C_{jm}`; the min-usage argument must take the min **over the selected mode**, which is where this deviates from the paper's fixed-`τ_j` jobs.
2. **Roll the interval model forward** (Fig. 2.1, p. 22): solve the interval relaxation, fix decisions in the earliest interval, re-solve with the next interval opened. Feed the resulting per-(activity, mode) choices into CP-SAT as **hints** (warm start) for each `ε` level of the Pareto sweep, and use the interval bound as an early-termination / gap certificate.
3. **Replace Criticality-Index-guided pruning with bound-based dominance** on the same sweep: discard mode `m` for activity `j` when the interval relaxation's optimum with `m` forced is no better than the incumbent's. CI is a heuristic; a relaxation bound is not, and it removes the awkwardness of measuring "regret against proven unpruned optima" while pruning with a heuristic rule.
4. **Use the interval bound as the regret denominator on instances where no proven optimum exists** — exactly the paper's convention (Table 3.5: "Gap to best solution found computed instead when all exact methods reached time limit", p. 61; Table 3.6 reports Initial and Best LP-relaxation-bound gaps, p. 62; Table 4.2 counts instances that hit the time limit, p. 85).

**Why.** The reported evidence is directly on point and directly favourable: interval-based heuristics average **~7% optimality gap**, and the **rolling-horizon heuristic found the best solution among all methods on 33 of 35 larger instances under a 30-minute limit** (pp. 2, 7) — i.e. it *beat a general-purpose MIP solver at equal time*, which is the exact competitive situation our CP-SAT faces on the largest of the 88 projects.

**Where it lives:** solver (primary) + evaluation (the bound's use).

**Expected effect.** Faster frontier production on the largest projects; more Pareto points per unit compute; and — the part that changes the paper we can write — **certified** regret where the unpruned optimum is currently unprovable, removing the "proven optima only" asterisk from the evaluation.

**Effort:** high. **Risk:** medium. The min-usage counting argument is a validity proof for fixed durations; with **mode selection** the relaxation's validity depends on taking minima over modes inside each aggregated constraint, and the `ε`-constraint (which moves cost between the objective and the constraint) interacts with which modes the relaxation aggregates. Verify soundness empirically: the relaxation bound must never be *better* than the true optimum on instances where both are known.

**Validation.** (a) Soundness: on 10–15 small projects with proven unpruned optima, assert `interval_bound ≥ true_optimum` (in the appropriate direction) every time. (b) Frontier quality: hypervolume and Pareto-point count vs current CP-SAT at matched wall-clock. (c) Time-to-first-feasible and time-to-certified-gap, with counts of instances hitting the limit (paper's Table 3.3/4.2 convention). (d) Pruning: count of modes removed by bound-dominance vs by CI, and regret of both under identical budgets. (e) Sensitivity of `β ∈ {1, 1.2, 1.5, 2}`.

**Addresses:** none of W1–W4 directly; W5 only indirectly (cheap certified bounds make it affordable to run many scenarios restricted to the ~13% informative activities). **Not:** W1, W2, W3, W4.

---

### P5 — Rehabilitate SSL Phase 0: mask tokens, project-level validation, and a **set-dependent marginal** pretext

**What to change.** Three edits, one of which is a straight bug-level fix:

1. **Fix mask identifiability.** Phase 0 masks by *setting the 18 features to 0*. But the encoder applies `Linear → LayerNorm → GELU → Dropout` per node type — LayerNorm renormalises an all-zeros vector, so a masked task and a genuinely-zero-feature task are **not distinguishable** in the representation, and the decoder is asked to invert a transformation that has already discarded the mask signal. Use a **dedicated learnable mask token** (or exclude masked nodes from the LayerNorm statistics). This is a defect in our pipeline, not a claim from the paper — but it is a plausible contributor to W4.
2. **Move the SSL validation split out of the masked set onto whole held-out projects.** Training and early-stopping on a split "taken FROM WITHIN THE MASKED SET" means the stopping signal is drawn from the same nodes the encoder is fitting; early stopping becomes near-train-set model selection and can terminate at a degenerate point. Whole-project holdout matches the paper's own experimental design (Ch. 3 evaluates over **60 instances** with per-variation reporting, Tables 3.1–3.2, and leave-instance-out reformulation comparisons) and it matches our LOPO test protocol, so training and test selection stop disagreeing.
3. **Replace the pointwise pretext with a set-dependent marginal target.** The paper's central modelling claim is non-additivity — "the effect of completing a job is dependent on what other jobs have been completed" (p. 7) — whereas reconstructing 18 features per masked node with Smooth L1 is *strictly additive*: it can be solved without learning any interaction between nodes. Instead, for each masked node `v` given the visible set `S`, predict the **marginal effect of revealing `v` on a schedule functional** — its `ρ`-based longest-path contribution toward the sink (P2's quantity) and/or the `a_t`-weighted exposure (P1's quantity). Nodes whose marginal contribution is ~0 (the symmetric/redundant mass) then contribute ~0 loss, so the pretext budget concentrates on the informative minority instead of spending 75% of the node budget reconstructing 85% degenerate labels.

**Why it should matter for W4.** W4 says the SSL ablation showed no benefit and one variant was *worse* than from scratch. Three candidate causes are now individually addressable: a mask the architecture cannot see (1), a validation signal that is not independent (2), and a pretext objective that shares no structure with the downstream task (3). If (3) holds, it also explains *why* the negative result was possible: an additive pretext can be minimised while learning nothing about path position or exposure.

**Where it lives:** ssl.

**Expected effect.** Either a genuine Phase-0 gain, or — equally valuable — a clean, mechanism-level explanation of W4 instead of "SSL didn't help". The marginal target is the only one of the three edits that can also improve the *representation* used by P1/P2/P3 heads.

**Effort:** medium. **Risk:** medium. Real risks: the marginal target is near-zero for most nodes, reproducing degeneracy in a new place (mitigate with normalisation by `|marginal|` or a rank/contrastive form); and adding a mask token changes the input distribution, so the whole LP-FT schedule needs re-tuning (`mask_rate` sweep, not just 0.25).

**Validation.** (a) **Identifiability probe:** train a linear classifier to separate masked from legitimately-zero-feature nodes on pre-SSL representations — before vs after the mask-token fix; near-chance before = the mask was invisible. (b) **Rerun the W4 ablation** with in-mask vs project-level validation, all other things equal — this isolates cause (2). (c) **Primary endpoint = downstream metrics on the ~13% informative subset** (within-project Spearman, MAE), because aggregate R² is dominated by degenerate labels and will hide any real effect. (d) Report the marginal-target loss distribution (fraction of nodes with |marginal| below a threshold).

**Addresses:** W4 (primary), W5 (secondary via the marginal weighting), W1 (secondary — the pretext stops paying for degenerate symmetric nodes). **Not:** W2 directly, W3.

---

### P6 — Evaluate in **objective space**: value-of-prediction, integration gain, and bound-based regret

**What to change.** Add three reporting layers, all modelled on the paper's conventions:

1. **Value of prediction (VoP)** = `1 − obj(schedule from predicted durations/delays) / obj(oracle schedule using realised values)`, with the oracle solved under the **same mode set and pruning** so the comparison is apples-to-apples. This converts W2 ("R² ≈ 0.02 on delay") from a depressing fact into the actionable question "how much objective does that error actually cost?" — often little, when prediction error is orthogonal to the binding constraint.
2. **Integration-gain ablation mirroring Appendix A.1.** The paper's headline evidence is a comparison against decoupled **select-then-schedule / schedule-then-select** methods, worth **~7% on average** (pp. 2, 7). Our pipeline currently reports prediction metrics and solver regret separately. Add the decoupled baseline: predict once → freeze mode choices → schedule, versus the current integrated/CI-pruned CP-SAT sweep, and report the gap in the **same objective units** on the same instances.
3. **Bound-based regret when optimality is unproven** — adopt the paper's reporting policy verbatim: report the gap to the best bound reached at the time limit and state the count of instances that hit the limit (Table 3.5 caption, p. 61; Table 3.6's Initial/Best LP gaps, p. 62; Table 4.2's "45 instances … 20 minute time limit", p. 85). Pair with P4's interval bound so the denominator is available on every instance.

**Why.** Two of the five known weaknesses (W1, W2) are *measurement* problems as much as modelling problems: a saturated accuracy metric and a near-zero R². The paper's contribution is not that it predicts anything well; it is that it **quantifies the value of a modelling choice in objective units against decoupled baselines and reports bounds when optimality is out of reach**. Transferring that discipline is the cheapest high-value change available to us.

**Where it lives:** evaluation.

**Expected effect.** A defensible headline number ("the predictor is worth X% of objective vs a constant baseline") instead of an R² that invites dismissal; an honest, citable statement of where the integrated model beats decoupled alternatives; and removal of the "proven optima only" asterisk on regret.

**Effort:** low. **Risk:** low. Main cost is compute for oracle solves; the "same pruning for oracle" rule must be enforced or VoP will be inflated by giving the oracle an unfairly enlarged mode set.

**Validation.** (a) Confirm the oracle objective is a true bound (same feasible mode set, optimality proven where possible; otherwise use P4's bound). (b) **Responsiveness test:** inject known noise of increasing magnitude into predicted durations/delays and confirm regret increases monotonically — a flat curve means the metric is not measuring anything and must be reported as such. (c) Report VoP separately for the ~13% informative subset and the degenerate rest.

**Addresses:** W1, W2 (both by reframing them into objective-space). **Not:** W3, W4, W5.

---

## 3. Coverage map against W1–W5

| Weakness | Addressed by | Strength of the link |
|---|---|---|
| **W1** `duration_factor` ~85% degenerate at 1.0 | **P1** (primary), P5 (via pretext weighting), P6 (reframes as objective loss) | Strong. The spread-based `a_t` label is non-zero for the symmetric 68% mass by construction, and the paper supplies the weighting algebra (2.2/2.3) and three zero-parameter baselines to report against. |
| **W2** HGT ≈ constant baseline, R² ≈ 0.02 on delay | **P2** (primary), P3, P1, P6 | Moderate. P2 supplies the missing structural features (critical-path length via `ρ`, total float) and a principled reason a 1-hop direct-predecessor `scatter-MAX` cannot express them. Nothing here *guarantees* a gain; P2 is falsifiable. |
| **W3** shift nodes carry no information | **nothing** | The paper is silent on entity/feature informativeness. Its only relevant service is methodological: Appendix A.1's benchmark-methods discipline supports dropping the shift entity as an ablation, but adds no new evidence. The honest move is to remove the shift node type and the `(task, constrained_by, shift)` / reverse edge types on the strength of the existing 62/88 measurement. |
| **W4** SSL ablation showed no benefit (one variant worse) | **P5** (primary) | Moderate-to-strong on the *diagnosis*: a LayerNorm-invisible zero mask, an in-masked-set validation split, and a purely additive pretext are three concrete, individually testable causes. Success is defined as a mechanism-level explanation, not necessarily a metric win. |
| **W5** only ~13% of activities carry informative dispersion | **P3** (primary), P1, P2, P5 | Strong for P3 (gate the `σ`/delay heads on schedule actionability, train calibration on the actionable subset only) and P1 (the label is non-zero exactly on the dispersed mass). |

**Not addressed by any proposal, and I will not pretend otherwise:** W3; the stochastic/3-point distributional modelling itself; calibration of `uncertainty_sigma` as a *probability*; and the multi-mode alternative-selection machinery (the paper's jobs have fixed durations `τ_j`, p. 8).

---

## 4. Verdict for THIS project: **MEDIUM**

**Why medium and not high.** The paper is a deterministic operations-research dissertation on security-mitigation *deployment*. It contains no machine learning, no graph neural networks, no self-supervision, no distributional forecasting, and it **explicitly trades stochasticity away** to buy the RCPSP coupling (p. 2, on Zheng et al. 2019). It also has no notion of **modes** — a job is one fixed duration `τ_j` (p. 8) — so it cannot inform the multi-mode crashing structure or the `ε`-constraint Pareto frontier directly. Against the five measured weaknesses it has a real, primary hit on **W1** and on **W4's diagnosis**, a plausible route on **W2** and **W5**, and nothing at all on **W3**.

**Why medium and not low.** Within that scope the transfer is unusually concrete and cheap. Four of my six proposals rest on equations and results stated in the 24 readable pages, not on speculation:

- the `α_t = a_t − a_{t+1}` equivalence and the three weighting schemes (pp. 11–12) — a ready-made, parameter-controlled fix for the degenerate target (P1);
- the extended precedence set `P̂` with longest-path lags `ρ_ij`, and the explicit proof that direct precedences alone are insufficient (p. 14) — an exact structural diagnosis of the direct-predecessor `scatter-MAX` branch (P2);
- the interval relaxation plus rolling-horizon heuristic, reported to beat a general-purpose MIP solver on 33/35 larger instances in 30 minutes (pp. 2, 7) — directly relevant to our CP-SAT half (P4);
- the Ch. 3 actionability result — "if the adversary has already completed an action, delaying that action has no benefit" (p. 2) — which is a clean, previously absent justification for a schedule-gated hurdle/`σ` head (P3);
- and the reporting conventions (gap-to-best-bound when the time limit binds, Table 3.5/3.6; decoupled select-then-schedule baselines worth ~7%, Appendix A.1) — a template for turning W1/W2 from unflattering metrics into objective-space numbers (P6).

Two caveats a reviewer should hold me to. First, the numeric claims (**~7% integration gain**, **33/35**, **5–10% heuristic gaps**) come from the front matter of a preview, not from tables I could read; treat them as the author's assertions until the full text is available. Second, P1 and P5 are partly *measurement repairs* rather than model improvements — and for W1 that is the correct framing: if `E[duration_factor] = 1.0` exactly for ~85% of activities because of profile symmetry, then reporting an "accuracy within 10%" figure on that target is reporting the dataset, not the model, and the fix is a new target and a required zero-parameter baseline, not a bigger network.

### What this paper cannot help with

1. **The predictive core.** No content on heterogeneous graph transformers, attention over typed edges, residual/gated DAG branches, cascading decoder heads with gradient detachment, hurdle/zero-inflated likelihoods, or signed z-score `σ` regression. Nothing here will improve the HGT architecture (W2) except by supplying the *features* it is missing (P2).
2. **Self-supervision as such.** Appendix A.2 is "Data Generation", not representation learning. P5's pretext redesign is *inspired by* the paper's non-additivity claim (p. 7), but the paper gives no SSL recipe, no masking study, and no evidence about pretext choice.
3. **Stochastic and robust optimisation, and uncertainty calibration.** The model is deterministic; the author says so and says why (p. 2). There is no scenario model, no chance constraint, no distribution over `τ_j`, and nothing that constrains `uncertainty_sigma` to be calibrated. Our 3-point DSLIB estimates and the dispersion in the 13% informative activities (W5) get no methodological support beyond schedule-gating (P3).
4. **Multi-mode / crashing alternatives.** Jobs have a single duration and a single per-period resource vector (p. 8, Table 2.1). No mode set, no mode-selection variable, no time–cost trade-off. Nothing to transfer to the crashing-mode structure, and nothing on `ε`-constraint Pareto construction.
5. **Label construction and data quality in DSLIB (W1).** The paper never touches a real project dataset of this kind; its instances are generated (Appendix A.2). It supports the *argument* that the current label is a construction artifact, but it cannot fix the artifact — P1 is my proposal, not the paper's.
6. **Shift/calendar entities (W3).** Silent. No guidance on entity typing, calendar modelling, or feature informativeness.
7. **Evaluation metrics for probabilistic forecasts.** Skill score vs constant/PERT baselines, within-project Spearman, and tolerance-band accuracy are our inventions; the paper's evaluation vocabulary is optimality gaps, LP-relaxation bounds, and instance counts at a time limit. Useful for objective-space reporting (P6), useless for forecast-quality metrics.
