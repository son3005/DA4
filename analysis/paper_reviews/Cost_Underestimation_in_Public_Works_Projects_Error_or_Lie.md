# Cost Underestimation in Public Works Projects: Error or Lie?
**Flyvbjerg, Holm & Buhl (2002), *JAPA* 68(3), 279–295** — review for the Stochastic Multi-Mode RCPSP
time–cost–risk project (HGT predictor + CP-SAT optimiser, DSLIB/PSLIB, 88 projects / 4,732 activities).

---

## 1. Theme: what this paper actually contributes

This is **not** a forecasting-methods paper. It is a large-sample empirical and political-economy study of
*why* project cost/duration estimates are wrong, and its contribution is a body of **distributional facts
about estimation error** that is directly reusable as prior structure for our target construction,
feature design, and evaluation protocol.

**Sample and scale.** 258 transportation infrastructure projects worth ≈ **$90 bn (1995 prices)**, in
**20 countries on 5 continents**, completed **1927–1998**, individual construction costs from **$1.5 m to
$8.5 bn**. Four years of data collection; 343 projects with cost-development data were reduced to 258 by
rejecting 85 for data quality (27 unverifiable cost definitions, 12 pre-1915 with no deflators, 46 whose
"actuals" were not final). 37 projects were primary data collected by the authors in Denmark, France,
Germany, Sweden, and the U.K.

**The core measured facts (all directly citable):**

| Finding | Number | Test |
|---|---|---|
| Actual > estimated | **86 %** of projects (14 % lower-or-equal) | binomial, p < 0.001 |
| Mean cost escalation, all projects | **+27.6 %** (sd 38.7), N=258 | p < 0.001 |
| Rail | **+44.7 %** (sd 38.4), N=58 | p < 0.001 |
| Fixed links (bridges/tunnels) | **+33.8 %** (sd 62.4), N=33 | p = 0.004 |
| Roads | **+20.4 %** (sd 29.9), N=167 | p < 0.001 |
| Under- vs over-estimation *magnitude* asymmetry | rejected as equal | Mann-Whitney, p < 0.001 |
| Project type effect on escalation | significant | F-test, p < 0.001 |
| Geography effect | significant; Europe 25.7 %, N. America 23.6 %, other areas **64.6 %** | p < 0.001 |
| Trend over 70 years | **none** (year of decision p = 0.22, n=111; year of completion p = 0.28, n=246) | F-test |

**Four explanations tested, three rejected.** *Technical* explanations (bad methods, bad data, honest
mistakes, unpredictable futures) are rejected because the error distribution has a **non-zero mean**
and shows **no improvement over 70 years** despite decades of investment in methods. *Psychological*
("appraisal optimism") is rejected for the same reason: a profession that could not learn across seven
decades is not credible, and "'optimism' calculated on the basis of incentives is not optimism … it is
deliberate deception." *Economic* and *political* explanations (strategic misrepresentation — "lying" to
get projects started, as documented by Wachs 1986/1989/1990, and Kain 1990 on Dallas) are the ones the
data support. The authors are careful: they do **not** prove intent; they establish the *pattern* at
population scale and show it is statistically compatible with the small-sample deception literature.

**Two ideas that matter most for an ML system:**

1. **EGAP ("Everything Goes According to Plan").** The World Bank (1994, pp. ii, 22) coined this for cost
   estimation that "simply disregards the risk of cost escalation resulting from delays, accidents,
   project changes, etc." The Eurotunnel prospectus is the worked example: a single **10 % allowance for
   unforeseen circumstances**, communicated to 200 banks and retail investors as if it were the mean of
   outcomes, when real costs came in at **2× forecast**. Salami tactics — introducing scope and risk "one
   slice at a time" to keep the headline number low — are the operational mechanism.
2. **Errors are *class-conditional*, not just biased.** Escalation mean **and** dispersion differ sharply
   by project type (sd 62.4 for fixed links vs 29.9 for roads, a >2× spread), and the authors state
   explicitly that the significant type differences mean *"pooling the three types of projects in
   statistical analyses … is strictly not appropriate."* Geography matters too, but **only** through the
   "other geographical areas" bucket (64.6 %); Europe vs North America differences are non-significant
   (fixed links p = 0.414; rail p = 0.510; roads p = 0.184).

**Honest caveat the authors themselves raise (Appendix).** The sample is a *convenience* sample selected
on data availability, and the authors argue the resulting bias is **conservative** — i.e. the true
population escalation is *higher* than measured — supporting this with the Swedish Auditor General
subsample where data misrepresentation was not an issue and escalation was **significantly higher** than
for all road projects (Holm 1999, pp. 11–15). They also note residual non-normality with **larger upper
tails**, and that log transforms "do not improve this significantly."

**Policy instruments proposed:** (1) increased transparency, (2) performance specifications, (3) explicit
regulatory regimes, (4) involvement of private risk capital — plus financial/professional/criminal
penalties for "consistent or foreseeable estimation errors."

---

## 2. Why this bites on our system

DSLIB's three-point estimates live in a sheet literally named **"Risk Analysis"**, authored by the same
project teams whose estimates the paper is about. Our labels are therefore **not ground truth about
reality; they are ground truth about what was written on the form.** The paper supplies three things we
currently lack: a **directional prior** (errors are one-sided), a **class structure** over which the prior
and its variance are strongly heterogeneous, and an **evaluation discipline** (never pool classes; never
benchmark against a naive constant when a reference-class base rate exists).

---

## 3. Concrete proposals

### P1 — Replace DSLIB's symmetric risk range with a reference-class-corrected, right-skewed range
**Where:** `data` (feeds `predictive`).
**What to change.** Stop treating `(optimistic, most-probable, pessimistic)` as an unbiased encoding of
activity duration risk. Add a **reference-class correction layer** in the data pipeline:
(a) define a reference class per activity from existing project metadata — infrastructure type (the DSLIB
analogue of rail / fixed link / road), era/decade, size band, and estimator profile;
(b) compute, **from training folds only**, the empirical distribution of that class's realised escalation
against the planned value — a mean shift and a skew;
(c) transform the triple: uplift the most-probable by the class shift, and *re-shape* the range to be
asymmetric with a longer right tail, so that `E[duration_factor] > 1` for classes with positive bias
instead of collapsing to exactly 1.0.
**Why, specifically.** The paper's central empirical result is that this bias is **86 % one-sided and
+27.6 % in magnitude, and has not shrunk in 70 years** — so a symmetric range centred on the plan is, in
the paper's own vocabulary, an instance of the EGAP principle (the Eurotunnel 10 % allowance is the
canonical case). Our W1 finding that 68 % of activities sit on a "standard – symmetric" profile is
therefore an *artefact of the estimation regime*, not evidence that duration risk is symmetric.
**Expected effect.** Breaks the 85 % degenerate mass at `E[dfac] = 1.0`; `duration_factor` acquires real
class-conditional variance to predict and the within-10 % accuracy metric stops being pre-determined.
Directly gives the solver non-degenerate mode-duration risk to trade off.
**Effort:** medium. **Risk:** medium — the correction must be estimated **strictly inside the training
folds** of the leave-one-project-out CV or it is target leakage; and the class-conditional shifts must be
reported as *estimated*, not asserted, since DSLIB's class labels are weaker than the paper's.
**Validation.** (i) Report the distribution of `E[duration_factor]` before/after (target: mass at exactly
1.0 falls well below 85 %); (ii) compare against a *null* variant that shuffles class labels — if the
class-conditional shift does not beat the shuffled shift, the DSLIB class axis carries no information and
P1 must be abandoned; (iii) fold-isolated only, verified by re-running with reversed fold order.

### P2 — Reference-class forecasting (RCF) as the primary baseline, not "constant"
**Where:** `evaluation`.
**What to change.** Add a **reference-class baseline** to the skill-score suite: for each held-out project,
predict the base rate of its class (type × era × size band), computed only from the other folds. Report
skill score against **RCF** in addition to the constant/PERT baselines, and report per-class skill.
**Why.** The paper's own method-design logic is exactly this: it argues that although *which* geological
or safety problem will hit a given project is unpredictable, "it is possible to predict the risk, based on
experience from other projects" — and that this risk "can and should be accounted for in forecasts of
costs, but typically is not." RCF is the minimal implementation of that claim and is a far tougher
baseline than a global constant. Given W2 (HGT R² ≈ 0.02 on delay, ≈ constant baseline), an honest
yardstick is the single highest-value change available, and it may reveal that *class base rates alone*
beat the graph model.
**Expected effect.** Converts "beats a constant" into a defensible scientific claim or an honest negative
result; likely raises the reported difficulty bar substantially and reframes the paper's contribution as
"does per-activity graph structure add anything over an outside view?"
**Effort:** low. **Risk:** low (pure measurement, no model change).
**Validation.** Report the RCF baseline's own R², skill, and within-project Spearman on all 88 held-out
projects; check that the HGT's advantage over RCF is stable across the 10 folds and not driven by one
class.

### P3 — Class-conditional, right-skewed distributional heads instead of a single z-scored target
**Where:** `predictive`.
**What to change.** Replace/augment the current cascading heads (linear head on z-scored `duration_factor`,
hurdle `expected_delay`, single `uncertainty_sigma`) with:
(a) a **class-conditional base rate** as an explicit additive component (empirical-Bayes style: predicted
value = class base rate + learned residual), so the network only has to learn *deviations*;
(b) a **quantile head** (pinball loss on P50/P75/P90) or a lognormal/exponential-tail parameterisation for
`expected_delay` and the duration factor, rather than a symmetric Squared/Smooth-L1 objective.
**Why.** The paper documents both a **non-zero mean** and **larger upper tails** with log transforms not
helping, and class-conditional **sd of 62.4 vs 29.9**. A single shared `uncertainty_sigma` linear head
cannot represent a 2× between-class dispersion spread, and a symmetric loss cannot represent one-sided
error. Also: the current architecture has **no project node**, so the only global context is mean/max
pooling over task embeddings — which cannot carry a clean categorical class prior.
**Expected effect.** Makes the dispersion target non-degenerate (attacks W5) and lets the risk output
actually condition on the dimension the paper proves dominates; quantile losses give a fair, comparable
metric (pinball vs. the marginal) on which a constant predictor is *not* automatically competitive.
**Effort:** medium. **Risk:** medium — class-conditional residual learning can degenerate into "class
base rate only"; keep the class base rate as an interpretable, separately-reported component so the
learned residual's marginal value is measurable.
**Validation.** Ablation: (i) base-rate-only; (ii) +residual head; (iii) +quantile head. Report pinball
loss at P50/P75/P90 and **calibration** (empirical coverage of the predicted 50/75/90 % intervals on
held-out projects) — coverage is the metric the paper's sd-by-class table predicts will fail for a single
shared sigma.

### P4 — Add a `project` node type + class-conditional heads to the HGT
**Where:** `predictive`.
**What to change.** Extend the heterogeneous graph from 3 node types to 4 by adding a single
**`project` node** per graph, with new edge types `(project, has_task, task)` and
`(task, rev_has_task, project)`, and wire it into the hybrid readout so the global context is *both*
pooled task statistics *and* an explicit project embedding. Make the final heads class-conditional (a
small per-class output layer or FiLM-style conditioning of the fusion MLP on the project embedding).
**Why.** Two citable reasons. First, the paper's F-test (p < 0.001) and the authors' own statement that
pooling types "is strictly not appropriate" mean a model that shares one head across all 88 projects is
mixing populations the paper proves are non-exchangeable. Second, project-level class (era, geography,
type, size) is a *graph-global* covariate that the current mean/max readout can only represent
implicitly; the project node is the natural, low-parameter place to put it. The paper's geography result
also warns that only coarse buckets (the "other areas" 64.6 % group) carry signal — so a **coarse**
class encoding is the right granularity, and a fine-grained geography embedding is likely to be noise.
**Expected effect.** Gives the class prior and the class-conditional dispersion (sd 62.4 vs 29.9) somewhere
to live; plausibly the only structural change that could move the model off the constant baseline (W2),
because it lets the model learn *per-class base rates plus within-class residuals* rather than one global
function.
**Effort:** medium-high. **Risk:** medium — with 88 projects, adding a project node can simply memorise
the training projects; must be paired with leave-one-project-out CV (which we already have) and an
ablation against the class-base-rate-only alternative (P3a).
**Validation.** Ablate: no project node vs project node vs project node + class-conditional heads, and
report the delta of per-class skill over the RCF baseline from P2. If the project node does not beat RCF,
the class prior is already fully captured by the base rate and P4 should be dropped.

### P5 — Class-stratified CV + selection-bias sensitivity, reported explicitly
**Where:** `evaluation` (+ `data`).
**What to change.** (a) Report every metric **per class** (type × era), not only pooled, and run the
10-fold LOOCV with class-stratified reporting so no fold mixes populations. (b) Run the whole pipeline
**twice** — once on all 88 projects, once on a "high-audit-quality" subset (projects whose Risk Analysis
sheet is complete and internally consistent, mirroring the paper's rejection of 27 unverifiable + 46
non-final-actual projects) — and report the **delta**. (c) State the expected direction of the residual
bias explicitly, using the paper's conservative-bias argument.
**Why.** The paper's Appendix is a 4-page masterclass in exactly this: 343 → 258 with itemised rejection
reasons, an explicit representativeness critique, and a *directional* claim validated against the
Swedish Auditor General subsample (where escalation was **significantly higher**). Our dataset has the
same structure — availability-driven inclusion — and we currently report only pooled LOOCV numbers.
**Expected effect.** Turns "we have 88 projects" from a stated limitation into a quantified error bar;
if the audit-quality delta is large, it changes how the headline skill numbers should be read (and may
explain part of the near-baseline performance in W2 as label noise rather than model failure).
**Effort:** low. **Risk:** low.
**Validation.** The delta itself is the validation; additionally check whether the high-audit subset has
systematically *different* class composition (if so, the two effects are confounded and must be reported
as such — precisely the "partial and complete confounding" the paper warns about).

### P6 — De-biased optima: an optimism reserve and a dual Pareto frontier in CP-SAT
**Where:** `solver`.
**What to change.** Currently regret is measured against **proven unpruned optima** computed from the
(possibly EGAP-biased) mode durations. Add a second, reference-class-adjusted problem instance: mode
durations uplifted by the P1 class correction, with the deadline treated as a **chance constraint at a
target service level** (e.g. schedule feasible at the P90 of the reference-class duration distribution)
rather than a hard constraint on point estimates. Then report **two Pareto frontiers** (naive vs
de-biased) and regret against **both**, plus the optimizer's *regret under misspecification* — how much
worse the naive-optimal schedule performs when evaluated on the de-biased instance.
**Why.** This is the paper's EGAP principle applied as an optimisation practice: the World Bank's
criticism is that estimation "simply disregards the risk of cost escalation resulting from delays,
accidents, project changes." A CP-SAT model fed symmetric most-probable durations *is* that practice.
Reporting regret only against optima computed on the same biased inputs is self-consistent and
uninformative. The de-biased view also connects the predictive half's dispersion output to the solver in
a way that survives even if the point predictions are weak (W2) — a well-calibrated sd is usable by the
solver, a well-calibrated mean that is no better than a constant is not.
**Expected effect.** Quantifies how much of the current "low regret" is an artefact of the estimation
regime; makes the risk dimension of the time–cost–risk trade-off real rather than nominal; gives the
`uncertainty_sigma` head a purpose that does not depend on beating the constant baseline on the mean.
**Effort:** medium. **Risk:** medium — the chance constraint must be solved tractably (scenario-based or
quantile reformulation of the CP-SAT model), and if the P1 correction is not fold-isolated the regret
numbers are circular.
**Validation.** Compare naive-optimal vs de-biased-optimal schedules on a common evaluation instance; a
materially positive "regret under misspecification" is the evidence that the correction matters. Also
verify the de-biased frontier is monotone in the service level (a sanity check the epsilon-constraint
Pareto sweep should already support) and that CI on the correction is propagated into the schedule
comparison.

---

## 4. Weakness coverage

| Weakness | Covered? | Mechanism |
|---|---|---|
| **W1** — `duration_factor` 85 % degenerate at 1.0 / symmetric profiles | **Yes, directly** | P1 shows the symmetry is an estimation-regime artefact (86 % one-sided, +27.6 %, EGAP / Eurotunnel 10 % allowance) and re-shapes the range; P3 removes the symmetric-loss assumption. |
| **W2** — HGT ≈ constant on `duration_factor`, R² ≈ 0.02 on delay | **Partially** | P2 replaces the weak "constant" yardstick with a reference-class baseline (a *measurement* fix, raising the bar rather than lowering it); P3/P4 give the model class-conditional structure to learn instead of a single global function. Neither guarantees a win — the paper's own p = 0.22 "no learning over 70 years" is a warning that this may be irreducible. |
| **W3** — shift nodes carry almost no information | **No** | The paper has nothing on work calendars, shift patterns, or holiday lists. |
| **W4** — SSL Phase 0 showed no benefit; one variant worse than from scratch | **Indirectly only** | The paper cannot improve the SSL objective. Its rejection of *technical* explanations (methods/data/mistakes) in favour of structure inherent to the estimation regime is a reason to **de-prioritise** SSL on masked Risk-Analysis features: if the informative structure is a class-level base rate, reconstructing per-node features teaches the encoder the biased generative process of the sheet, not the signal. This justifies re-scoping SSL, not fixing it. |
| **W5** — only ~13 % of activities carry genuinely informative dispersion | **Yes** | P3 conditions dispersion on class (paper: sd 62.4 fixed links vs 29.9 roads, >2×) rather than learning one global sigma; P1 imputes/documentably corrects dispersion for the uninformative 87 % via the reference class; P6 makes dispersion *usable* by the solver even where point signal is weak. |

**Not addressed at all:** W3 (shift nodes). **Addressed only by argument, not by method:** W4.

---

## 5. Verdict for this project: **medium**

**Why medium and not high.** The paper is an unusually strong *source of prior structure and evaluation
discipline* — a directional bias with a magnitude, a class partition the authors prove must not be pooled
(F-test p < 0.001), class-conditional dispersions spanning 2×, a 70-year stationarity result, and an
explicit, itemised selection-bias protocol with a validated bias direction. Every one of those maps onto a
concrete, low-to-medium-effort change in our data, target, evaluation, and solver layers, and each comes
with a falsifiable validation test. That is a genuinely better return than most papers in this library.

**Why not high.** It contains **no forecasting method and no algorithm**: no reference-class forecasting
formalism (that came later in Flyvbjerg's work), no statistical model we can port, no per-activity signal.
Its central causal claim — strategic misrepresentation, i.e. lying — is **untestable on DSLIB**, which has
no interviews, no intent data, no election/competitive-funding metadata, and no promoter identity. Its
effect sizes come from *project-level cost* escalation over 20 countries and 70 years; our target is
*per-activity duration factor* over 88 projects in one DSLIB vintage, so the transfer is by analogy, not
by calibration. And crucially, the paper provides no reason to expect the HGT to beat a reference-class
base rate — its own strongest finding (no improvement in 70 years despite decades of better methods) is
closer to an argument that per-project modelling has a low ceiling.

**What the paper CANNOT help with.** (1) **W3** — nothing on shifts, calendars, or holidays, so the shift
node's uselessness must be resolved by our own ablation. (2) **W4** — no SSL/self-supervision guidance;
masking features to 0 and reconstructing them is outside its scope, and it offers only an argument for
de-prioritising SSL, not a fix. (3) **Architecture** — nothing about heterogeneous graph transformers,
readout design, decoder cascades, gradient detachment, or LP-FT. (4) **W2's core problem** — the paper
explains *why* the labels are near-degenerate and one-sided; it does not supply per-activity signal that
would let the graph model beat a constant on the mean. It reframes that failure as expected rather than
fixing it. (5) **Causality/intent** — the "lie" conclusion needs interviews and incentive metadata we do
not have; we may cite the *pattern*, never the *motive*. (6) **Solver mechanics** — CP-SAT formulation,
epsilon-constraint sweeps, and criticality-index pruning are untouched; P6 is our own construction built
on the paper's EGAP concept, not something the paper provides.

**Bottom line.** Adopt P2 and P5 first (low effort, low risk, immediately honest evaluation), then P1 + P3
together (the substantive target redefinition), then P6 (makes the risk half real), and treat P4 as a
conditional experiment gated on whether it beats the P2 reference-class baseline. Apply every
class-dependent correction **inside** the training folds — the paper's own appendix is the cautionary
tale about what happens when sample construction and evaluation are entangled.
