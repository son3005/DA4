# Machine Learning for Combinatorial Optimization: a Methodological Tour d'Horizon
**Bengio, Lodi & Prouvost (2020), *European Journal of Operations Research*; arXiv:1811.06128v2 [cs.LG], 12 Mar 2020.**
Read from `papers_txt/Machine_Learning_for_Combinatorial_Optimization.txt` (47 printed pages, 2,051 lines).

---

## 1. Theme: what this paper contributes

This is **not** a paper about scheduling, RCPSP, stochastic durations, or graph transformers. It is a **methodological survey** that asks one question and then builds a vocabulary around it: *given that a combinatorial optimization (CO) algorithm makes many heuristic decisions, where exactly should a learned model be plugged in, and how should you tell whether it helped?* The authors state the frame explicitly on p.4: the surveyed literature "is exploratory, i.e., we aim at highlighting promising research directions in the use of ML within CO, instead of reporting on already mature algorithms."

Its four load-bearing contributions, all directly reusable as *evaluation and architecture discipline* for our system:

**(a) Problems-as-data-points, and the distribution is the object of study (Sec. 1.2, 4.1, 4.3).** The motivating example is a Montreal delivery company whose TSPs are their own: "The company does not care about solving all possible TSPs, but only theirs" (p.3). The formalization is a triple `(I, P, m)` — instance set, probability distribution over instances, and a performance measure — with the learning objective written as a multi-instance expectation (Eq. 4–6, p.26):

> `min_{a∈A} E_{i∼P} m(i, a)`  ... "how would an ML practitioner compare optimization algorithms?" (p.26)

The conclusion repeats the constraint that falls out of this: *"learning should occur on a distribution small enough that the policy could fully exploit the structure of the problem and give better results"* (p.40). And a warning we should take literally for an 88-project corpus: *"it is impossible to know the computational complexity and the sample complexity [of learning], i.e. the number of observations that learning requires, because one is unaware of the exact problem one is trying to solve, i.e., the true data generating distribution"* (Sec. 6.3, p.38).

**(b) A taxonomy of *where* ML sits relative to the optimizer (Sec. 3.2, Figs. 7–9, pp.20–26).** Three templates, and they differ in what they demand from the ML model:
- **Fig. 7, end-to-end** (§3.2.1, pp.20–22): ML emits the solution. Examples: pointer networks (Vinyals et al. 2015), RL-TSP (Bello et al. 2017), and — most relevant to us — Larsen et al. (2018), who *"predict an aggregation of variables (tactical) that corresponds to the stochastic version of their specific problem"*, motivated because "the application needs to make decisions at a tactical level, i.e., under incomplete information" and real-time output is impossible for either the stochastic or the deterministic MILP (p.21). The paper's criticism of that work is aimed at architecture, not at the idea: the MLP "is used to process the input instance as a vector, hence integrating very little prior knowledge about the problem structure" (p.21).
- **Fig. 8, learning to configure** (§3.2.2, pp.22–23): ML picks a configuration — "will Dantzig–Wolfe decomposition be effective?" (Kruber et al. 2017), "linearize the QP or not?" (Bonami et al. 2018). ML supplies "pieces of information" to the CO algorithm rather than a solution.
- **Fig. 9, ML alongside the algorithm** (§3.2.3, pp.23–26): *"the same ML model is used by the CO algorithm to make the same type of decisions a number of times in the order of the number of iterations of the algorithm"* (p.24). This is the exactness-safe slot: *"the approximate decision (often in the form of a probability) does not compromise the exactness of the algorithm: any cut added is guaranteed to be valid. This setting leaves room for ML to thrive, while reducing the need for guarantees from the ML algorithms"* (p.25).

**(c) The surrogate-objective gap, stated as the paper's sharpest practical claim (Sec. 4.2, pp.28–29).** The section opens with the question our project keeps answering the wrong way: *"If the usual learning metrics of an ML model, e.g., accuracy for classification in supervised (imitation) learning, is improving, does it mean that the performance metric of (6) is also improving?"* (p.28). The worked counter-example is Bonami et al. (2018): *"Simply reporting the classification accuracy is not enough. Indeed, this metric gives no information on the impact a misclassification has on running times, the metric used to compute the targets."* The authors' remedy is to add *"a category where running times are not significantly different (and report the real running times)"* (p.29). The general statement is unambiguous: *"when making a decision with high surrogate objective error, the learning will be fully penalized when, in fact, the decision could have good performances by the original metric. For that reason, it is capital to report the performance metrics"* (p.29).

**(d) Exactness is preserved only if every decision ML discriminates among is valid (Sec. 5.3, pp.36–37).** *"In order to build exact algorithms with ML components, it is necessary to apply the ML where all possible decisions are valid."* The named counter-example is Hottung et al. (2017): *"bounding is performed by an approximate ML model that can overestimate lower bounds, resulting in invalid pruning. The resulting algorithm is therefore not an exact one"* (p.37). Sec. 6.1 adds the mitigation: a learned heuristic's feasibility failure *"can be mitigated by using the heuristic within an exact optimization algorithm (such as branch and bound)"* (p.37).

**Secondary but useful material:** attention/GNN mechanics with the multi-hop rationale — *"every node attends over the set of its neighbors. The process is repeated multiple times to gather information about nodes further away"* (pp.12–13); Gasse et al. (2019)'s "raw exhaustive representation (i.e., they do not discard nor aggregate any information) of the sub-problem" as a bipartite variable–constraint graph fed to a GNN (pp.16–17); nested generalization — a policy must generalize both across instances *and* "to internal states of the algorithm for a single instance," and be "robust to the choice of the random seed" (p.30); multi-task framing of multi-instance training — *"the different tasks have underlying aspects in common, and they may also have their own peculiar quirks"* (p.31); the two-stage generic-then-fine-tune recipe and cost-model warm-starting (Sec. 4.5, p.33); sample-complexity as a first-class metric, "useful to calibrate the effort in integrating ML into CO algorithms" (Sec. 4.6, pp.33–34); and the blunt non-endorsement of unsupervised learning for CO: *"Because unsupervised learning has received so far little attention in conjunction with CO and its immediate use seems difficult, we are not discussing it any further"* (p.9).

**No numbers to report.** This is a survey; it reports no experiments, no R², no benchmark table. Everything above is methodological. That is the honest starting point for the verdict in §4.

---

## 2. Proposals

Six proposals. Each is anchored in a specific claim above and mapped to our architecture. Effort/risk are relative to our existing PyG HGT + OR-Tools CP-SAT codebase.

---

### P1 — Select checkpoints and report results on the decision measure `m`, not on the z-scored target

**What to change.** Our HGT currently early-stops on validation Smooth-L1 (SSL phase) and reports R²/accuracy-within-10% on `duration_factor`, `expected_delay`, `uncertainty_sigma`. Sec. 4.2 (p.28) says precisely why that number is not evidence of usefulness, and the Bonami et al. remedy (p.29) is to *also* report the end metric and a "not significantly different" band. Concretely:
1. Define `m` for our problem per Sec. 4.1 (p.26), which explicitly permits `m` to "incorporate elements from optimality bounds, absence of results, running times, and resource usage." Our `m` should be: (i) the epsilon-constraint **Pareto-frontier hypervolume** achieved by CP-SAT when fed the predicted durations/dispersion, and (ii) **regret vs the proven unpruned optimum** (we already compute this — it becomes the primary metric, not a side table).
2. Keep `m` **out** of training (it is non-differentiable, pp.26–27), but put it **in model selection**: choose the fold's checkpoint by `m` on a validation project split, exactly as the paper separates `D_valid` for selection from `D_test` for reporting (p.9).
3. Add the Bonami-style **"not significantly different"** bucket on `duration_factor`: since ~85% of activities sit at 1.0 (W1), report the fraction of activities where the *decision* (chosen crashing mode / makespan contribution) is unchanged regardless of the prediction, alongside the tolerance-band accuracy.
4. Report per Sec. 4.6 (pp.33–34): number of training instances (projects) required, and learning time — i.e., cost of the method, not only its accuracy.

**Where it lives:** evaluation (primary), predictive (checkpoint selection).
**Expected effect:** converts W2 from an embarrassing R² ≈ 0.02 fact into a decision-relevant statement ("the HGT's delay head changes the chosen mode on X% of activities and moves frontier hypervolume by Y%"). Likely outcome is a **clean null**: the HGT will not beat a constant baseline once `m` is the metric. That is a real, publishable, and *useful* result — the survey's own framing ("learning without generalization is pointless", p.30) makes the null informative rather than a failure.
**Effort:** medium (one nested evaluation loop; CP-SAT calls dominate cost).
**Risk:** medium — the loop is expensive at 88 projects × 10 folds × ε-grid; mitigate by evaluating `m` on a fixed ε-grid and caching proven optima.
**Validation:** report both the surrogate metric and `m` side by side for (a) HGT, (b) constant/PERT baseline, (c) from-scratch HGT. If the surrogate ranking and the `m` ranking disagree, that disagreement is itself the finding (p.29).

---

### P2 — Move the learned model from the Fig. 7 (end-to-end) slot into the Fig. 9 (alongside-the-solver) slot, and never let ML prune without a proven re-check

**What to change.** Our **Criticality-Index-guided pruning of mode alternatives** currently removes modes from the CP-SAT model based on a hand-built index. Sec. 5.3 (p.37) is a direct warning: an approximate model that "can overestimate lower bounds" yields "invalid pruning. The resulting algorithm is therefore not an exact one." The safe pattern (§3.2.3, p.24; §3.2.2, p.21) is to let ML **order, score, or hint** among alternatives that all remain valid. Concretely:
1. Keep **every** crashing mode in the model (or bound the search only by a *proven* incumbent/bound). Replace CI-pruning with an HGT- or MLP-derived **probability that a (task, mode) pair lies on the optimal Pareto frontier**, used as a CP-SAT `AddHint` / decision-strategy / branching priority.
2. That head is trained by **demonstration** against the CP-SAT-proven optima we already compute (Fig. 5, p.14): the expert is expensive but offline, which is exactly the "imitation is valuable if the policy is significantly faster than the expert" condition (p.35).
3. Re-run the **unpruned** model to confirm the same optimum is still proven. Regret > 0 then means a bug or a timeout, not a heuristic trade-off — a much stronger guarantee than our current regret table.

**Where it lives:** solver (primary), predictive (new head).
**Expected effect:** makes the ML half *useful without needing accuracy guarantees* — the paper's stated advantage of this slot (p.25). Even if the duration head is near-baseline (W2), a mode-ranking head trained on proven optima can cut CP-SAT nodes/wall-clock on the 88-project corpus while preserving proven optima. This is the single most robust payoff available to us from this paper.
**Effort:** medium.
**Risk:** low–medium. Main risk is that the head learns nothing beyond criticality; measure node counts and wall-clock, not just accuracy.
**Validation:** (a) identical objective values vs unpruned baseline on all 88 projects; (b) CP-SAT node count / wall-clock ratio; (c) Sec. 4.1's τ-averaging — repeat with multiple solver seeds and report variance, since `m` may include "running times which are hardware and system dependent" (p.27).

---

### P3 — Representation: query-conditioned attention readout, multi-hop ancestor branch, and delete the shift node type

**What to change.** Three targeted edits to the HGT, each tied to a citable point:
1. **Readout.** Our hybrid readout mean/max-pools over task nodes and concatenates the result onto every task. The survey's attention description (pp.12–13) is the alternative: *"every node attends over the set of its neighbors"* — i.e., make the global context **query-conditioned** (per-task attention over all task nodes via a `global` virtual node or `HGTConv` + `global_mean/max` → attention pooling) instead of one fixed pooled vector. Gasse et al.'s "raw exhaustive representation (i.e., they do not discard nor aggregate any information)" (pp.16–17) is the same instinct: fixed pooling discards information.
2. **DAG branch.** Our DAG residual scatter-MAXes over **direct predecessors only**. The paper's multi-hop rationale (pp.12–13) is that message passing "is repeated multiple times to gather information about nodes further away." Concretely: replace the 1-hop predecessor scatter with a **transitive-closure-aware** branch (ancestor mask scatter-MAX, or a separate 2–3 hop path module), so the model sees the whole upstream chain rather than one hop — the CP-SAT criticality it is trying to predict is itself a global property.
3. **Delete the shift node type.** W3 already measures that shift nodes carry no information (62/88 Mon–Fri 8h, holiday lists usually empty; the ablation shows no gain). Sec. 5.2 (pp.35–36) supplies the principle: an oversized state "may dramatically increase the required number of samples, decrease the learning speed, or fail altogether," and Sec. 6.4 (pp.39–40) says representations must be "expressive enough for learning, but at the same time, concise enough." With 88 projects and 4,732 activities, the sample budget is the binding constraint. Removing `shift` nodes and both `constrained_by` edge types cuts the heterogeneous schema from 3 node / 5 edge types to 2 node / 2 edge types.

**Where it lives:** predictive.
**Expected effect:** (3) reduces parameters and per-fold variance — a defensible simplification rather than a silent ablation. (1)–(2) are the only changes here with a plausible chance of moving W2 off the constant baseline, because both increase the receptive field over exactly the structure (precedence chains) that determines makespan and criticality.
**Effort:** low for (3), medium for (1)–(2).
**Risk:** medium — (1)–(2) add capacity on an 88-instance corpus and can overfit; the nested LOPO CV must be the arbiter, and P1's `m` metric should be the selection criterion.
**Validation:** 10-fold graph-level LOPO CV with the three edits ablated one at a time, reported on **both** the surrogate metric and `m` (P1). A negative result on (1)–(2) plus a positive/neutral result on (3) is a clean, citable finding.

---

### P4 — Replace feature-reconstruction SSL with decision-target imitation, and fix the train/val split

**What to change.** Two independent defects in Phase 0, each with a citable fix:
1. **The pretext task is disconnected from the objective.** Masking the 18 features by zeroing them and reconstructing with Smooth L1 optimizes a surrogate with no documented relationship to decision quality — precisely the gap of Sec. 4.2 (p.28). Moreover, the survey explicitly declines to endorse this family for CO: *"unsupervised learning has received so far little attention in conjunction with CO and its immediate use seems difficult"* (p.9). Replace the pretext with **demonstration targets that a CO algorithm would otherwise compute expensively** — the motivation the paper gives for approximation in Sec. 1.1 (p.3). Concretely, pretext = masked prediction of: the CP-SAT-proven optimal crashing mode per activity, the criticality index, and Pareto-frontier membership. These are cheap to compute offline, are the very quantities CP-SAT uses, and give the encoder a gradient that points at the decision (Fig. 5, p.14; Sec. 5.1, p.35).
2. **The validation split leaks.** We take train/val *from within the masked set* and early-stop on that val loss. The paper treats model selection on data that also drives training as *"a common form of data dredging, and a mistake to be avoided"* (p.9), and Sec. 4.3 (p.29) requires `D_valid` to be independent. Split at the **project** level and early-stop on project-held-out loss — and, once P1 lands, on `m` rather than on reconstruction loss.
3. Optionally adopt the paper's recommended schedule — *"it is a good idea to start learning from demonstrations by an expert, then refine the policy using experience and a reward signal"* (AlphaGo, Silver et al. 2016; p.35) — i.e. keep SSL/LP-FT as initialization (demonstration) and treat the CP-SAT-verified objective as the refinement signal.

**Where it lives:** ssl (primary), evaluation (split protocol), predictive.
**Expected effect:** W4 currently reads "SSL showed no benefit; one variant was worse than from scratch." A pretext task tied to CP-SAT decisions is the one change that could make Phase 0 earn its keep. If it still does not, the null is now *interpretable* (the encoder has no usable signal beyond what supervised training finds) instead of *ambiguous* (the pretext was arbitrary).
**Effort:** medium — requires dumping CP-SAT solution artifacts per fold to build the pretext labels.
**Risk:** medium. Risk of circularity if the same folds generate the pretext labels and the evaluation targets; mitigate by generating pretext labels only from **training-fold** projects, with the solver run under a fixed budget.
**Validation:** SSL vs no-SSL vs random-init, 10-fold project-level LOPO, on `m` and on `m`'s variance; plus a sample-complexity curve (Sec. 4.6, p.34) — how many projects of pretext data are needed before the encoder helps.

---

### P5 — Make the instance distribution an explicit, inspected artifact (and use it to test size generalization)

**What to change.** We have 88 projects and report a single mean metric. The survey says the distribution `P` over instances is the thing being learned about (Sec. 1.2, p.3; Sec. 4.1, p.26) and that *"the confidence we can put in an algorithm depends on how carefully we select test instances"* (Smith-Miles & Bowly 2015, quoted p.39). Concretely:
1. Build an **instance-feature space** for the 88 projects — activity-count and network complexity, resource tightness/utilisation, number of crashing modes per activity, crash-cost slope, fraction of activities with informative dispersion (our W5's 13%), dominant DSLIB risk profile (the 68% 'standard − symmetric' / 16% 'no risk' split from W1), calendar type (W3's 62/88 Mon–Fri). Reduce to 2D with PCA and inspect — the paper's own recipe (p.39).
2. Replace plain leave-one-project-out with **stratified** LOPO that guarantees each fold's held-out project is represented in training's neighbourhood, and separately report a **distribution-shift** fold set (hold out all projects in an instance-space region). This turns W3's "ablation shows no gain" and W5's "13% informative" from anecdotes into region-specific claims.
3. Test **size generalization** explicitly, following Gasse et al. (2019) as reported on pp.31–32: train on smaller projects, test on larger ones. The survey warns that "all of the papers tackling TSP through ML and attempting to solve larger instances see degrading performance as size increases much beyond the sizes seen during training" (p.38) — we should measure this curve for RCPSP rather than assume it.
4. Generate **structure-preserving synthetic instances** to extend `P`: Malitsky et al. (2016)'s LNS destruction/reparation with instance features used to check the new instance falls in the target cluster (p.39). This is the sanctioned way to buy the sample budget that 88 projects cannot provide — and Sec. 6.3 (p.38) is explicit that sample complexity is unknowable a priori, so it must be measured.
5. State the **distribution scope** in the paper: per the conclusion (p.40), claim only the narrow family we actually learn on (construction/IT projects with DSLIB-style symmetric 3-point estimates), not "RCPSP."

**Where it lives:** data (primary), evaluation.
**Expected effect:** W5 and W3 stop being unexplained weaknesses and become characterized boundaries ("the model has signal only in the instance-space region where dispersion is informative; here is where"). Also directly de-risks the paper's review: reviewers will ask whether 88 projects is enough, and Sec. 6.3 says the honest answer is a measured sample-complexity curve.
**Effort:** medium–high (synthetic generator is the costly part; items 1–3 are cheap and high-value on their own).
**Risk:** low for 1–3; medium for 4 (synthetic instances can be trivially separable and inflate results — the paper's own concern that "it remains a complex effort to generate problems that capture the essence of real applications", p.39). Mitigate by validating synthetic instances against the real instance-space cluster test before using them.
**Validation:** report the instance-space plot, per-region metrics, the train-size→test-size degradation curve, and the synthetic-vs-real cluster membership test.

---

### P6 — Multi-task / cluster-conditional heads instead of one global model, with the two-stage generic→fine-tune schedule

**What to change.** W1 tells us the corpus is **not** one homogeneous distribution: 68% of activities carry 'standard − symmetric' profiles and 16% carry 'standard − no risk', with a residual tail. The survey's prescription for exactly this structure is on p.31: *"one appealing way to think about the training data from multiple instances is like separate tasks of a multi-task learning setting. The different tasks have underlying aspects in common, and they may also have their own peculiar quirks."* Concretely:
1. Share one HGT backbone across **DSLIB risk-profile clusters** (symmetric / no-risk / asymmetric-tail, plus calendar-type as a second axis), with small per-cluster heads or adapters for the three cascading targets. W1's near-degeneracy on `duration_factor` becomes a *conditioning variable* rather than an unexplained failure mode: for the symmetric cluster the head's job is to output ≈1.0 and should be regularized as such; the learnable signal lives in the asymmetric tail.
2. Adopt Sec. 4.5's two-stage recipe (p.33): train the generic policy across many projects, *"then continuing training on the examples associated with a given instance."* In a leave-one-project-out setting, this is a per-fold fine-tune on the held-out project's own unlabelled structure.
3. Adopt the cost-model warm-start idea (Lindauer & Hutter 2018, as summarized p.33): keep an empirical cost model over (instance-features × model/hyperparameter configuration) → expected `m`, and combine it as an ensemble when a new project arrives, instead of retraining per fold from scratch. This also gives a principled way to pick hyperparameters across 10 folds.

**Where it lives:** predictive (primary), data (cluster definition).
**Expected effect:** reframes W1 from "the target is degenerate" to "the target is degenerate *for a known 84% of the corpus*, and the model is evaluated where it is not." If the tail clusters (16% + residual asymmetric profiles, overlapping with W5's 13% informative-dispersion activities) are where the HGT can beat a constant baseline, that is the paper's real contribution; if not, the multi-task split makes the null per-cluster and therefore stronger.
**Effort:** medium.
**Risk:** medium — clusters of ~12 projects (the 16% 'no risk' group) will not support separate deep heads; keep heads shallow and share the backbone, and report per-cluster sample counts per Sec. 4.6 (p.34).
**Validation:** per-cluster LOPO CV, comparing (a) global model, (b) shared-backbone + per-cluster heads, (c) per-cluster from-scratch. Report on `m` (P1). The expected pattern is that (c) is infeasible and (b) ≈ (a) overall but > (a) on the asymmetric tail — a per-cluster claim, not a mean claim.

---

## 3. Coverage of the known weaknesses

| Weakness | Addressed by | How strong is the address? |
|---|---|---|
| **W1** — `duration_factor` near-degenerate; tolerance-band accuracy largely pre-determined by label construction | **P1** (Bonami "not significantly different" bucket, p.29), **P4** (pretext tied to CP-SAT decisions), **P6** (cluster-conditional heads) | **Diagnostic/reframing, not a cure.** The paper has nothing to say about label degeneracy — that is a property of DSLIB's `Risk Analysis` sheet. What it does is stop us *rewarding* the degeneracy (P1's no-significant-difference bucket) and stop the model from spending capacity on it (P6's symmetric cluster). It cannot create dispersion that is not in the data. |
| **W2** — HGT ≈ constant baseline; R² ≈ 0.02 on delay | **P1** (measure on `m`, not R²), **P2** (make the ML useful where accuracy isn't required), **P3** (attention readout, multi-hop ancestors), **P6** (per-cluster evaluation) | **Strong on framing, moderate on the model.** P2 is the strongest single lever: it extracts value from a near-baseline predictor. P3 is the only architectural attempt with a real chance of moving the needle, and the survey offers no CO-specific architecture for it beyond "GNNs process graph-structured data" (Sec. 6.2, pp.37–38). |
| **W3** — shift nodes carry almost no information; ablation shows no gain | **P3** (delete the node type; pp.35–36, 39–40), **P5** (instance-space analysis, per-region claims) | **Strong.** This is the survey's most directly actionable architectural verdict: an uninformative, parameter-consuming part of the state should be removed under the sample-budget argument of Sec. 5.2 and the expressiveness/conciseness trade-off of Sec. 6.4. |
| **W4** — SSL ablation showed no benefit; one variant worse than from scratch | **P4** (decision-target pretext + project-level val split) | **Strong on protocol, uncertain on outcome.** The paper gives no reason to expect feature-reconstruction SSL to help CO (p.9 explicitly sets unsupervised learning aside), and it *does* explain why the current design cannot be trusted to have been fairly tested (within-masked-set validation = the data-dredging pattern of p.9). Expect either a real gain from decision-target pretext or a trustworthy null. |
| **W5** — only ~13% of activities carry genuinely informative dispersion | **P5** (instance-feature space, informative-dispersion fraction as an instance feature, per-region reporting), **P6** (let the tail cluster be the object of study) | **Moderate — characterization, not creation.** The paper cannot add dispersion. It does let us convert an unexplained 13% into an explicit instance-space region with its own metrics and its own generalization claims (Sec. 4.3, p.30; Sec. 6.3–6.4, pp.38–39). |

**Not addressed by any proposal (honest list):**
- The **data-generating process of DSLIB** and any hope of fixing symmetric 3-point estimates (W1's root cause).
- The **OR-Tools CP-SAT modelling** of the multi-mode time–cost–risk trade-off itself; the survey is solver-agnostic and never discusses RCPSP, crashing modes, or epsilon-constraint methods.
- **Uncertainty calibration** of the `uncertainty_sigma` head. The survey's learning settings are imitation and RL (Sec. 3.1, pp.13–20); there is no calibration, proper-scoring-rule, or distributional-regression guidance, and it explicitly declines to discuss unsupervised/representation approaches (p.9).
- Anything **transformer- or HGT-specific**. The newest architecture it engages with is the GNN of Gasse et al. (2019) and the bipartite variable–constraint graph. Attention is covered only as the primitive behind GNNs (pp.12–13). Any HGTConv-level advice would have to come from elsewhere.
- The **hurdle model** for `expected_delay`. Two-part/hurdle regression is not discussed.

---

## 4. Verdict for THIS project: **MEDIUM**

**Why not high.** This paper will not improve our headline numbers. It contains no duration model, no RCPSP formulation, no architectural recommendation for heterogeneous graph transformers, and no experiments — it is a 2020 survey whose worked examples are MILP branching, cutting-plane selection, and Euclidean TSP. It cannot touch W1's root cause (labels) or W5's root cause (data). Anyone hoping it will lift R² on `duration_factor` will be disappointed.

**Why not low.** It is the single most useful *methodological* referee we could put in front of this system, and the system has a structural vulnerability that this paper names precisely. Our architecture currently places a near-baseline predictor (W2) in a position where its errors are treated as the thing being optimized (surrogate metrics: R², tolerance-band accuracy, Smooth-L1) while the actual objective — the epsilon-constraint frontier and regret against proven unpruned optima — is computed and then reported as a secondary table. Sec. 4.2 (pp.28–29) says that is the classic surrogate-objective error, and its Bonami et al. example is almost exactly our W1 situation: a well-classified example that makes no difference to the end metric. The fixes are cheap and the payoff is a paper whose central claim survives review: **P1** (measure on `m`, add the no-significant-difference bucket), **P2** (put the learned model in the exactness-safe Fig. 9 slot and never prune without a proven re-check — this is also the paper's best answer to "what do we do with a predictor that barely beats constant?"), **P3** (delete the shift entity under a stated sample-budget argument instead of a bare ablation), and **P4** (fix a validation split that currently selects on data it trains on). Together these convert three of our five weaknesses from *unexplained negative ablations* into *characterized, defensible design decisions* — which is exactly what W1–W5 currently are not.

**What the paper CANNOT help with, stated plainly.** It cannot make `duration_factor` informative (W1 is a property of DSLIB's symmetric PERT profiles, and the survey has no notion of label degeneracy). It cannot make shift nodes carry information (W3 is a data fact; the paper only licenses removing them). It cannot manufacture dispersion (W5). It offers no calibration method for `uncertainty_sigma`, no hurdle-model guidance, no RCPSP or multi-mode crashing modelling, and no graph-transformer architecture beyond "GNNs are how you process graph-structured CO instances." And per its own Sec. 6.3 (p.38), it cannot tell us whether 88 projects is enough to learn anything at all — it can only tell us to measure the sample-complexity curve and to claim the narrow distribution we actually learn on (p.40).

**Recommended adoption order:** P1 → P2 → P3(3) → P4(2) → P4(1) → P5(1–3) → P6 → P5(4) → P3(1–2).
