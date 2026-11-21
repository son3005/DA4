# Review: Ruhlusaraç & Çalışkan (2020), "A Mathematical Model for Dynamic Project Scheduling Problem and Reactive Scheduling Implementation"

*Business & Management Studies: An International Journal*, Vol. 8, Issue 4, pp. 83–97. DOI 10.15295/bmij.v8i4.1708.
Read from `C:\Users\ADMIN\AppData\Local\Temp\papers_txt\A_Mathematical_Model_for_Dynamic_Project.txt` (643 lines, complete).

---

## 1. Theme — what the paper actually contributes

A small, purely deterministic, single-mode **predictive–reactive RCPSP** study. Two MILP models plus a 6-activity worked example solved in GAMS:

1. **Baseline static RCPSP MILP** (p. 89, eqs. 1–5, attributed to Pritsker 1968): time-indexed binary variable `X_jt = 1` iff activity `j` *completes* at period `t`. Objective `min Σ_t t·X_Jt` (eq. 1) minimises the completion time of the last activity; eq. 2 schedules each activity exactly once; eq. 3 enforces precedence `Σ_t t·X_at ≤ Σ_t t·X_bt − p_b`; eq. 4 enforces per-period resource capacity `Σ_j Σ_{h=t}^{t+p_j−1} q_jr X_jh ≤ Q_r`; eq. 5 is binary.
2. **Dynamic/reactive DRCPSP MILP** (p. 90–91, eqs. 1–5 with starred data `p*_j, q*_jr, Q*_r, X*_jt, T*`). The *only* structural change is the objective: `min | Σ_t t·X_Jt − Σ_t t·X*_Jt |` — the absolute difference between the baseline makespan and the reactive makespan. Precedence, assignment and capacity constraints are re-imposed on the reactive horizon. There is no multi-mode, no crashing, no cost dimension, no stochastic duration, no recourse policy per se: the "dynamics" enter purely as **edited availability data** at re-solve time (`p*`, `q*`, `Q*`).

**Reported numbers (all p. 92–95):**

| Case | Disruption | Baseline vs reactive makespan | Objective (abs. deviation) | Activity completion times |
|---|---|---|---|---|
| Sample | none | **68 min** | – | 11, 38, 23, 63, 53, 68 |
| Scenario 1 | one cutting machine breaks at t=11, back at t=30 | **87 min** | **19** | 11, 45, 57, 67, 82, 87 |
| Scenario 2 | one worker sick at t=26, treated at t=40 | **82 min** | **14** | 11, 26, 52, 77, 67, 82 |
| Scenario 3 | unplanned power cut at t=23, restored t=40 | **85 min** | **17** | 11, 55, 23, 65, 80, 85 |

Instance size: **6 activities, 2 resource types (2 workers, 1 cutting machine)** (p. 89, Figure 1 with `(p_j, q_j1, q_j2)` labels; durations 10/15/12/10/15/5). Baseline Gantt is fully serial — "activities are carried out one after the other, but there are no activities executed in parallel" (p. 92).

**Conceptual content that is citable and reusable:**
- The **four-way taxonomy of dynamic scheduling** quoted from Leusin et al. (2018: 5) — completely reactive, **predictive-reactive**, predictive-reactive robust, robust proactive (p. 84). The paper situates itself as predictive-reactive.
- Two policy questions, both under-specified in the paper but named: **when to revise** (periodic / event-based / mixed) and **how to react** (do nothing, schedule repair, reschedule), citing Sabuncuoglu & Bayiz (2000) (p. 85).
- A disruption typology instantiated as three concrete events: **machine breakdown, worker sickness, electricity power cut** (pp. 91–92).
- Prior-work thread on **schedule stability as an objective**: Van de Vonder, Ballestín, Demeulemeester & Herroelen (2007) "aimed to minimize the deviations between the baseline schedule and the actual schedule" (p. 86); Van de Vonder et al. (2007, J. Scheduling) "classification of predictive-reactive project scheduling procedures" (p. 97); buffer insertion heuristics (Van de Vonder et al. 2008, p. 86).
- Honest limitation, stated by the authors: test on "larger real-life problems or test problems" is future work (p. 95).

**Quality caveats to keep in mind when citing it:** the "mathematical model" is a time-indexed RCPSP that is standard since Pritsker (1968); the reactive contribution is one absolute-deviation objective; the experimental section is a single 6-activity instance with three hand-picked scenarios, no repeats, no baselines compared, no robustness or stability statistics, and no computational-time reporting. It is a *modelling template*, not evidence.

---

## 2. Concrete proposals for our STOCHASTIC MULTI-MODE RCPSP (DSLIB/PSLIB) system

### P1. Give shift nodes a real job: availability calendars carrying disruption windows
- **What to change.** Stop treating the `shift` node type as a static Mon–Fri 8h attribute. Re-encode each project's shift entity as an **availability calendar** = working-hours mask + holiday list + a set of **disruption windows** `(resource_or_global, t_start, t_end)` exactly of the paper's three kinds: machine breakdown (one `resource` node unavailable over `[11,30]`), worker sickness (capacity of a worker-typed `resource` node reduced to 0 over `[26,40]`), power cut (a *global/shift-level* unavailability over `[23,40]`). Add edges `(shift, blocks, resource)` and let a masked/`NaN` fill (not zero) mark unavailable periods. Correspondingly add the paper's starred parameters as explicit tensors: availability-adjusted duration `p*_j`, adjusted resource requirement `q*_jr`, adjusted capacity `Q*_r`.
- **Where.** data + predictive (node/edge schema) + solver (feeds availability constraints).
- **Expected effect.** Shift nodes currently carry ~zero information (62/88 projects identical, mostly empty holiday lists), which is why the ablation shows no gain. Under the calendar encoding the shift/resource nodes carry the *only* signal that changes between baseline and reactive states, so the ablation should flip from null to non-null — and, more importantly, the graph becomes able to represent the thing the solver actually optimises against. Even if the HGT itself stays ≈constant (likely, given W2), the schema change is a prerequisite for P2/P3 and for a defensible "shift ablation" result.
- **Effort.** Medium (schema + loader + feature standardisation must be re-done fold-isolated).
- **Risk.** Medium: disrupted calendars are *synthetic*; if we label them as real, the ablation gain would be self-fulfilling. Must be reported as a scenario-conditioned input, never as observed data.
- **Validation.** Re-run the shift-ablation under (a) real calendars only and (b) real + injected disruption windows, on the same 10 leave-one-project-out folds. Success = the shift/resource branch becomes predictive of *reactive* makespan deviation while remaining non-predictive of `duration_factor` (a clean dissociation). Also verify the schema reproduces the paper's sample by hand: 6 activities, 2 workers, 1 machine, disruption windows as in Scenarios 1–3.

### P2. Add a reactive re-solve layer with freeze/commitment constraints and a schedule-deviation term
- **What to change.** Extend the CP-SAT model from a one-shot Pareto snapshot into the paper's predictive-reactive loop. For a disruption at time `t_d` with repair horizon, freeze the *started/completed* portion (activities with `start < t_d` keep their start; those in progress keep their resource assignment), restrict the horizon to `T*` = reactive horizon, and re-solve with the updated `p*`, `q*`, `Q*`. Replace/enrich the pure-makespan objective with the paper's absolute-deviation objective, generalised from `|C_max(baseline) − C_max(reactive)|` (their eq. 1, p. 90) to a weighted sum over activity start deviations, `min (makespan) + λ·Σ_j |s*_j − s_j|`, i.e. the Van de Vonder-style stability objective the paper cites but does not implement. `λ` becomes a **fourth epsilon-constraint axis**: Pareto surface over (time, cost, risk, instability).
- **Where.** solver (primary) + evaluation.
- **Expected effect.** We gain the missing half of our own claim to be a "time-cost-risk trade-off" under *stochastic multi-mode* conditions: up to now the solver decides a static schedule, with no mechanism that reacts when the pessimistic branch materialises. Concretely, the paper's own numbers give the reference amplification to beat — a 19-, 14- and 17-period disruption produces +19/+14/+17 makespan (68 → 87/82/85, i.e. **+21% to +28%**), and their reactive schedule still absorbs the disruption *without* exceeding the disruption length by more than ~0–5 periods. If our reactive layer cannot beat a no-reschedule policy by less than that, we have a real, publishable negative result.
- **Effort.** Medium–High (loop + freeze constraints + a `λ` sweep; CP-SAT supports all of this natively).
- **Risk.** Medium. Freezing too aggressively makes the model infeasible under tight capacity; need a feasibility fallback (relax freeze on the earliest unstarted activity). Proven-optimum regret bookkeeping must be kept per-scenario, or the "regret vs proven unpruned optima" claim gets diluted.
- **Validation.** On the 88 projects: compare (i) static baseline, (ii) full reschedule (no freeze), (iii) frozen re-solve, under a matched disruption stream. Report makespan, deviation objective, and #activities whose start moved (churn). Statistical test = paired Wilcoxon across projects on per-scenario regret. Unit-level anchor: reproduce the paper's four rows (68 / 87 obj 19 / 82 obj 14 / 85 obj 17) in our own solver on their 6-activity instance as a regression test.

### P3. Build a disruption-scenario generator and make it part of the evaluation protocol
- **What to change.** Instantiate the paper's triad as a parameterised, seeded generator over our graph: machine/equipment breakdown = a `resource` node unavailable for `d ~ f(project)`, worker sickness = capacity loss on a resource, power cut / shutdown = a *global* unavailability (mapped onto the shift calendar of P1). Sample onset times and durations from DSLIB's Risk Analysis sheet where a matching resource exists, otherwise from a documented prior. Evaluate every model under a **fixed** disruption stream so that predictive comparisons are fair.
- **Where.** data + evaluation.
- **Expected effect.** Turns the current evaluation (skill score, R², tolerance-band accuracy, within-project Spearman, MedAE — all *static* snapshot metrics) into a **cost-of-uncertainty** profile: regret of ignoring the disruption vs regret of re-solving vs proven optimum, per project and per scenario family. Gives us a second headline table that is robust to the `duration_factor` degeneracy (see P5).
- **Effort.** Low–Medium (a generator plus a scoring script; the optima machinery already exists).
- **Risk.** Low technically; Medium scientifically — synthetic disruptions must be reported as a *stress test*, not as empirical ground truth, or reviewers will read it as fabricated data.
- **Validation.** Sanity: injecter must reproduce the paper's three scenarios on their instance (breakdown [11,30] → 87; sickness [26,40] → 82; power cut [23,40] → 85). Then check monotonicity: regret must be non-decreasing in disruption duration, and zero-length disruptions must reproduce the frozen baseline exactly.

### P4. Use the predicted dispersion to *trigger* rescheduling (event-based vs periodic vs mixed)
- **What to change.** The `uncertainty_sigma` head currently only produces a number. Wire it into a decision rule: with `σ̂_j` and the hurdle probability of delay `P̂(delay_j > 0)`, define a trigger `Σ_{j ∈ critical frontier} σ̂_j · w_j > θ` (or `max σ̂_j > θ`) that fires the P2 re-solve. Compare against the paper's named alternatives (p. 85): periodic (every `k` periods), event-based (trigger only), mixed, and do-nothing/repair.
- **Where.** predictive + solver + evaluation.
- **Expected effect.** This is the mechanism that could make the `uncertainty_sigma` head earn its place: — a head that is currently weakly supervised and, per W5, informative for only ~13% of activities gets a *decision-relevant* role. Even if the head remains weak, the comparison of trigger policies is a clean result; if it is strong, we show that σ̂-guided triggering beats periodic rescheduling on a regret-vs-#re-solves curve.
- **Effort.** Low (a threshold rule and a sweep over `θ`, `k`).
- **Risk.** Low–Medium. With only ~13% informative dispersion, a σ̂-trigger may degenerate to a constant, indistinguishable from a periodic policy; pre-register the comparison so a null result is still reportable, and include a random-trigger control.
- **Validation.** Regret-vs-re-solve-count curves for periodic / event / mixed / random / oracle (true simulated delay), over the 10 folds; a σ̂ trigger is declared useful only if it Pareto-dominates the random trigger at matched re-solve budget.

### P5. Report schedule-stability / deviation metrics as first-class results, not accuracy on `duration_factor`
- **What to change.** Add to the evaluation suite: `ΔC_max = |C_max(baseline) − C_max(reactive)|` (the paper's exact objective, eq. 1 p. 90), `Σ_j |s*_j − s_j|`, and activity churn count. Demote "accuracy within 10% on `duration_factor`" from headline metric to an appendix diagnostic, since W1 shows it is largely label-determined (68% 'standard – symmetric' + 16% 'standard – no risk' ⇒ 85% of activities have `E[duration_factor] = 1.0` exactly).
- **Where.** evaluation.
- **Expected effect.** Stops the paper from being judged on a target that is ~pre-determined, and re-centres the contribution on the schedule-level consequences of prediction error, where skill can actually be demonstrated. Directly reduces the damage of W1 without needing better predictions.
- **Effort.** Low.
- **Risk.** Low. Main risk is reviewer pushback that we removed a metric; mitigate by keeping it in the appendix with the degeneracy statistic printed alongside.
- **Validation.** Show that the new metrics are *not* degenerate: report their distributions, their baseline-vs-model spread, and their within-project rank correlation. If they too are dominated by one DSLIB profile, report that and fall back to per-profile stratification.

### P6. Scale-honest optimality accounting, anchored by the paper's tiny instance
- **What to change.** The paper solves 6 activities with 2 resources to proven optimality in GAMS; our problem has 4,732 activities and multi-mode alternatives. Formalise the existing "regret vs proven unpruned optima" claim: report the **fraction of instances for which optimality was actually proven**, the CP-SAT optimality gap bound where it was not, and restrict proven-regret statements to the proven subset. Keep an exact-solve path for small sub-instances (6–15 activities) as an oracle.
- **Where.** solver + evaluation.
- **Expected effect.** Prevents the strongest-sounding claim in the optimisation half from being diluted or (worse) wrong on large projects, and gives a clean bridge to the paper's regime: our small-instance oracle is exactly their setting, so we can state "our solver matches the exact MILP optimum on the 6-activity instance at every scenario".
- **Effort.** Low.
- **Risk.** Low.
- **Validation.** Cross-check the CP-SAT solver against GAMS-style MILP enumeration on ≤10-activity sub-graphs, including the paper's instance and its three scenarios (target values 68 / 87 / 82 / 85).

---

## 3. Coverage of the known weaknesses

| Weakness | Addressed? | How / why not |
|---|---|---|
| **W1** — `duration_factor` degenerate, 85% exactly 1.0 | **Partially** (P5, and P2/P3 indirectly) | Nothing in the paper creates dispersion or un-degenerates the label. But its deviation/makespan objective is a reason to *stop headlining* the degenerate target and to report schedule-level metrics instead. That is a framing/measurement fix, not a fix to the degeneracy. |
| **W2** — HGT ≈ constant baseline on `duration_factor` (R² ≈ 0.02) | **No** | The paper contains no learning component, no graph representation, no feature engineering, no comparison to any baseline. It cannot tell us why the HGT is weak or how to make it stronger. |
| **W3** — shift nodes nearly uninformative (62/88 Mon–Fri 8h, empty holidays; ablation null) | **Yes — this is the paper's strongest lever** (P1) | The paper's entire notion of "dynamic" is *availability data being edited* (machine down, worker sick, power out). That is exactly what a shift/resource calendar node is for. Re-scoping shift nodes from a static work-week attribute to a disruption-bearing availability calendar gives the entity a non-trivial role and a falsifiable ablation. |
| **W4** — SSL ablation showed no benefit (one variant worse than from scratch) | **No** | The paper has no self-supervision, no masking, no pre-training; its solution method is exact MILP enumeration on 6 activities. Zero transferable signal here. |
| **W5** — only ~13% of activities carry informative dispersion | **Partially** (P3, P4) | The paper cannot create informative dispersion. It can make the *existing* dispersion matter more: σ̂ drives a rescheduling trigger (P4) instead of being a reported number, and scenario-based evaluation (P3) concentrates scoring on the activities whose uncertainty actually propagates to makespan — which, by construction, is the critical frontier rather than the flat 87%. |

---

## 4. Verdict for this project: **MEDIUM**

**Honest reason.** This paper is a modelling template of narrow but genuine fit, and it is weak as evidence.

*What it genuinely gives us.* (i) A one-line, citable formalisation of the objective our evaluation is missing — the absolute baseline-vs-reactive deviation; (ii) a named taxonomy (predictive-reactive, complete-reactive, robust-proactive; when-to-revise = periodic/event/mixed; how-to-react = nothing/repair/reschedule) that lets us position the CP-SAT half as predictive-reactive rather than as a static Pareto snapshot; (iii) a disruption triad — machine breakdown, worker sickness, power cut — that is precisely an *availability-calendar edit*, which is the only concrete idea in this review that can turn W3 from a negative ablation into a positive schema change (P1); (iv) concrete reference numbers (68 → 87 / 82 / 85; objective 19 / 14 / 17) that double as a regression test for our solver. All of that lands in the **solver / evaluation / data** half, at low-to-medium effort.

*What it cannot do.* It has no learning content whatsoever, so it is silent on W2 (HGT near-constant) and W4 (no SSL benefit) — the two weaknesses that most threaten the predictive half's contribution. It is single-mode, so it cannot inform our multi-mode crashing modes or our criticality-index pruning. It is deterministic: uncertainty appears only as a scenario label, never as a distribution, so it cannot support the stochastic side of the problem and offers no calibration or probabilistic-forecast machinery. It cannot manufacture informative dispersion (W5) or un-degenerate the `duration_factor` label (W1). Its empirical base is one 6-activity instance with three hand-picked scenarios, no repeated runs, no baselines and no runtimes — treat every number as an illustration, cite it as such, and do not build a claim on its experimental section.

*Net.* Adopt the reactive/re-scheduling framing, the deviation objective, and — most importantly — the availability-calendar reinterpretation of shift nodes. Do not expect anything for the predictor. If the project's headline claim is predictive skill, this paper moves the needle only a little; if the headline can be "jointly predictive-and-reactive under a schedule-stability objective", this paper supplies a citable backbone and a validation anchor at modest cost.
