# Review: Pisinger & Ropke, "Large Neighborhood Search" (Handbook of Metaheuristics chapter)

Target system: stochastic multi-mode RCPSP with time–cost–risk trade-off on DSLIB/"PSLIB"
(88 projects, 4,732 activities) — HGT predictive half + OR-Tools CP-SAT optimisation half.

---

## 1. Theme — what this paper actually contributes

This is a **methodological survey of a metaheuristic family, not a model and not a dataset paper.**
Its contribution is a precise, parameterised recipe for turning *any* existing construction
heuristic or exact solver into a search operator over a very large neighbourhood.

**Core mechanism (LNS, Shaw [51], CP-98, LNCS 1520, pp. 417–431).** A neighbourhood is never
enumerated; it is *implied* by a **destroy** method `d(·)` and a **repair** method `r(·)`
(Algorithm 1, p. 9):

```
xt = r(d(x));  if accept(xt, x) then x = xt;  if c(xt) < c(xb) then xb = xt
```

The paper is explicit that the neighbourhood of a 100-customer instance at 15 % destruction has
`C(100,15) = 2.5 × 10^17` removal choices (p. 8) — the search *samples* it, it does not enumerate it.

**Taxonomy (VLSN, Ahuja et al. [2], *Discrete Applied Mathematics* 123:75–102).** Three families:
(1) variable-depth / ejection-chain methods (Lin–Kernighan [29]; Glover [19]; filter-and-fan
Glover & Rego [20]); (2) network-flow-based improvement — cyclic exchange (Thompson [53]),
path/compounded swap, assignment-and-matching neighbourhoods (Sarvanov & Doroshko [49],
Punnen [42]); (3) restrictions to polynomially solvable special cases (Halin graphs, [12]).

**Adaptive LNS (ALNS, Ropke & Pisinger [45], *Transportation Science* 40(4):455–472).**
A portfolio of destroy operators `Ω−` and repair operators `Ω+`, selected by roulette wheel
`φ−j = ρ−j / Σ_k ρ−k`, scored per iteration by

```
ψ = ω1 (new global best) ≥ ω2 (better than current) ≥ ω3 (accepted) ≥ ω4 (rejected) ≥ 0     (Eq. 1)
ρ_a ← λ ρ_a + (1 − λ) ψ,   λ ∈ [0,1]                                                          (Eq. 2)
```

with the important practical detail that **ψ should be normalised by the operator's time
consumption** when operators differ in cost (p. 12) — otherwise slow-but-good repairs monopolise
the weights.

**Operator design guidance (Section 2.2, pp. 13–15).** Random destroy = diversification; **worst /
critical destroy** (`q` variables with large cost or that spoil structure) = intensification;
**related destroy** (Shaw's relatedness measure: distance *and* demand similarity) so that the
freed set is easy to interchange; **history-based destroy** ([40], *C&OR* 34(8):2403–2435), which
removes variables that historical evidence says are currently assigned an improper value. Repair
may be greedy, approximation, or **exact** — the paper frames `d`/`r` as **fix/optimize**: destroy
*fixes* part of the solution, repair *re-optimises* the rest (p. 10). **Coupled neighbourhoods**
`K_i ⊆ Ω+` restrict which repairs may follow which destroy; `K_i = ∅` means the operator does both
steps, so an ordinary local search can be entered as a competitor (p. 14).

**Reported evidence in the paper that matters for us**

| Claim | Citation / location |
|---|---|
| ALNS for **RCPSP** is "among the three best on the well known **PSPLIB** benchmark instances" | Muller [33], MIC 2009; p. 18 |
| **LSSPER**: LNS for RCPSP | Palpant, Artigues & Michelon [35], *Annals of OR* 131:237–257; p. 15 |
| Hundreds of tasks + technicians solved in **< 15 minutes** | Cordeau et al. [11]; p. 18 |
| ILP-based refinement improved **13 best-known** distance-constrained CVRP solutions | De Franceschi, Fischetti & Toth [16], *Math. Prog.* 105:471–499; pp. 7, 17 |
| Advanced (branch-and-price) **repair** gave the best results — "probably due to the advanced repair operator" | Prescott-Gagnon et al. [41]; p. 17 |
| Combining **small and large** neighbourhoods beats either alone | Gutin & Karapetyan [24]; p. 19 |
| "Even a simple outer metaheuristic improves upon a pure descent approach" | p. 16 |
| LNS is a good **benchmark** for more sophisticated methods | Conclusion, p. 19 |
| Degree of destruction is the critical knob: too small loses the large-neighbourhood effect, too large degrades LNS into repeated re-optimisation | p. 10 (Shaw [51] ramps it; Ropke & Pisinger [45] sample it randomly from an instance-size-dependent range) |
| LNS suits **tightly constrained**, partition-structured problems | pp. 10, 18–19 |

**Relevance to our architecture.** Our optimisation half currently does one-shot ε-constraint
CP-SAT with Criticality-Index-guided pruning of mode alternatives, and reports regret against
proven unpruned optima. That is precisely the setting the paper addresses: we already own a strong
exact repair operator (CP-SAT), which is the expensive half of any good LNS, and we are currently
using it in the least efficient way possible (one monolithic solve per ε-level). Conversely, the
paper gives us **nothing** for the predictive half: it contains no learning, no probabilistic
duration model, no graph representation, and no stochastic treatment whatsoever.

---

## 2. Concrete proposals

### P1 — Replace one-shot ε-constraint CP-SAT with an LNS destroy-and-repair loop (CP-SAT as the repair operator)

**What to change.** Keep the CP-SAT model and the ε-constraint frontier, but wrap it:

- **Destroy:** pick a subset `D` of activities with `|D| = q`. Fix every activity *not* in `D` to
  its incumbent mode (add `mode[a] == incumbent_mode[a]`), leave the mode/timing variables of `D`
  free.
- **Repair:** re-solve the restricted CP-SAT to optimality-or-time-limit. This is exactly the
  paper's **fix/optimize** reading of destroy/repair (p. 10) and mirrors LSSPER [35] and Muller's
  ALNS-RCPSP [33].
- **Destroy schedule:** two operators, both from the paper — Shaw-style *gradual ramp* of `q` with
  periodic **reset to `q = 1`** (Bent & Van Hentenryck [4], *Transportation Science* 38(4):515–530,
  p. 17), and *`q` drawn randomly from an instance-size-dependent range* ([45], p. 10). Cap `q` at
  the "maximum degree of destruction" `q` of Figure 4 (p. 14).
- **Repair portfolio, not a single repair:** mix (i) CP-SAT exact repair, (ii) a greedy repair
  (cheapest feasible mode by duration/cost subject to precedence), because the paper warns that an
  *optimal* repair "may not be attractive from a diversifying point of view: only improving or
  identical-cost solutions will be produced" (p. 10). Cite Prescott-Gagnon et al. [41] for the
  counterweight that advanced repairs do win in practice — the portfolio lets ALNS decide per
  project.
- **Ejection-chain option:** instead of a flat set `D`, cascade the destruction along the
  precedence DAG (free a successor when its predecessor's mode changes), following Glover's
  ejection chains [19] and VDNS's "freeze all moved objects to prevent cycling" (p. 5).

**Where it lives:** solver.
**Expected effect:** the CI-guided pruning is a *one-way* commitment made before any solve; LNS
makes it reversible and budget-allocated. This is the single largest lever on the regret numbers,
and the paper's own evidence for RCPSP/PSPLIB is that ALNS lands in the top three on that
benchmark. Expect the biggest gains on the tightly resource-constrained DSLIB projects where the
CI-pruned frontier is provably suboptimal.
**Effort:** medium (model reuse; new outer loop + operator plumbing; no change to the predictive
half).
**Risk:** low–medium. Main risk is budget accounting: the headline regret comparison must be run at
**equal CP-SAT budget** (same number of solve calls or same total time limit), otherwise the LNS
wrapper trivially wins by spending more. Secondary risk: on the many tiny DSLIB projects (4,732
activities / 88 projects ≈ 54 activities each), `q` must be adapted per project or LNS degrades to
re-solving the whole instance (the p. 10 warning).
**Validation:** at fixed budget, compare hypervolume of the ε-frontier and regret vs the **proven
unpruned optima** we already compute; report per-project win/loss/tie over all 88 projects, not
aggregates; sweep `q` and the ramp/reset schedule; include the no-destroy control (pure ε-constraint)
in the same harness.

---

### P2 — Adaptive operator selection with the paper's ψ/ρ machinery, SA acceptance, and time-normalised scores

**What to change.** Introduce ALNS's adaptive layer verbatim:

- `Ω−` = {random destroy, worst/critical destroy, related destroy, uncertainty-gated destroy (P3),
  history-based destroy}. `Ω+` = {CP-SAT exact repair, greedy insertion repair}.
- Per iteration compute `ψ` with **Eq. (1)** using `ω1 ≥ ω2 ≥ ω3 ≥ ω4 ≥ 0`, then update the two
  selected weights with **Eq. (2)** `ρ_a ← λρ_a + (1−λ)ψ`, `λ ∈ [0,1]` (p. 12).
- **Normalise ψ by the CP-SAT repair wall-clock** (p. 12). This is not optional for us: a CP-SAT
  repair on a 200-activity DSLIB project costs orders of magnitude more than a greedy repair, and
  without normalisation the adaptive layer will simply select the slowest operator forever.
- **Acceptance:** replace the implicit pure-descent acceptance with the simulated-annealing
  criterion the paper recommends, `accept if c(xt) ≤ c(x)`, else with probability
  `exp(−(c(xt) − c(x))/T)`, `T ← αT` (`0 < α < 1`) ([45], [50], pp. 9–10). The paper states plainly
  that "even a simple outer metaheuristic improves upon a pure descent approach" (p. 16).
- **Coupled neighbourhoods:** define `K_i ⊆ Ω+` so that the uncertainty-gated destroy may only be
  repaired by the exact CP-SAT repair, while random destroy may use either (p. 14). Include one
  operator with `K_i = ∅` — a classic small-neighbourhood local-search climb competing as a peer,
  justified by Gutin & Karapetyan's [24] finding that small + large neighbourhood combinations win
  (p. 19).
- **History-based destroy:** persist, across the ε-sweep, a count of how often fixing activity `a`
  to mode `m` preceded a rejected or worsened solution, and bias destruction toward those
  `(a, m)` pairs — Ropke & Pisinger's history-based destroy [40], described p. 13.

**Where it lives:** solver.
**Expected effect:** robustness across 88 heterogeneous projects without hand-tuned pruning
thresholds; the paper's stated benefit is exactly this — limited calibration, automatic adaptation
to instance characteristics (p. 15). It also replaces the fragile CI-pruning hyperparameter
(pruning aggressiveness) with a self-tuning operator weight.
**Effort:** medium.
**Risk:** low. Extra parameters (`ω1..ω4`, `λ`, `T0`, `α`) but the paper notes that uniform random
operator selection *without* the adaptive layer is "robust … with considerably fewer parameters"
(p. 15), which gives a safe fallback that the ablation can select.
**Validation:** A/B against (a) uniform random operator selection, (b) fixed CI-pruning, on the
existing 10-fold graph-level leave-one-project-out folds; report per-fold and per-project
improvement, time-normalised frontier quality, and a sensitivity sweep on `λ`; log the learned
operator weights per project and check they correlate with project features (e.g. resource
tightness).

---

### P3 — Couple the predictive half into the destroy operator (uncertainty- and dispersion-gated destruction)

**What to change.** Today the HGT heads (`duration_factor`, hurdle `expected_delay`, `sigma`) feed
only the stochastic modelling; the solver's pruning uses the Criticality Index. Make the destroy
score *learned*:

```
score(a) = α1 · CI(a)
         + α2 · sigma(a)                       # HGT uncertainty head, z-scored
         + α3 · |E[duration_factor(a)] − 1|    # where the model disagrees with the plan
         + α4 · P(delay>0)(a) · magnitude(a)   # hurdle magnitude
         + α5 · resource_contention(a)
```

Destroy the `q` highest-scoring activities (and their ejection-chain descendants). This is
**worst/critical destroy** (p. 13) with a learned definition of "worst", and it instantiates the
paper's own note that "a further improvement is to identify removed nodes and insertion points in a
clever way" (p. 7, discussing De Franceschi et al. [16]). Define **relatedness** (Shaw [51], p. 13)
on our actual graph: DAG hop-distance + shared resources under `(task,uses,resource)` + same shift
profile + similar predicted `sigma`.

**The degeneracy hook.** Add one mandatory operator that always includes, scaled to `q`, the
activities where the label is *not* degenerate: `|E[dfac] − 1| > ε` (≈15 % of activities per W1)
and the ~13 % carrying genuine dispersion (W5). For those activities a different mode can actually
move the frontier; for the other ~85 % the mode choice is near-irrelevant. Concretely: a
"informative-subset destroy" that samples `q` from the top-decile-`sigma` activities plus their
resource-conflicting neighbours.

**Where it lives:** solver (consumes predictive outputs; no retraining).
**Expected effect:** reallocates the CP-SAT budget to the ~13–15 % of activities that can change the
answer. On DSLIB this should reduce regret most on the projects with the highest informative-activity
share, and it gives the predictive half a *causal* role in the pipeline for the first time —
currently a better `sigma` head buys nothing operationally.
**Effort:** medium.
**Risk:** medium. The `sigma` head is trained on a target with only ~13 % informative dispersion, so
it may be near-constant; that would collapse this operator into CI-only. Mitigate by keeping the
coefficients `α` adaptive (they are just ψ-scored operators under P2) and by ablating each score
component separately.
**Validation:** ablation of each `α` term against CI-only destruction at equal budget; sweep `q ∈
{1 %, 5 %, 15 %}`; regress per-project regret reduction on the project's informative-activity share
(a real effect should show a positive slope); report top-decile-`sigma` recall of the activities
whose mode actually changes in the proven optimum.

---

### P4 — Informativeness-weighted objective + ramped "destruction" curriculum for the predictive half

**What to change.** The Smooth-L1 reconstruction and the `duration_factor` regression are currently
uniform over activities and features, on a target where ~85 % of activities have
`E[duration_factor] = 1.0` exactly (W1). Two edits:

1. **Weight the reconstruction/regression loss** by per-activity, per-target informativeness:
   `w(a) = 1 + κ · 1[|dfac(a) − 1| > ε]` for the duration head, and
   `w(a) = 1 + κ · IQR(a)/median(a)` for the feature reconstruction (empirical dispersion, W5).
2. **Ramp the difficulty as a curriculum**, mirroring the paper's central knob: Shaw [51] "proposed
   to gradually increase the degree of destruction" and Bent & Van Hentenryck [4] reset the
   destruction count to 1 at regular intervals before ramping again (p. 17). Transfer the schedule
   to the mask rate rather than a mask ratio that is fixed at 0.25 for all 88 projects.

The paper's warning transfers directly: "if only a small part of the solution is destroyed then the
heuristic may have trouble exploring … if a very large part of the solution is destroyed then the
LNS heuristic almost degrades into repeated re-optimization" (p. 10). A fixed 25 % mask over a
dataset that is 85 % constant is mostly *repeated re-optimisation of constants*.

**Where it lives:** predictive (loss/curriculum); overlaps ssl.
**Expected effect:** gives the `duration_factor` head a target with actual variance, which is the
precondition for beating the constant baseline on the non-degenerate subset. Note honestly: this
does **not** manufacture information that is not in DSLIB; it only stops the model from spending
capacity on the 85 % that is already determined.
**Effort:** medium (loss weighting + schedule; no architecture change).
**Risk:** medium–high. Up-weighting the non-degenerate activities shrinks the effective sample to
roughly 700 of 4,732 activities — high variance, and a real chance of overfitting. Keep the
degenerate-subset metric as a control: a genuine effect should not degrade it.
**Validation:** same 10-fold graph-level LOPO CV; paired bootstrap over the 88 projects; report the
metric on (a) all activities and (b) the non-degenerate subset; check that the gain survives a
`κ`-sweep and does not appear only at the `κ` that was tuned on validation.

---

### P5 — Fix the Phase-0 SSL protocol (the paper's "degree of destruction" critique maps onto our mask design)

**What to change.** Three defects, all diagnosable through the paper's destroy-scope discussion:

1. **Fixed mask rate 0.25 for every project.** Replace with a rate sampled per batch from a range
   scaled by the number of task nodes in the project graph — Ropke & Pisinger's "choose the degree
   of destruction randomly in each iteration by choosing the degree from a specific range dependent
   on the instance size" ([45], p. 10) — combined with Shaw's gradual ramp + periodic reset
   ([51], [4], p. 17).
2. **Masking by setting 18 features to 0.** Zeroing is off-manifold, and it collides with 6 resource
   and 5 shift features that are count/one-hot-like, where 0 is a *meaningful* value ("uses no
   resource of type k" / "not constrained by shift s"). Use a learned mask token or the training-fold
   channel mean. The paper's related constraint is that the destroy method "must also be chosen such
   that the entire search space can be reached … it cannot focus on always destroying a particular
   component of the solution" (p. 10) — a mask that pushes every masked node to the same corner of
   feature space is exactly such a bias.
3. **Validation split taken from within the masked set, with early stopping on that loss.** The val
   loss is then a reconstruction metric on nodes the encoder was told to reconstruct *within the
   same graph* — it is not a generalisation estimate, and early stopping is targeting the wrong
   quantity. Take the validation loss on **unmasked** nodes of **held-out projects** (consistent
   with the graph-level LOPO protocol used everywhere else).

**Where it lives:** ssl.
**Expected effect:** the current protocol can plausibly explain W4 on its own (an SSL variant
performing *worse* than from scratch is the signature of a val signal that does not track
transfer). Fixing the protocol is the only way to get an interpretable SSL verdict.
**Effort:** low–medium.
**Risk:** medium. If W5's scarcity of dispersion is the real ceiling, the fixed protocol may still
show no gain — that is a legitimate, publishable negative result, and it should be reported as such
rather than as an SSL success.
**Validation:** 3-way ablation under identical LOPO folds and identical compute: (a) from scratch,
(b) current fixed-0.25 zero-masking, (c) new adaptive mask + mask token + unmasked-held-out val.
Report per-fold deltas, fraction of folds improved, and the correlation between the new val loss and
downstream fine-tuned performance (a working SSL protocol should show one).

---

### P6 — Rebuild the evaluation layer around stratified, non-degenerate subsets and an LNS benchmark baseline

**What to change.** The paper's conclusion recommends simple LNS heuristics be used "for benchmark
purposes when developing more sophisticated methods" (p. 19) — that is a directly transferable
methodological instruction.

1. **Stratified reporting.** Compute skill score vs constant/PERT, R², accuracy-within-tolerance,
   within-project Spearman and MedAE separately on: (a) all activities; (b) activities with
   `E[dfac] ≠ 1.0` (≈15 %); (c) activities with non-zero dispersion (≈13 %); (d) the 26/88 projects
   with non-trivial shift structure. Recompute the constant and PERT baselines **on the same
   subset** for each row. This is the only way to distinguish "the HGT matches a constant" from
   "the metric was pre-determined by label construction" (W1, W2, W5).
2. **Per-project win/loss/tie** over the 10 LOPO folds instead of aggregate means, matching the
   ALNS operator-scoring philosophy: iteration/instance-level outcomes carry the signal.
3. **An LNS baseline for the solver half.** Implement the minimal destroy-and-repair loop
   (random destroy + greedy repair, SA acceptance, ~100 lines) and run it at the same budget as the
   CP-SAT + CI-pruning pipeline. The sophistication of the current solver has to justify itself
   against it.

**Where it lives:** evaluation.
**Expected effect:** makes the headline accuracy-within-10 % claim falsifiable; surfaces where (if
anywhere) the predictive half has real signal; gives the solver half an honest floor.
**Effort:** low.
**Risk:** low. The main risk is organisational, not technical: some existing headline numbers will
get worse on the informative subsets, and that is the point.
**Validation:** it *is* the validation instrument. Success criterion: the stratified table changes a
conclusion (identifies at least one subset where the model is above baseline and one where it
matches the constant), and reruns are bit-reproducible across the same folds.

---

## 3. Coverage of the known weaknesses

| Weakness | Addressed? | By which proposal, and to what extent |
|---|---|---|
| **W1** `duration_factor` ~85 % exactly 1.0; within-10 % accuracy pre-determined by label construction | **Partially** | P6 exposes it directly (subset-restricted metrics with subset-restricted baselines) and P4 stops the model spending capacity on degenerate targets. Neither *fixes* it — that is a DSLIB label-construction fact, not a modelling error. |
| **W2** HGT ≈ constant baseline on `duration_factor` (R² ≈ 0.02 on delay) | **No** | The paper contains no learning component. P6 will show *whether* the near-baseline result holds on the non-degenerate subset, but nothing here raises R². |
| **W3** shift nodes carry almost no information (62/88 Mon–Fri 8 h, empty holiday lists) | **No** | No representation-learning or feature-selection content. P6(d) at best quantifies the null result on the 26/88 non-trivial projects. |
| **W4** SSL ablation showed no benefit; one SSL variant worse than from scratch | **Yes** | P5. The within-masked-set validation split with early stopping is a concrete, fixable protocol defect; the paper's destroy-scope analysis justifies adaptive masking and non-zero mask tokens. This is the proposal most likely to change a reported conclusion. |
| **W5** only ~13 % of activities carry informative dispersion | **Partially** | P3 (route the CP-SAT budget to the informative 13 % via `sigma`/dispersion-gated destruction) and P4 (weight the reconstruction loss by dispersion). The paper cannot create dispersion that the data lacks — both proposals *exploit* the structure rather than repair it. |

---

## 4. Verdict for THIS project

**Medium.**

**Why not high.** This paper is a 2010 handbook chapter on a *deterministic* metaheuristic. It has
nothing to say about the three weaknesses that actually bound the current results: the label
degeneracy (W1), the predictive half's failure to beat a constant (W2), and the informational
emptiness of the shift entity (W3). It offers no method for stochastic durations, no scenario or
chance-constrained machinery, no risk measure, no learning, and no feature-engineering guidance. Our
problem is explicitly *stochastic* multi-mode RCPSP with a risk objective; the paper's entire
evidence base — Shaw's LNS on VRPTW, ALNS on PDPTW, Muller on single-mode PSPLIB — is deterministic.
Every risk-aware extension has to be built by us, and the SA acceptance function needs redefinition
because "cost" here is a three-dimensional (time, cost, risk) ε-constrained objective, not a scalar.

**Why not low.** Three reasons. First, it targets the half of the system where the paper's own
evidence is strongest and most directly comparable: **Muller [33] reports an ALNS-RCPSP among the
three best algorithms on PSPLIB** — the same benchmark family as our DSLIB/"PSLIB" data — and LSSPER
[35] is LNS for RCPSP. Our pipeline already owns the expensive component any good LNS needs (an
exact CP-SAT repair); today it is spent as a single monolithic solve per ε-level with irreversible
CI-guided pruning. P1+P2+P3 convert it into a reversible, budget-adaptive search with a
self-tuning operator portfolio, at medium effort and low risk. Second, P6 is nearly free and
materially raises the paper's credibility: the paper's explicit recommendation to use simple LNS as
a *benchmark* for sophisticated methods is exactly the discipline our evaluation currently lacks.
Third, P5 gives a concrete, testable explanation for W4 — an SSL protocol whose validation loss is
measured on a subset of the masked nodes — which is the cheapest of the five weaknesses to actually
move.

**What the paper cannot help with, stated plainly.** It cannot make the HGT beat a constant on a
target that is constant 85 % of the time; it cannot give meaning to a shift node that encodes
"Mon–Fri, 8 h, no holidays" for 62 of 88 projects; it cannot repair a validation protocol beyond the
one structural hint above; it cannot tell us how to model 3-point PERT uncertainty inside CP-SAT;
and it publishes no multi-mode, time–cost, or risk-aware RCPSP results at all. It is a strong
optimisation-half and evaluation-half contribution attached to a system whose binding constraints
are on the predictive and data halves.
