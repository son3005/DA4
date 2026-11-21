# Review: *IBM ILOG CP Optimizer for scheduling* (Laborie, Rogerie, Shaw & Vilím, *Constraints*, 2018, DOI 10.1007/s10601-018-9281-x)

Reviewed as a source of concrete improvements for: **Stochastic multi-mode RCPSP with a time–cost–risk
trade-off** (DSLIB/PSLIB, 88 projects, 4,732 activities) — HGT predictor on the predictive half,
OR-Tools CP-SAT + ε-constraint Pareto frontier on the optimisation half.

---

## 1. Theme — what this paper actually contributes

This is a **modelling-language and solver-engineering survey**, written by the CP Optimizer authors,
of 20+ years of constraint-based scheduling at IBM/ILOG. It is *not* a machine-learning paper and
contains **zero** predictive/learning content. Its value to this project is entirely on the
**solver and evaluation halves**, plus one label-construction idea (size vs. length).

Its central thesis is the **"model-and-run" paradigm**: "modeling is by far the most important. The
automatic search provides good performance out of the box" (Abstract). Concretely it introduces a
small set of mathematical decision-variable types that replace hand-rolled integer encodings:

* **Interval variables** with a Boolean *presence status* — "an interval is said to be *absent* when
  `dom(a) = {⊥}`, *present* when `⊥ ∉ dom(a)` and *optional* otherwise" (Sec. 3.2.1). Optional
  intervals exist precisely to represent "alternative modes for executing a given activity where
  each mode specifying a particular combination of resources" (Sec. 3.2.1) — i.e. **exactly our
  crashing modes**.
* **Size vs. length + intensity functions** (Sec. 3.2.2). Length is elapsed time; **size** is work
  content. The enforced relation is
  `sz(a) ≤ ∫_{s(a)}^{e(a)} F(t)/G dt < sz(a)+1`, with `G = 100` (percent granularity) by default, and
  `sz(a) = l(a)` only when no intensity is specified. Worked example: size 14, `F` given, start 10,
  end 27, length 17, "`∫ = 1420/100 = 14.2`". Non-working time is thus absorbed by *length*, never by *size*.
* **Calendar constraints** `forbidStart(a,F)`, `forbidEnd(a,F)`, `forbidExtent(a,F)` against an
  integer step function with `F(t)=0`; the paper states this combination "make[s] it possible to
  efficiently model a wide range of resource calendar constraints" (Sec. 3.2.2).
* **`alternative(a, {b₁…bₙ})`** and the cardinality form `alternative(a, {b₁…bₙ}, c)` where
  "**c can be a variable or an expression**" (Sec. 3.5); plus **`span`** for work-breakdown structures (Fig. 3).
* **Sequence variables** + `noOverlap(π,M)` with a transition-distance matrix, `noOverlapDirect`, and
  transition-based expressions `typeOfNext/startOfNext/endOfNext/lengthOfNext/sizeOfNext` and their
  `…OfPrev` counterparts (Sec. 3.6), used to model sequence-dependent setup and transition costs.
* **`sameSequence` / `sameCommonSubsequence`** — explicitly motivated for **stochastic scheduling**:
  "In presence of uncertainties … one may be interested in building sequences of activities on
  disjunctive resources that optimize some robustness or statistical criterion (for instance the
  expected makespan). A scenario is a sub-model that defines a particular realization of the
  uncertainties … the different sequences of a given disjunctive resource across all scenarios are
  linked with `sameSequence` constraints" (Sec. 3.6). Fig. 5 gives a **2-stage stochastic job-shop**:
  `s` scenarios, shared sequencing, minimize expected makespan; "first stage variables are the
  sequence variables and second stage variables are the actual start and end dates."
* **Cumul function expressions** (`pulse`, `step`, `pulse(a,hmin,hmax)`, `stepAtStart/End`, with
  `alwaysIn(f,u,v,hmin,hmax)`, `f ≤ h`, `heightAtStart(a,f,dh)`, Fig. 6) covering both renewable and
  non-renewable resources — in the **MMRCPSP** model (Fig. 12) "both renewable (`rUsage`) and
  non-renewable (`nUsage`) resources are modeled in a very similar way using expressions (line 22
  and line 24) … the only difference being that the cumul function expression maintains a value for
  all time-points" (Sec. 4.2).
* **State function variables** with **transition distances** between states, and constraints
  `alwaysConstant(f,a,algns,algne)`, `alwaysEqual(f,a,v,…)`, `alwaysNoState(f,a)`,
  `alwaysIn(f,a,vmin,vmax)` (Sec. 3.8); used for batching + family-dependent setup on a
  photo-lithography machine (Fig. 10).

**Solver-side contributions that matter for us**

* **Presolve** rewrites bad-but-natural models (Sec. 6.1). The *MMRCPSP alternative-cost* example is
  directly on point: a plain `sum` over mode costs "is propagated independently of the alternative
  constraint … Therefore the sum computes the range **0..14 instead of 3..6**" — CP Optimizer added a
  presolve rather than extending the language, and the authors note the hand-written fix
  (`3+2*!presenceOf(modes[2])+presenceOf(modes[3])`) "is hard to extend to more than 3 variables"
  (footnote 7). Also: `endOf(pred) <= startOf(succ)` is auto-rewritten into `endBeforeStart(pred,succ)`
  "because propagation of `endBeforeStart` using the temporal network gives much better performance" (Fig. 15).
* **Logical network** of all 2-SAT presence constraints, giving O(1) access to the inferred relation
  between any two intervals; this is then used to propagate *conditional* time bounds even when
  presence is unfixed: "`tmax(pᵢ) ← min(tmax(pᵢ), tmax(pⱼ) − zᵢⱼ)`" when `x(pᵢ) ⇒ x(pⱼ)` (Sec. 6.2).
  Consequence: "if a positive cycle of optional interval variables exists, and the presence statuses
  of these intervals are all equivalent, then **all of these intervals can be made absent**."
* **Temporal network** = Simple Temporal Network extended to presence statuses; initial propagation
  by an improved Bellman–Ford [7], incremental propagation by an extension of positive-cycle detection
  [6]. Propagation is essentially free: "less than 0.1s for **20000 activities**" in the interval
  model, "negligible compared to the one of the integer models" (Sec. 7.1, Fig. 17).
* **Resource propagation**: default = timetable; optional edge-finding-based filtering, e.g. O(n log n)
  for disjunctive resources [52] and an **O(n²) timetable edge-finding for cumulative resources** [53],
  "all able to handle optional interval variables", auto-enabled during FDS or via
  `NoOverlapInferenceLevel = Extended` (Sec. 6.2/5.2).
* **LNS** over **Partial Order Schedules (POS)**: a POS is a DAG whose "important property … is that
  **any solution of the graph is also a resource-feasible solution of the original problem**"
  (Sec. 6.3). LNS fragments = subsets of intervals to relax; completion strategies are SetTimes
  variants with a failure budget "γ·n where n is the number of interval variables … γ is a
  self-adapting parameter"; convergence accelerated by **objective landscapes** [31]. LNS is made
  robust by "machine learning techniques to portfolios of large neighborhoods" [33].
* **Temporal linear relaxation** [36], solved with CPLEX at the root node of every LNS move, producing
  **indicative presence/start/end values**; it includes "logical and precedence constraints,
  alternatives, spans, energetic relaxation of resource constraints, **automatic convexification of
  the objective**". The paper flags this as *the* key ingredient for **non-regular objectives**
  (earliness/tardiness, delays): "On this type of problem, a key ingredient for search efficiency is
  the linear relaxation that is automatically used to guide the search" (Sec. 4.1).
* **Failure-Directed Search (FDS)** [54] for completeness/optimality proofs, switched on when the
  space looks small enough and LNS stops improving (Sec. 6.5).
* **Parallel + deterministic + anytime + complete**: "It is complete … It is anytime … It is parallel
  … It is randomized … It is deterministic. Solving the same model twice on the same machine, even
  when using multiple parallel workers, will produce the same results" (Sec. 5.1). 4 workers ≈ 2× faster
  than 1 worker on scheduling (Sec. 7.3).
* **Search parameters / phases / starting points** (Sec. 5.2–5.4): time/branch/solution limits;
  temporal-relaxation on/off; inference levels; three search types (default **Restart**; DepthFirst;
  Multi-point); **search phases** to order instantiation of groups of variables of the same type;
  **starting points** that may be "incomplete nor feasible" — and "if it is the case, CP Optimizer will
  first visit this solution before going on to try to find improving solutions"; and lexicographic
  multi-objective solving where `sol₁` is the starting point for `f₂`, etc.
* **Model diagnostics**: >70 warning types in 3 importance levels (Sec. 8.3); **conflict refiner**
  [30] returning a **minimal infeasible subset** (worked example: 4 tasks, each with a unique
  alternative on resource "LION" of capacity 3, windows/durations
  `[1232,1266]:19, [1238,1272]:31, [1228,1260]:22, [1230,1262]:22` — all four overlap wherever placed),
  described as "an essential tool toward **explainable scheduling**" (Sec. 8.4). Exact model export to
  human-readable `.cpo`, including "the current variable domains" from any search-tree node (Sec. 8.2).
* **Reported performance** (Sec. 7.2, from companion papers): FDS closed **535 of 552** multi-mode
  RCPSP instances, **all** instances of multi-mode RCPSP with max delays, 52 new lower bounds for
  RCPSP, 51/58 for RCPSP with max delays, 15/48 job-shop, 208/222 job-shop-with-operators, 74/107
  flexible job-shop; "except for small problems, CP Optimizer dominates MIP both in terms of proving
  optimality and solution quality" [28]. Search evolution: v12.7.1 (Apr 2017) "is on average between
  **6 and 7 times faster** than version 12.2" (Sec. 7.3). Benchmark suite: 145 problem types,
  >3000 instances, "from a few tens up to about one million activities".
* **Availability**: OPL, C++, Python, Java, C#; "the Python API is also freely available for
  independent download or update from the Python Package Index as **docplex**" (Sec. 8.1).

**Honest scope limits stated by the authors.** The conclusion lists stochastic scheduling as
*remaining* work: "we are planning to continue our effort to improve the performance and robustness of
the automatic search … also for some particular types of problems like routing problems or **stochastic
scheduling**." So the stochastic modelling in Fig. 5 is a *recipe without reported benchmark results*.
This is a vendor-authored account of its own product; the headline numbers are inherited from
companion papers [16, 33, 54], not from an independent head-to-head on our instance family.

**Relevance to us, stated plainly:** everything of value here is *solver-side modelling craft* and
*evaluation rigour*. The paper says nothing about graph transformers, self-supervised pretraining,
or how to make `duration_factor` predictable.

---

## 2. Proposals

### P1 — Model shift/calendar availability with intensity functions + `forbid*` constraints, and retire the shift node

* **What to change.** Replace the shift entity's role with solver-side calendar modelling. Encode each
  project calendar directly as an integer step intensity function `F` (granularity `G=100`) on each
  task's interval, and post `forbidStart/forbidEnd/forbidExtent` against `F(t)=0` for
  non-working instants. Critically, define task **size** = work content (from DSLIB's estimates) and
  let **length** = elapsed time stretch across non-working periods via
  `sz(a) ≤ ∫ F(t)/G dt < sz(a)+1`. In CP-SAT terms: keep `NewOptionalIntervalVar` for modes, but make
  the *duration* variable of each mode an energy-derived quantity, and restrict start times to
  calendar-legal values (a Boolean legal-start mask over the horizon, or `AddForbiddenAssignments` /
  table constraints on start values).
* **Where:** `solver` (with a knock-on `predictive` decision about the shift node type).
* **Expected effect.** The paper's claim is that intensity + `forbid*` "efficiently model a wide range
  of resource calendar constraints" (Sec. 3.2.2). For us this converts W3 from a *failed feature* into
  a *solver-side constraint* that is exact and costs nothing in the graph. It also lets the Mon–Fri
  8h case (62/88 projects) be represented as a single uniform intensity pattern rather than as
  near-constant node embeddings in a heterogeneous graph. Bonus: it attacks the conflation of
  work content and elapsed time that plausibly inflates W1's degeneracy.
* **Effort:** medium (solver-side re-encoding + a calendar parser for DSLIB; the intensity model is
  trivial for the 62 uniform projects and only interesting for the 26 with real calendars).
* **Risk:** low–medium. CP-SAT has no native intensity function; an energy/legal-start emulation is an
  approximation of the exact `sz` semantics, so results must be checked against the interval-size
  rule rather than assumed identical. Risk of *no* measured gain if 26 non-uniform calendars turn out
  to be non-binding.
* **Validation.** (a) Re-run the solver half with and without calendar encoding on the 26 non-uniform
  projects and compare makespan/cost at matched time limits; (b) count how often the calendar
  constraint is actually binding (fraction of tasks whose optimal start would be calendar-infeasible
  without it); (c) confirm the intensity encoding reproduces the paper's own arithmetic sanity check
  (size 14 / start 10 / end 27 / length 17). If binding fraction is ~0, W3's "no information" verdict
  is confirmed at the solver level too, and the shift node should be deleted outright.

---

### P2 — Move from single-point crashing to a scenario-based 2-stage stochastic model linked by shared sequencing, optimising expected cost and CVaR

* **What to change.** Adopt the Fig. 5 recipe directly: create `s` scenario sub-models, one per
  realisation of uncertain durations; **replicate the discretionary sequencing across all scenarios**
  (`sameSequence` semantics — in CP-SAT, a shared Boolean ordering variable per resource pair that is
  identical across scenario copies), keep mode selection as first-stage variables shared across
  scenarios, and let start/end dates be second-stage, per-scenario variables. Replace the scalar
  risk term with an explicit objective over scenario outcomes: expected cost plus a CVaR/WorstCase
  term, and keep the ε-constraint sweep over (cost, expected makespan, CVaR).
* **Where:** `solver` (consumes `predictive` outputs; scenario generation is a `data`/`predictive` bridge).
* **Expected effect.** This is the only construct in the paper that speaks to *stochastic* RCPSP, and
  it is a principled replacement for whatever heuristic risk proxy the current ε-constraint sweep
  uses. It also gives the predictor a *useful* job: rather than predicting a near-degenerate scalar
  (W1/W2), the HGT supplies the **scenario set** — e.g. quantiles from `uncertainty_sigma` and the
  hurdle `expected_delay` — and the solver optimises over them. Aggregate (portfolio-level)
  correctness matters more than per-activity R², which is a better fit to W5.
* **Effort:** high (model restructure, scenario count/tractability trade-off, new determinism checks).
* **Risk:** high. The paper reports **no** benchmark numbers for the stochastic models — the authors
  list stochastic scheduling as *future* work. A shared-sequence model multiplies model size by `s`
  and can blow up on the larger of the 88 projects. Also, an `s`-scenario objective is a sample
  approximation: with few scenarios, the CVaR estimate is noisy and the Pareto frontier becomes
  unstable across seeds.
* **Validation.** (a) Out-of-sample evaluation: fit scenarios on the training folds only, score the
  resulting schedules on held-out realisations (realised makespan/cost), report the **value of the
  stochastic solution** vs. the current deterministic-crashing solution on the same folds;
  (b) scenario-count sensitivity curve (`s ∈ {5,10,20,50}`) for both objective value and wall-clock;
  (c) seed-stability of the Pareto frontier (the paper insists the search is deterministic, so any
  variance is ours, not the solver's); (d) a hard gate — keep this only if VSS > 0 with a CI excluding 0.

---

### P3 — Separate *size* (work content) from *length* (elapsed time) when constructing the `duration_factor` label

* **What to change.** Re-derive the regression target. Under the paper's semantics, `sz` is work
  content and `l` is elapsed time; they coincide only when intensity is full. Today the target is
  built "symmetric around the planned duration" (W1), which is an *elapsed-time* notion. Reconstruct
  the label as a ratio of **work content** to planned work content, computed under the project
  calendar (i.e. divide out the calendar's working-time fraction over the task window), so the
  68% + 16% symmetric profiles are no longer automatically labelled 1.0.
* **Where:** `data` (label construction), with consequences for `predictive`.
* **Expected effect.** Directly attacks W1's mechanism, and only then can W2 be re-measured honestly:
  if ~85% of labels are `E[dfac] = 1.0` *because elapsed time was used*, de-conflating could restore
  variance and make the R² ≈ 0.02 result informative rather than predetermined. This is the single
  cheapest experiment with the largest interpretability payoff.
* **Effort:** low (a re-derivation script over the DSLIB Risk Analysis sheet + calendar intensity).
* **Risk:** low technically, **medium epistemically** — the hypothesis that label degeneracy is
  *partly* artifact rather than *entirely* DSLIB's profile mix may be wrong. If DSLIB reports
  estimates already in work units, this proposal yields nothing and W1 stands unchanged. It also does
  not make the HGT any stronger; it only removes a pre-determined-accuracy confound.
* **Validation.** (a) Report the exact share of `E[dfac] = 1.0` before/after; pre-register the
  expectation that it drops materially below 85%; (b) re-run the full 10-fold leave-one-project-out CV
  and the constant/PERT skill score on the new target; (c) if accuracy-within-10% does *not* move,
  conclude W1 is genuine label construction, and say so.

---

### P4 — Replace Criticality-Index mode pruning with completeness-preserving search phases + predictor starting points

* **What to change.** Stop pruning mode alternatives. Instead: (i) declare a **first search phase** over
  the mode/presence variables (exactly the paper's "group of key decision variables, such that once
  these variables are fixed, it is easy to extend the partial solution" — Sec. 5.3), instantiated
  before time variables; (ii) feed the HGT's predicted `dfac`/`delay`/`sigma` in as a **starting
  point / hint** rather than as a filter. The paper is explicit that a starting point "does not have
  to be either a complete nor feasible solution", and if feasible "CP Optimizer will first visit this
  solution before going on to try to find improving solutions" (Sec. 5.4). In CP-SAT: `AddHint` on
  interval starts + mode literals, plus `AddDecisionStrategy` with the mode variables first.
* **Where:** `solver` + `evaluation`.
* **Expected effect.** The current design measures "regret … against PROVEN unpruned optima", which
  means the pruning is a *self-inflicted* cost that the whole regret apparatus exists to quantify.
  Phases + hints are completeness-preserving (the paper's search is complete and anytime, Sec. 5.1),
  so regret attributable to pruning goes to zero by construction, while the CI/pruning machinery and
  its regret measurement can be deleted. The predictor is then judged as a *hint*, which is a much
  fairer and more useful role for a model with R² ≈ 0.02 (W2) — a weak hint costs nothing if the
  solver can still prove optimality.
* **Effort:** low–medium (rewrite the search configuration, remove pruning code, re-run the frontier).
* **Risk:** low. Main risk is CP-SAT's weaker hint/staging semantics vs. CP Optimizer's phases: hints
  are not guaranteed to be visited first, so warm-start benefit is not guaranteed. Mitigation: also
  try the paper's own staged lexicographic trick — solve `f₁`, then constrain it and solve `f₂` from
  `sol₁` (Sec. 5.4) — which is directly implementable with CP-SAT assumptions.
* **Validation.** (a) Re-solve all 88 projects unpruned with a generous budget and confirm the
  "proven optima" reference values are unchanged (they must be — this is a search-order change, not a
  model change); (b) time-to-first-feasible and time-to-proven-optimal, paired, with vs. without CI
  pruning and with vs. without hints, on identical hardware and worker count; (c) report how many
  additional projects reach proven optimality inside the budget, which is the quantity that actually
  determines how trustworthy the whole regret/ε-frontier study is.

---

### P5 — Add a temporal/LP-relaxation-guided hint layer, and concentrate the search on the informative minority via LNS fragments

* **What to change.** Two coupled changes. (i) For the non-regular delay/tardiness objective the paper
  insists on a linear relaxation that "compute[s] indicative presence, start and end values for
  interval variables" and includes "energetic relaxation of resource constraints, automatic
  convexification of the objective" (Sec. 6.4). Replicate the *role*: solve an LP relaxation of the
  mode-selection + precedence + resource-energy structure, and use its indicative solution as the
  CP-SAT hint. (ii) Adopt the LNS/POS discipline: maintain a Partial Order Schedule, and choose LNS
  fragments deliberately — biased toward the ~13% of activities with genuinely informative dispersion
  (W5) and toward critical-path activities — rather than relaxing uniformly. Objective landscapes [31]
  are the precedent for concentrating search where the objective is sensitive.
* **Where:** `solver` (and `evaluation` for the POS feasibility guarantee).
* **Expected effect.** The POS property is the strong part: "any solution of the graph is also a
  resource-feasible solution of the original problem" (Sec. 6.3), so the fragment-based search never
  wastes iterations on resource-infeasible repairs and every intermediate solution is a valid,
  reportable Pareto point. Fragment concentration converts W5 from a *measurement* ("only ~13% carry
  informative dispersion") into an *allocation policy*: spend search only where the data supports
  differentiation.
* **Effort:** high (POS construction from instantiated solutions, fragment selection, completion
  strategy, failure budget γ·n) — mitigated by CP-SAT's `AddNoOverlap`/assumptions allowing a
  simplified, less elegant version.
* **Risk:** high — this is re-implementing a mature engine component; the paper's numbers (535/552
  MMRCPSP closed; 6–7× version-over-version speedup) come from a decade of engineering, and a
  from-scratch CP-SAT LNS is unlikely to match it. The honest comparison case is *adopt CP Optimizer*
  rather than rebuild it (see P6/Verdict).
* **Validation.** (a) Does the LP-guided hint reduce time-to-proven-optimal vs. a cold start, on the
  project-size strata (small n<30 vs. large n>100 activities)? (b) Fragment ablation: uniform vs.
  dispersion-biased fragments at fixed wall-clock, comparing best-found objective and Pareto-frontier
  hypervolume; (c) verify every emitted POS solution against the resource constraints independently
  (a genuine resource feasibility checker, not the solver's own word) — this is the property the
  paper claims for POS and the one that must hold before Pareto points are reported.

---

### P6 — Use conflict refinement + model warnings as an evaluation and explainability instrument for the Pareto frontier

* **What to change.** Add three diagnostics to the evaluation half. (i) For any project where the
  σ-driven or ε-constrained model is **infeasible**, run an IIS/MUS extraction to get a minimal
  infeasible subset, exactly as in Sec. 8.4 (the worked example is a capacity=3 resource with four
  overlapping unique-alternative tasks). (ii) For each Pareto point produced *with* any pruning still
  in place, attribute loss to a named constraint via the same machinery, rather than reporting an
  opaque regret number. (iii) Export the exact generated model plus its variable domains for the
  reported optima, so the "proven optimum" claim is auditable and reproducible.
* **Where:** `evaluation`.
* **Expected effect.** Directly strengthens the paper's own framing: the conflict refiner is "an
  essential tool toward **explainable scheduling** … necessary to produce an explanation why some
  particular decisions (resource allocation, time placement) were taken". For an ε-constraint
  time–cost–risk study, an infeasible (ε_cost, ε_time, ε_risk) cell is currently just a failure; with
  an IIS it becomes a *finding* — e.g. "these 4 activities admit no mode assignment meeting ε_risk
  under resource R's capacity", which is exactly the kind of statement that makes the 88-project study
  useful to a reader. It also gives a principled triage for the ~70%-level model warnings that
  presolve-motivated formulations tend to raise.
* **Effort:** low–medium (CP-SAT does not ship a conflict refiner; the realistic paths are (a) migrate
  the Pareto sweep to CP Optimizer/docplex where refinement is native, or (b) implement a deletion-based
  MUS over the ~dozen constraint families actually present).
* **Risk:** low for the export/reproducibility half; medium for the MUS half, since a hand-rolled
  deletion-based refiner over many constraint families is slower and can return non-minimal subsets if
  cardinality-minimality is claimed without proof.
* **Validation.** (a) Reproduce the paper's own example pattern on a synthetic DSLIB-like instance
  (4 tasks, one resource, unique modes) and check the returned subset is genuinely minimal and matches
  the analytic answer; (b) re-verify every reported Pareto-optimal point by re-solving with the
  reported schedule fixed as a constraint equal to its objective value — if the model is then
  infeasible, the optimum was mis-reported; (c) audit that stored `.cpo`/model exports regenerate the
  same objective values bit-for-bit under a fixed seed and worker count.

---

## 3. Coverage of the known weaknesses

| Weakness | Addressed? | Which proposal, and how far it goes |
|---|---|---|
| **W1** — `duration_factor` near-degenerate (~85% exactly 1.0) | **Partially** | **P3** attacks the mechanism by separating work content (size) from elapsed time (length); **P1** removes the calendar confound that plausibly helps create the degeneracy. Neither can change DSLIB's underlying profile mix ('standard - symmetric' 68%, 'standard - no risk' 16%) — if those profiles are already in work units, W1 stands exactly as measured. |
| **W2** — HGT ≈ constant baseline, R² ≈ 0.02 on delay | **Indirectly only** | Nothing here improves a graph transformer. **P4** makes the weak predictor *harmless* (it becomes a hint the solver may ignore while still proving optimality); **P2** re-scopes the predictor's job from a degenerate scalar to scenario generation. Neither raises R². |
| **W3** — shift nodes carry almost no information | **Yes — the strongest match** | **P1**: intensity functions + `forbidStart/End/Extent` + state functions with transition distances give an exact, cheap solver-side calendar encoding, allowing the shift node type to be deleted from the HGT while retaining the information that actually constrains schedules. |
| **W4** — SSL/Phase-0 showed no benefit (one variant worse than scratch) | **No** | The paper contains no learning content at all. Its "presolve" is automatic *model rewriting* in the solver, not learned pretraining; it is a conceptual analogue at best, not a fix. Nothing in this paper can make masked-feature reconstruction useful. |
| **W5** — only ~13% of activities carry informative dispersion | **Partially** | **P5** turns the statistic into an allocation policy (dispersion-biased LNS fragments); **P2** avoids needing per-activity informativeness at all by making the objective depend on scenario aggregates and CVaR. Neither creates dispersion that DSLIB does not contain. |

Also **not** addressed by anything above: the cascading decoder's gradient-detachment design,
the hurdle formulation, hybrid mean/max readout, and the DAG residual branch — the paper is silent on
all of these, and I would not repurpose anything from it there.

---

## 4. Verdict for THIS project: **MEDIUM**

**Why not high.** The paper is an authoritative account of a *different, commercial solver*. Our
optimisation half is OR-Tools CP-SAT, which lacks the very primitives that carry the paper's
argument — no interval *size*/intensity functions, no sequence variables or `sameSequence`, no state
functions with transition distances, no search phases, no temporal linear relaxation exposed as a
guiding heuristic, no conflict refiner. Most of the paper's headline numbers (535/552 MMRCPSP closed,
6–7× version speedup, CP-dominates-MIP on job shop) are properties of a matured engine we would have
to *adopt*, not port — and they come from companion papers [16, 33, 54] rather than independent
evaluation. And a large fraction of our project's pain is on the **predictive** half, where this paper
has literally nothing to say.

**Why not low.** Three things are genuinely citable and actionable. First, the **MMRCPSP formulation
(Fig. 12)** is the canonical, well-tested encoding of exactly our problem class — one optional interval
variable per task-mode, renewable and non-renewable cumul functions for the two resource families —
and adopting it (whether in CP-SAT or by migrating to docplex) is a low-risk, high-confidence change.
Second, the **alternative-cost propagation pitfall** (Sec. 6.1: `sum` over mode presence propagating
`0..14` instead of `3..6`) is a concrete bug class that plausibly already exists in our ε-constraint
mode-cost encoding, and fixing it tightens the frontier without any modelling gamble. Third, the
**completeness-preserving search discipline** (phases + starting points + anytime/complete search,
Sec. 5) offers a way to retire CI-guided pruning — and with it the entire "regret against proven
unpruned optima" apparatus — which is a structural simplification of the optimisation half.

**What the paper CANNOT help with.**
1. **The predictive half, in any form.** No GNN, no SSL, no calibration, no uncertainty-quantification
   technique. W2 and W4 are untouched.
2. **W1 is a data-generation fact about DSLIB.** The paper supplies a *representation* distinction
   (size vs. length) that may partially explain it, but it cannot change the estimate profiles or make
   a symmetric label informative.
3. **W5's root cause.** ~13% informative dispersion is a property of the dataset; no solver modelling
   choice creates signal that is not there. P5/P2 can only spend effort wisely.
4. **Stochastic scheduling is explicitly unfinished in this paper.** The scenario/`sameSequence`
   recipe has no reported benchmark results, and the conclusion names stochastic scheduling as future
   work. So P2 is a *modelling idea borrowed from a figure*, to be validated from scratch on our 88
   projects — not an evidenced speedup to be relied upon.
5. **Scale evidence does not transfer directly.** The reported "less than 0.1s for 20000 activities"
   is temporal-network propagation only, on a chain model, on a 2013-era MacBook Pro — it is not
   evidence that our 4,732-activity multi-mode stochastic instances with 88-project graph-level CV
   will be easy.
