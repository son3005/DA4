# Paper review: "Investigating constraint programming and hybrid methods for real world industrial test laboratory scheduling"

Geibinger, Mischek & Musliu. *Journal of Scheduling* (2024) 27:607–622. DOI 10.1007/s10951-024-00821-0.
TU Wien, Christian Doppler Laboratory for AI and Optimization for Planning and Scheduling.

Reviewed against: **Stochastic multi-mode RCPSP with time–cost–risk trade-off** (HGT predictive half + OR-Tools CP-SAT
optimisation half on DSLIB/PSLIB, 88 projects, 4,732 activities).

---

## 1. Theme — what the paper actually contributes

The paper attacks **TLSP-S**, the *scheduling stage* of an industrial test-laboratory scheduling problem that the same
group introduced earlier (Mischek & Musliu 2018a,b, 2021). The grouping stage (batching small tasks into jobs) is assumed
given; what remains is an RCPSP-flavoured problem with **heterogeneous resources** (employees with per-job qualifications,
workbenches, equipment *groups* of similar devices), **release dates + deadlines + soft due dates**, **linked jobs**
(jobs that must share the same employee), **pre-assigned "started" jobs**, and **three modes per job**. The paper's
concrete contributions, all citable with numbers:

1. **Two CP models.** A solver-independent MiniZinc model (compiled to Chuffed 0.10.3 / LCG, with CPLEX 12.8.0 as a
   cross-check) and an IBM ILOG CP Optimizer 12.8.0 model built from **optional intervals** with
   `alternative` / `noOverlap` / `span` / `endBeforeStart` (Sect. 4.6, eqs. 26–45). The MiniZinc model uses
   per-(job, resource) assignment booleans and three `cumulative` constraints per resource (eqs. 16–18).

2. **A hard-won negative result on unary-resource encodings (Sect. 4.2).** Three encodings were tried:
   - *time-indexed* (eqs. 12–14): "the number of generated constraints is cubic"; for larger instances "the model did not
     compile within our experimental time out, even for the smallest instances";
   - *overlap/pairwise* (eq. 15): also "produced too many constraints and was thus impractical for larger instances" —
     the authors note Young et al. (2017) were fine with it because *their* largest instances had 60 resources and 42
     activities, whereas TLSP-S instances have "more than 300 resources and jobs, respectively";
   - *global `cumulative`* (eqs. 16–18): the only one that "turned out to scale well", and the one used for everything
     afterwards.

3. **Redundant constraints, with a non-obvious interaction (Sect. 4.4, eqs. 19–25).** A relaxed cumulative using
   minimum mode durations (19), global resource-bound cumulatives (20–22), and `gcc_low_up` cardinality bounds on how
   many employees/workbenches/devices may be assigned in total (23–25).
   *Measured outcome* (Table 2, 30 instances, 30 min/instance): the best configuration overall was
   **`ps_startFirst_aff` with (1–10),(16–18),(20–25) → 30/30 feasible, 14 optimal, 22 best-known, 0.66 % average
   relative distance to best**. Crucially: every `priority_search` variant did best *with all redundant constraints
   except (19)*; (19) alone gave "no significant improvement" except under default search; and **(23–25) alone had
   *negative* effects for every search configuration but improved results in "almost all cases" once combined with
   (20–22)**.

4. **Search strategy matters more than anything else (Sect. 4.5, Table 2).** Four `priority_search` variants
   (`ps_startFirst_aff`, `ps_startFirst_ff`, `ps_modeFirst_aff`, `ps_modeFirst_ff`) versus Chuffed's default.
   Default search: 12–13/30 feasible, 8 optimal, **11.4–14.7 % avg rel. distance**. Any `priority_search`: 28–30/30
   feasible, 14 optimal, **0.66–3.32 %**. Branching *start-time-first with the smallest start time, then the
   duration-minimising mode* clearly beats *mode-first* (best start-first 0.66 % vs best mode-first 2.68 %). The 14
   optima are the same instances across all configurations — all have ≤ 20 projects.

5. **VLNS — the hybrid contribution (Sect. 5, Sect. 6.3–6.4).** Start from a CP-found feasible solution; compute a
   **lower bound per project** by solving each project in isolation with a 30 s cap, falling back to a heuristic bound
   (job count `s1` + minimum distinct employees `s3` + minimum longest-path job duration `s5`; 0 for `s2`, `s4`); then
   repeatedly **freeze all but *k* projects** (tightening their time windows, mode sets, resource availabilities and
   requirements to the incumbent), re-solve the reduced instance with a 30 s cap, and accept only non-worsening moves.
   `k` starts at 1, grows by 1 (or 2 with probability `jumpProb`) only when no eligible combination remains; tried
   combinations are remembered and not retried unless an overlapping job changed. **Search terminates early when the
   incumbent penalty equals the sum of project lower bounds** — an optimality certificate. Hot-starting
   (`hotStartProb = 0.8`, based on Demirović et al. 2018 solution-based phase saving) beat `hotStartProb = 0` decisively;
   `jumpProb = 0.35` was marginally best.
   *Measured outcome (Table 3, 2 h/instance, 5 seeds):* VLNS found feasible solutions in all runs, matched the
   **best known solution on 29 of 30 instances**, and **proved optimality for 16 instances including two with 60
   projects**; direct CP proved 15. On large instances VLNS is far ahead of direct CP — instance 25: SA 2701,
   **VLNS 2112**, Chuffed 3278, CP Optimizer 2551; instance 29: **VLNS 3233**, Chuffed 4539, CPO 3718. CP Optimizer
   proved optimality only for the 4 smallest instances but generally found better solutions than Chuffed where Chuffed
   could not close. CPLEX (same model, single-threaded) "performed very poorly".

6. **A real-world instance and an uncomfortable finding about manual plans (Sect. 6.4).** The `Lab` instance
   (74 projects, 297 jobs, 606 two-per-working-day timeslots ≈ one year, 22 employees, 17 workbenches, 1 equipment
   group, mean 1.25 modes/job) comes with the **manually created schedule actually used in the lab**, penalty 4074
   under uniform weights. That reference schedule **omits 90 required resource assignments (88 employee, 2 equipment)
   and therefore does not satisfy all constraints** — it is *infeasible*. VLNS's best solution was **within 5.97 % of
   the proven optimum**, and both CPO, VLNS and SA (4/5 runs) beat the manual plan.

7. **An instance generator whose instances are feasible by construction (Sect. 6.1).** A reference solution is created
   first and the project/job properties are derived from it, so "it is always guaranteed that each instance has a
   feasible solution". Two families: `LabStructure` (matched closely to the partner lab) and `General` (exercises the
   full feature set). 30 selected instances span 5–90 projects, 7–401 jobs, 88–782 timeslots. Modes are exactly three:
   single (1 employee), shift (2 employees, reduced duration), external (no employees). ~5 % of jobs are pre-fixed.
   Instances are public: `https://www.dbai.tuwien.ac.at/staff/fmischek/TLSP/`.

8. **Soft-constraint weight sensitivity (Sect. 6.5).** From uniform weights, each soft objective was raised to 10 000
   in turn. Minimising the number of *distinct employees* degraded all other objectives, "especially the project
   completion times" (serialisation), and worsened due-date violations and preferred-employee violations. For the other
   objectives the authors could not draw conclusions because **variance across the 10 runs was high** — the effect of
   prioritising one soft constraint "might also depend on the particular instance".

**What this is not.** Deterministic. No uncertainty, no probability distributions, no 3-point estimates, no risk
objective, no learning, no graph neural network, no self-supervised pretraining, no shift calendars. It is an exact +
hybrid metaheuristic scheduling paper.

---

## 2. Proposals

Line references: the paper's own sections/equations are cited because the source text has no stable line numbers; the
"where" field uses this project's component names (predictive / ssl / solver / evaluation / data).

### P1 — Replace Criticality-Index mode pruning with CP-SAT VLNS over project clusters, certified by lower bounds

- **Where:** solver (core), touches evaluation.
- **What to change.** Keep the *full, unpruned* mode set as the search space of record and stop using
  Criticality-Index-guided pruning as the mechanism that makes the model tractable. Instead adopt the paper's
  VLNS loop (§5, steps 1–6) translated to OR-Tools CP-SAT:
  1. get a feasible incumbent fast (relaxed model or greedy list scheduling) — the paper's step 1 uses Chuffed +
     `priority_search` with free search disabled and gets feasible schedules "within one minute, even for large
     instances";
  2. compute a per-project lower bound by solving each project alone under a 30 s cap, with the paper's heuristic
     fallback (`s1_terms + min distinct resources + min longest-path duration`, 0 for the due-date terms);
  3. select *k* **overlapping** projects, at least one of which has `current_penalty − LB > 0`; freeze everything else
     by tightening time windows to incumbent start/finish, restricting allowed modes to the incumbent mode, and fixing
     resource assignments; also *delete* frozen activities outside the merged time window of the selected projects
     (the paper notes this cuts compilation time);
  4. re-solve the reduced CP-SAT model with a 30 s cap and accept the move only if it does not increase the penalty;
     `AddHint` the incumbent with probability ~0.8 (the paper's `hotStartProb = 0.8`, best measured);
  5. raise *k* (by 2 with probability 0.35) only when no eligible combination of size *k* remains; keep a tabu list of
     tried project combinations, invalidated only when an overlapping activity changes;
  6. terminate early when incumbent penalty = Σ project lower bounds.
- **Expected effect.** Regret measured against *proven* optima becomes attainable on much larger instances, and the
  pruning-induced bias disappears. The paper's deltas are large and directional: VLNS matched the best known solution
  on 29/30 instances and proved optimality on 16 (including two 60-project instances) where direct CP managed 15;
  on individual large instances the gap to direct CP ran to 30 %+ (instance 25: 2112 vs 3278; instance 29: 3233 vs
  4539). For our setting, the comparable expectation is a materially denser and more accurate ε-constraint Pareto
  frontier at the same wall-clock budget, because unpromising mode combinations are excluded by *re-optimisation*
  rather than by a heuristic index.
- **Effort:** medium–high (freeze-by-tightening encoder + LB solver + move bookkeeping).
- **Risk:** medium. Freezing whole projects is natural for the paper because most constraints are per-project; our
  PSLIB instances are single-project-per-graph, so the neighbourhood must be **activity clusters** (e.g. connected
  components of the resource-interaction graph, or the critical path plus its resource competitors) instead of projects.
  Also CP-SAT's 30 s-capped sub-solve may prove optimality far less often than Chuffed does on TLSP-S.
- **Validation.** A/B against the current CI-pruned solver on the same 88 projects and the same ε schedule: report
  (a) hypervolume / spread of the cost–time–risk Pareto, (b) number of neighbourhoods closed to optimality,
  (c) time-to-first-feasible, (d) fraction of activities whose chosen mode differs from the CI-pruned solution (to show
  the pruning was discarding real options). Report results over ≥ 5 seeds, since the paper's own Table 3 uses 5 runs
  and reports averages precisely because single runs are noisy.

### P2 — Use the encoding and redundant-constraint set the paper measured, and drop the ones it measured as harmful

- **Where:** solver.
- **What to change.** Three concrete edits to the CP-SAT model:
  1. **Never** add time-indexed non-overuse variables per (activity, resource, timeslot). The paper's Sect. 4.2.1 is an
     explicit warning: cubic constraint count, model not compiling within the timeout even for the smallest instances.
     If any part of the current model enumerates (activity × resource × time) booleans, replace it with optional
     intervals plus `AddCumulative` / `AddNoOverlap`, i.e. the CP Optimizer formulation of eqs. 26–45 expressed in
     CP-SAT.
  2. Add the **global resource-bound cumulative constraints** — the paper's eqs. 20–22, `Σ pulse(a_j, r_j) ≤ |E|`,
     `≤ |B|`, `≤ Σ|G_g|` — as redundant constraints. These are permanent in the best configuration.
  3. Add the **cardinality bounds** (eqs. 23–25, `gcc_low_up` on assignment variables: total assigned employees between
     Σ min and Σ max mode requirements, workbench and device counts pinned to Σ requirements) **only together with**
     (20–22). The measured interaction is the point: (23–25) alone degraded every search configuration, but combined
     with (20–22) "improve the results in almost all cases including the overall best configuration".
     Skip the paper's eq. (19) relaxed-min-duration cumulative: it gave no significant improvement under any
     `priority_search` configuration.
- **Expected effect.** Higher proven-optimality coverage and lower time-to-first-feasible for the same model, with the
  measured ranking in Table 2 as the prior: 0.66 % vs 1.54 % avg rel. distance merely from
  redundant-constraint choice under a fixed search strategy. Low downside.
- **Effort:** low–medium (a few dozen lines of CP-SAT constraints; the removal of time-indexed booleans is the only
  invasive part).
- **Risk:** low. Watch only for the combinatorial interaction: adding cardinality bounds without the global cumulatives
  is measurably harmful, so they must ship as a pair behind one flag.
- **Validation.** Reproduce Table 2's protocol on our instances: a 2 × 4 grid of {with, without global cumulative} ×
  {cardinality alone, cardinality + global, global alone, none}, reported as #feasible / #optimal / #best /
  average relative distance to best, plus solver wall-clock. Then confirm the winning configuration does not degrade
  the ε-constraint frontier (same check as P1).

### P3 — Branch start-time-first and shortest-duration-mode-first; warm-start with hints; randomise only to escape

- **Where:** solver.
- **What to change.** Replace the default CP-SAT branching with a `priority_search`-inspired strategy
  (Sect. 4.5): branch over activities **in ascending order of their smallest feasible start time**, and for each,
  first fix the start time then the mode, choosing the **duration-minimising mode**; order resource assignments by
  *largest remaining domain* (`_aff`), which was the better of the two variants. Implement as CP-SAT fixed search /
  decision strategy on interval start variables and mode literals plus a full `AddHint` of the incumbent. When the VLNS
  move is *not* hot-started, randomise the resource-assignment order instead of the input order — the paper does exactly
  this "further enhances diversification" (step 4 of §5) — and keep hot-starting ~80 % of moves.
- **Expected effect.** This is the single largest measured lever in the paper: default search 12–13/30 feasible at
  11.4–14.7 % avg rel. distance versus `priority_search` at 28–30/30 feasible and 0.66–3.32 %. Even restricting to the
  best-vs-best comparison, start-first beats mode-first by roughly 4× (0.66 % vs 2.68 %). Expect the same qualitative
  jump on the multi-mode time–cost trade-off: more activities solved to proven optimal mode assignment within budget.
- **Effort:** medium (search annotations/decision strategy + hint plumbing are fiddly in CP-SAT, which has no exact
  `priority_search` equivalent — closest tools are fixed search with `SearchBranching`, `AddHint`, assumptions, and
  `DecisionStrategy` on the mode literals).
- **Risk:** low–medium. The paper shows the *ordering* (start-before-mode) is what matters, not the solver, so the
  transfer should hold; the residual risk is CP-SAT's propagator set behaving differently from Chuffed's LCG.
- **Validation.** 2 × 2 ablation {start-first, mode-first} × {`aff`, `ff`} on the 88 projects, together with
  {default, fixed-search}: report #proven-optimal mode assignments, avg relative distance to best, and the number of
  ε-constraint points found per 30 min. Re-run with 5 seeds and report standard deviation — the paper's §6.5 shows
  single-run readings of this system are not trustworthy.

### P4 — Make "proven unpruned optimum" mean something: regret against a sum-of-per-project lower-bound certificate

- **Where:** evaluation (and it feeds P1's stopping rule).
- **What to change.** Stop treating "proven unpruned optimum" as the universal regret denominator, because the paper
  shows that is only obtainable for small instances: direct CP proved optimality only on the 14 instances with ≤ 20
  projects, and CP Optimizer proved only the 4 smallest. Adopt the paper's two-tier evidence instead:
  (a) for each project (or each independent sub-graph of a PSLIB project) solve it in isolation with a hard 30 s cap —
  its optimum is a valid lower bound for the whole instance; (b) on timeout, use the heuristic bound `s1 + s3 + s5`
  (job count + minimum distinct resources + minimum longest-path duration) and 0 for the soft terms; (c) declare a
  solution **certified optimal** exactly when its penalty equals Σ project lower bounds, and terminate search there.
  Report regret in two clearly separated columns: *gap to Σ LB* (defined everywhere) and *gap to resolved optimum*
  (defined only on the closed subset), never mixed.
- **Expected effect.** A defensible optimality claim on large instances at negligible cost — the paper certified 16/30
  instances this way, including two with 60 projects, and used the certificate as the primary stopping criterion of
  VLNS. It also gives an honest denominator for the ε-constraint regret table, which currently depends on
  "proven unpruned optima" that may only exist for a favourable subset (and, if the current pipeline computes them under
  CI pruning, are not actually the unpruned optima).
- **Effort:** low–medium (a per-project solve plus bookkeeping; the LBs are cheap).
- **Risk:** low. Weak bounds simply mean "uncertified", not wrong numbers; the risk is presentation — the two regret
  columns must be kept visually distinct so a loose LB is not read as a tight optimum.
- **Validation.** On the subset of small projects where brute force / full CP-SAT closure is available, verify
  Σ LB ≤ true optimum always, and measure the LB tightness distribution. Report the certified-optimal fraction overall
  and state it explicitly next to every regret number. Complement with the paper's §6.5 protocol: raise each
  time/cost/risk weight to 10 000 in turn and report cross-objective degradation **with variance over ≥ 5 seeds**,
  acknowledging (as the authors do) that high variance can make single-objective prioritisation unreadable.

### P5 — Adopt a feasible-by-construction instance generator, and audit whether the DSLIB baseline plan is feasible at all

- **Where:** data (generator), evaluation (baseline audit).
- **What to change.** Two things:
  1. Port the paper's generator design (Sect. 6.1): **create a feasible reference solution first**, then derive each
     activity's release date, deadline, allowed modes and resource windows *from that solution*. This guarantees
     feasibility by construction and removes the "is this instance even solvable?" confound from solver benchmarking.
     Provide two variants — `PSLIB-matched` (reproducing DSLIB's empirical distributions of durations, 18 task features'
     categorical mixes, resource counts per activity, project sizes) and `General` (full feature coverage) — and use
     them to scale beyond 88 projects so that 10-fold graph-level leave-one-project-out CV has enough folds to report
     stable R², within-project Spearman and median absolute error.
  2. Audit DSLIB's own baseline. The paper's most uncomfortable finding is that the lab's **manually created, actually
     used** schedule omits 90 required resource assignments and is therefore infeasible, yet was still being scored
     (penalty 4074). Check whether PSLIB's planned schedule — the anchor that produces `duration_factor = 1.0` for 85 %
     of activities — satisfies its own resource, precedence and shift constraints. Report the count and type of violated
     assignments, exactly as the paper reports "88 employee and 2 equipment assignments" missing.
- **Expected effect.** (a) Statistically meaningful evaluation: 88 projects is a thin basis for 10-fold project-level CV,
  and synthetic instances with known optima give a ground-truth check that the solver's Paretos are real.
  (b) A concrete, citable argument for W1: if the planned schedule violates constraints, then `duration_factor ≈ 1.0`
  is an artefact of an unachievable anchor rather than a property of execution, which justifies replacing the planned
  duration with a schedule-derived feasible reference (i.e. an anchor of the kind the paper constructs). The paper's
  own comparison frame — "reference schedule penalty 4074, VLNS within 5.97 % of optimum" — is the template for
  reporting our improvement over the practitioner baseline.
- **Effort:** medium (generator + distribution matching + audit script); the audit alone is low effort and high value.
- **Risk:** low for the audit; medium for the generator, because "matching the distribution" is easy to do badly —
  the paper validates by matching durations/resource distributions of the real lab and by always embedding a solution.
  Synthetic instances must never be pooled with DSLIB numbers in the same table without a flag.
- **Validation.** Kolmogorov–Smirnov / chi-square comparison of generated vs DSLIB marginals for duration, mode count,
  resources per activity and project size; re-solve 20 generated instances whose optimum was planted and confirm the
  solver recovers it; for the audit, re-check every claimed violation by an independent constraint checker.

### P6 — Model resource qualifications as constraints on assignment variables (not as extra modes), and give each project a span variable

- **Where:** solver, and it is a prerequisite for doing P1 safely.
- **What to change.** Two model-design decisions taken directly from the paper:
  1. When the CI pruning is removed (P1), the mode space must not explode. The paper is emphatic that
     availability/qualification restrictions **must not** be modelled by generating an additional mode per feasible
     resource assignment — this is the MSPSP lesson from Bellenguez & Néron (2005) and it is "intractable due to the
     large number of modes that would have to be generated". Instead keep the six resource features as *constraints on
     assignment variables* (`a_ej = 1 → e ∈ E_j`, eq. 4; equipment from the allowed device set `G_gj`, eq. 6; exact
     requirement counts, eqs. 7–9) so mode count stays equal to the number of real crashing alternatives.
  2. Introduce a per-project **span interval** — CP Optimizer's `span(b_p, [a_j]_{j∈J_p})` (eq. 26), expressed in
     CP-SAT as a start/end pair constrained to the min start and max end of the project's activities — and make
     project duration a first-class objective term (`s5 = w5 · Σ_p (max end − min start)`) rather than a
     makespan-derived proxy. Note the paper deliberately minimises the time between the first start and last end of
     each project, "instead of the usual makespan minimization, which is counted from the fixed release date".
- **Expected effect.** Mode-domain size stays polynomial when the pruning heuristic is retired, which is what makes
  P1's larger search space affordable; and the time leg of the trade-off is expressed in exactly the unit our
  evaluation already uses (per-project duration via within-project Spearman and project-level CV), so the solver's
  reported time objective and the predictive half's per-project metrics finally refer to the same quantity. It also
  matches the linked-jobs idea (eq. 10) to PSLIB's shift/crew-sharing features if any exist.
- **Effort:** medium. **Risk:** low — it is a reformulation with no approximation, and the paper reports it scales
  (the whole experimental section runs on this formulation).
- **Validation.** Measure mode-domain and assignment-variable counts before/after removing CI pruning, with and without
  the constraint-based qualification model; verify equisatisfiability on ≥ 100 instances by checking that the constraint
  formulation's optimum equals a brute-force enumeration optimum on small cases; compare the span-based time objective
  against the makespan proxy on coverage of the ε-constraint frontier.

---

## 3. Coverage of the known weaknesses W1–W5

| Weakness | Addressed? | By which proposal, and how honestly |
|---|---|---|
| **W1** — `duration_factor` ≈ 1.0 for ~85 % of activities because DSLIB's dominant profiles are symmetric around the planned duration | **Partial / indirect** | P5(b) gives the *evidence and the fix path*, not the fix itself: the paper demonstrates that a real, manually produced, actually-used schedule was infeasible (90 missing assignments) and 5.97 % off optimum. If PSLIB's parent schedule is similarly infeasible, the planned duration is an unachievable anchor, and `duration_factor` should be re-anchored on a schedule-derived feasible reference. This changes the *label*, not the model. Nothing in the paper touches profile symmetry. |
| **W2** — HGT ≈ constant baseline on `duration_factor`; R² ≈ 0.02 on delay | **No** | The paper contains no learning component. P1–P4 and P6 improve the optimiser and the evaluation denominators; none of them can make the predictive model better at predicting durations. |
| **W3** — shift nodes carry almost no information (62/88 Mon–Fri 8h, empty holiday lists) | **No** | The paper's "shift mode" (2 employees, reduced duration) is a *crashing mode*, not a calendar entity. There is no treatment of shift calendars, working-time patterns or holidays. |
| **W4** — SSL ablation showed no benefit; one variant worse than from scratch | **No** | No self-supervised or transfer-learning content whatsoever. |
| **W5** — only ~13 % of activities have genuinely informative dispersion | **Partial / indirect** | P5(a) can produce feasible-by-construction instances with *planted* dispersion regimes, which gives a controlled benchmark for stratifying evaluation by dispersion informativeness and for testing whether any predictive gain is concentrated in the informative 13 %. The paper itself is deterministic and says nothing about dispersion. |

**Unaddressed in this paper and not claimed otherwise:** W2, W3, W4 entirely; W1 and W5 only through the data-side
proposals P5, and only as better evidence/benchmarks rather than as modelling fixes.

---

## 4. Verdict for THIS project: **MEDIUM**

**Why medium rather than high.** The paper is deterministic CP and hybrid metaheuristics for a *related but different*
problem (TLSP-S: heterogeneous qualified resources, linked jobs, multi-project, three modes, soft due dates). It offers
nothing at all for the predictive half — no uncertainty modelling, no probabilistic durations, no 3-point estimates, no
risk objective, no sequence model, no GNN, no self-supervision — so W2, W3 and W4 are untouched and the largest
weakness in the project (the predictive half performing near a constant baseline) remains exactly where it was.

**Why medium rather than low.** The transferable content is unusually concrete and empirically pre-tested, and it lands
precisely on the half of the system that *is* methodologically checkable — the CP-SAT optimiser and its evaluation:

- **P1 (VLNS with per-project lower bounds)** is a direct, quantified replacement for Criticality-Index pruning. It
  removes a heuristic that discards modes by index and substitutes re-optimisation over small frozen neighbourhoods
  (29/30 best-known, 16 proven optima, +30 % on large instances versus direct CP in the paper's own table).
- **P4** repairs the project's weakest methodological claim. "Regret measured against PROVEN unpruned optima" is only
  auditable on small instances in the paper's experience (14 of 30 for direct CP, 4 of 30 for CP Optimizer); the
  sum-of-lower-bounds certificate turns "proven" into a checkable predicate on every instance and forces the report to
  separate certified gaps from uncertified ones.
- **P2/P3/P6** are cheap, low-risk model edits backed by a published ablation table (0.66 % vs 11.4–14.7 % average
  relative distance attributable to search/redundant-constraint choice alone), and they come with an explicit warning
  against the time-indexed encoding that a multi-mode RCPSP CP-SAT model is very likely to have reached for.
- **P5** attacks the data bottleneck from the direction this project has not tried: the paper's generator guarantees
  feasibility by construction, and its real-world anecdote (an infeasible manual schedule being scored anyway) is a
  ready-made argument for re-anchoring the `duration_factor` label.

**What the paper CANNOT help with.**

1. **Any stochastic or risk-modelling content.** There is no distribution over durations, no scenario sampling, no
   chance constraints, no CVaR/risk measure, no PERT. Our `uncertainty_sigma` head and the risk leg of the
   time–cost–risk trade-off have no counterpart here; the three-point estimates remain entirely ours to model.
2. **The predictive half.** HGT, per-node-type projections, DAG residual branch, hurdle/decoder heads, LP-FT and the
   whole SSL phase (W2, W4) — the paper simply does not operate in this space. It cannot tell us why the HGT ties a
   constant baseline or why SSL hurt.
3. **Shift-calendar modelling (W3).** Cascading shift patterns, holiday lists and working-time calendars are absent;
   the paper's "shift" is a faster two-employee mode. Retiring the shift node type will not be informed by this work.
4. **Label degeneracy as such (W1).** The paper cannot explain or fix the 85 %-at-1.0 problem; it only supplies the
   precedent that practitioner reference schedules can be infeasible, which supports a re-anchoring decision we would
   still have to design, implement and validate ourselves.
5. **Uncertainty-aware optimality claims.** Certified optimality here is certified *only* for the deterministic model;
   it says nothing about optimality under a stochastic objective, so any stochastic regret figure still needs its own
   argument (e.g. sample-average approximation with a stated sample size, or an out-of-sample re-evaluation protocol).
6. **Deep-learning-era baselines.** No comparison against any learned or data-driven scheduler exists; the baselines
   are SA, Chuffed, CP Optimizer and CPLEX. That means the paper is a source of *solver and evaluation technique*, not
   of evidence about where learning beats search.

**Bottom line.** Take P1, P3, P4 and P5(b) essentially as specified — they are low-to-medium effort, low risk, and each
is backed by a number in the paper's own tables. Treat P2 and P6 as hygiene that must accompany P1 (the encoding
warning and the "do not expand modes for resource qualifications" rule are the conditions under which P1's larger search
space stays tractable). Expect no movement on W2, W3 or W4 from any of it.
