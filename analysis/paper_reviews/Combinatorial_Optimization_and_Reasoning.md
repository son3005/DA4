# Review: *Combinatorial Optimization and Reasoning with Graph Neural Networks*

**Source:** `C:\Users\ADMIN\AppData\Local\Temp\papers_txt\Combinatorial_Optimization_and_Reasoning.txt`
**Paper:** Quentin Cappart, Didier Chételat, Elias B. Khalil, Andrea Lodi, Christopher Morris, Petar Veličković. arXiv:2102.09544v3 [cs.LG], 23 Sep 2022. 58 pages (main text pp. 1–41, references pp. 41–58).
**Reviewed against:** STOCHASTIC MULTI-MODE RCPSP with time–cost–risk trade-off (PyG `HGTConv` predictor + OR-Tools CP-SAT optimiser, DSLIB/PSLIB, 88 projects, 4 732 activities).

---

## 1. Theme: what the paper contributes

This is a **conceptual survey, not an experimental paper** — it reports no new results of its own. Its contribution is a structured map of *how* GNNs are inserted into combinatorial optimisation, organised by the *goal* of the surrounding algorithm rather than by architecture:

| Part | Content |
|---|---|
| §2 | Preliminaries: CO instances `(Ω, F, w)` (Def. 1), ILP/MIP, SAT, CSP, branch-and-bound, CP propagation, ML regimes, and the general GNN layer `f^(t)(v) = f_merge(f^(t-1)(v), f_aggr({{f^(t-1)(w) | w ∈ N(v)}}))` (Eq. 1–2). |
| §3.1 | **Primal side** (find good feasible solutions): supervised one-shot prediction, GNN + beam/tree/local search, unsupervised objectives, RL construction, constraint handling. |
| §3.2 | **Dual side** (prove optimality): branching variable selection in IP (imitation of strong branching), cut selection, node selection/warm starting, SAT/CDCL branching, **constraint programming**, decision diagrams. |
| §3.3 | **Algorithmic reasoning**: encode–process–decode (Hamrick et al. 2018), algorithmic alignment (Xu et al. 2020b), max aggregation, teacher forcing, output/loss masking, pointer graph networks, persistent message passing, reasoning over *natural* (noisy) inputs (Fig. 6 blueprint). |
| §4 | Limitations (§4.1) and open directions (§4.2). |
| §5 | Frameworks: PyTorch Geometric, DGL, Ecole, SeaPearl, MIPLearn, CLRS-30. |

### Citable specifics that matter for us

* **Learning *inside* an exact solver is the mature half of the field, and it preserves exactness.** Gasse et al. (2019) imitate strong branching with a GNN and get "faster solving times than the solver default procedure" while generalising "to larger instances than those the model is trained on" (§3.2.1). Paulus et al. (2022) do the same for **cut selection** on a tripartite graph. Khalil et al. (2022) predict "the most likely value of variables in optimal solutions of binary integer linear programs" and use it for **node selection and warm-starting the solver by rounding the predicted values combined with solver-provided 'solution repair' heuristics**. Nair et al. (2020, "neural diving") predict assignments, **throw away** the unreliable ones with a trained classifier, and re-solve the sub-ILP for the rest.
* **The same pattern has already been ported to CP.** Cappart et al. (2021) train a GNN policy/value function by RL and use it "to drive **value selection** within the backtracking search algorithms of CP solvers" (TSPTW). Chalumeau et al. (2021, SeaPearl) build "a new CP solver that natively handles a learning component", representing a CSP as an **undirected tripartite graph of variables, possible values and constraints** — "generic to any combinatorial problem" — reused by Song et al. (2022) for **variable-ordering** heuristics. The authors flag the limitation we would hit: "a current challenge is the size of the generated graph that can be prohibitive, making the training more tedious" (§3.2.3).
* **Logic-solver numbers.** Selsam and Bjørner (2019) predict the probability of a variable being in an unsatisfiable core and feed it to the brancher of MiniSat/Glucose/Z3; they "report solving more problems on standard benchmarks than the state-of-the-art heuristic EVSIDS". Lederman et al. (2020) obtain "substantial improvements in number of formulae solved within a given time limit compared to VSIDS"; Kurin et al. (2020) improve the *iteration* count to solve (§3.2.2).
* **Cost of inference is explicitly a first-order concern.** §4.1: "making worse decisions fast might lead to better overall solving times than good decisions slowly", and Gupta et al. (2020)'s remedy is to run the full GNN **once** and continue with a light MLP on the cached embedding. Decision-diagram bounds (Parjadis et al. 2021; Cappart et al. 2022) reduce MIS solving time but only if "inference is carried out efficiently … the model must be called many times inside the branch-and-bound tree".
* **Algorithmic-reasoning prescriptions (§3.3.1) are unusually concrete:** (a) prefer **component-wise max** aggregation, because combinatorial algorithms need local decisions like "which neighbour is the predecessor along the shortest path", and max "is generally more stable for larger inputs"; (b) use **teacher forcing with execution traces** as auxiliary supervision and ask the model to predict only one-step manipulations; (c) **mask outputs and loss functions** — "explicitly making the neural network predict which nodes are relevant to the current step … can therefore be impactful, and at times more important than the choice of processor", with Veličković et al. (2020) showing LSTM processors *with* the masking bias beat GNN processors without it for MST out-of-distribution; (d) share one processor across related algorithms.
* **Why max aggregation works (the theoretical hook).** Xu et al. (2021): ReLU MLPs are piecewise linear and "always tend to extrapolate linearly outside of the support of the training set", so if the *message function* has to learn a roughly linear ground truth, OOD performance improves. The Bellman–Ford rule `d_u = min_{v∈N_u} d_v + w_vu` is "an edge-wise linear function followed by a minimization" (§3.3.2, Eq. 3–4).
* **The blueprint for noisy, real-world inputs (Fig. 6, §3.3.3).** Train a processor `P` on **abstract, synthetic** inputs `x̄` where the algorithm's output `A(x̄)` is exactly known; **freeze `P`**; then train only a new raw-data encoder `f̃` and decoder `g̃` so that `g̃(P(f̃(x))) ≈ y`. Precedent: XLVIN (Deac et al. 2021) pre-trains a value-iteration executor and "substantially improve[s] a corresponding model-free RL baseline, especially in terms of data efficiency". The survey is explicit that this direction is early: "all of them are still in the early stages", and "one issue still untackled by prior research is how to meaningfully extract variables for the CO optimizer when they are not trivially given" (§4.2).
* **Honest-evaluation precedents the survey itself supplies.** §4.1 ("Data limitations in CO") cites Yehuda et al. (2020): any polynomial-time sample generator for NP-hard problems samples from an easier sub-problem, so "the observed performance metrics of current supervised approaches for intractable CO tasks may be over-inflated". §3.1.1 cites Böther et al. (2022), whose "independent and comprehensive empirical study" found that Li et al. (2018b)'s reported improvements "are not due to learning", and that Ahn et al. (2020)'s unsupervised method works better on MIS. Also §3.1.1 (Joshi et al. 2022): supervised learning "with a single optimal solution per training instance is inherently limited when there are multiple optima (a common situation for CO problems)".
* **Structural limits.** GNN distinguishing power is capped by 1-WL (Morris et al. 2019), so "there exist pairs of non-equal MIP instances that no GNN architecture can distinguish"; generalisation bounds depend on max degree, layer count, width and parameter norms (Garg et al. 2020); over-smoothing (Li et al. 2018a) and the bottleneck problem (Alon and Yahav 2020) "prevent both methods from capturing global or long-range information"; GNNs in a broad class cap at a 2-approximation on minimum vertex cover (Sato et al. 2019); depth/width lower bounds exist for diameter/MST (Loukas 2020).

### Where this lands on our system

Our pipeline currently uses the learned model for exactly one solver-adjacent decision: **Criticality-Index-guided pruning of crashing-mode alternatives**, a hand-designed heuristic. The survey's entire §3.2 is about replacing precisely such hand-designed heuristics with learned ones *without* losing correctness — and §3.3 offers a way to give the predictive half an informative target when the data's labels are degenerate. Those two things are the exploitable surface.

---

## 2. Proposals

### P1 — Algorithmic-reasoning pretraining: train the DAG processor on synthetic RCPSP, then freeze it and swap in a DSLIB encoder

**What to change.** Follow the Fig. 6 blueprint literally (§3.3.3, steps 1–3): (1) generate synthetic multi-mode RCPSP instances with a PSPLIB-style generator — known durations, known mode sets, exact serial schedule generation and exact longest-path/critical-path values; (2) train a processor GNN in encode–process–decode form on those abstract instances, supervising **per-iteration** states (teacher forcing, §3.3.1): which activities are eligible, the earliest-start/finish update, the critical-path label, using component-wise **max** aggregation over predecessors (Eq. 4); (3) **freeze the processor** and train only a new raw encoder on DSLIB (the current per-node-type `Linear→LayerNorm→GELU→Dropout` projections over the 18 task / 6 resource / 5 shift features) so that `g̃(P(f̃(x)))` predicts `duration_factor`, the delay hurdle and `uncertainty_sigma`. The existing HGT stack becomes the *encoder*; the DAG residual branch becomes the *processor* and stops being trained on 88 projects.

**Where:** predictive (with an ssl-flavoured pretraining phase).
**Expected effect.** The DAG branch stops being a one-hop gated scatter-max fitted on 4 732 rows and becomes a pre-trained executor of the scheduling recursion, which is what the survey argues buys out-of-distribution extrapolation across instance size (§3.3, §3.3.1) — directly relevant because DSLIB projects differ by an order of magnitude in activity count. XLVIN's reported outcome ("substantially improve … especially in terms of data efficiency") is the transferable precedent for a low-data regime.
**Effort:** high. **Risk:** high — the survey itself calls this blueprint early-stage, and the encoder/processor interface (`f̃` must emit latents in `P`'s input space) is a real engineering risk.
**Validation.** Keep the existing 10-fold graph-level leave-one-project-out CV and fold-isolated standardisation. Compare (a) current one-hop gated DAG branch vs (b) frozen synthetic processor, at **matched parameter count**, and (c) on a **size-extrapolation split** (train on the smallest 70 projects, test on the largest 18) which is the split that the survey's extrapolation argument predicts (c) should win. Report per-target skill vs constant/PERT baselines.

**Addresses:** W2 (a principled replacement for a branch that underperforms a constant), W4 (substitutes the failed feature-reconstruction SSL with a supervised, algorithmically-aligned pretext task). **Does not address:** W1, W3, W5 (label degeneracy, shift emptiness and dispersion sparsity are data properties this cannot manufacture signal from).

---

### P2 — Discrete mode-assignment head + CP-SAT warm-start hints with solver repair, trained with a multi-optimum loss

**What to change.** Add a fifth, *discrete* head to the existing cascading decoder: per task node, score each available crashing mode with an MLP over `[h_task, mode features, global context]` and softmax over the modes that activity actually has. Then, instead of only pruning modes by Criticality Index, inject the head's argmax as a **CP-SAT hint** (`AddHint` on the mode and start variables) so the solver starts from a complete, possibly imperfect assignment and repairs it — the exact pattern the survey attributes to Khalil et al. (2022) ("rounding the predicted values combined with solver-provided 'solution repair' heuristics") and to Nair et al. (2020)'s neural diving (predict, discard the low-confidence part, re-solve the sub-problem). Critically, hints are *advisory* in CP-SAT, so the "regret measured against PROVEN unpruned optima" anchor stays valid, unlike hard CI pruning.

Because the ε-constraint sweep produces **many** Pareto-optimal mode vectors per project, do not train with a single-label cross-entropy: label each activity with the **empirical marginal frequency of each mode across the Pareto-optimal set** and use a soft-target cross-entropy, or use a multiple-choice hindsight loss (Guzman-Rivera et al. 2012, as applied by Li et al. 2018b, §3.1.1). The survey is explicit that single-optimum supervision "is inherently limited when there are multiple optima (a common situation for CO problems)" — a multi-mode RCPSP with a cost objective is exactly that case.

**Where:** predictive + solver.
**Expected effect.** Attacks the actual bottleneck of the optimiser half (the ε-constraint loop re-solves many near-identical instances) by improving *time to a good primal solution* at a fixed budget. Equally important, it creates a learning target with real, project-specific, non-degenerate structure — unlike `duration_factor` — so the predictor has to earn its keep.
**Effort:** high (requires generating and storing Pareto-optimal mode marginals for all 88 projects). **Risk:** medium (hints can be misleading; optimality is preserved, worst case is wasted solver time).
**Validation.** Same 88-instance set, fixed CP-SAT budget (e.g. 30 s / 60 s per ε point): report `wall_time`, `num_branches`, primal bound at budget, hypervolume of the resulting frontier, and solve-to-proven-optimality time, with and without hints, and against the *unhinted* CI-pruned solver. Additionally verify on a 10-project subset that hinted runs return the same proven optimum as unpruned, unsolved-with-hints runs (i.e., hints cost nothing in correctness).

**Addresses:** W1 (moves the learning target off the degenerate `duration_factor` onto a discrete decision with genuine variance), W2 (gives the graph network a task it can plausibly beat a constant on). **Does not address:** W3, W5.

---

### P3 — Decision-focused (predict-then-optimise) loss term instead of pure z-scored regression

**What to change.** Keep the Smooth-L1 heads, add a term whose gradient flows through the *decision*. The survey notes that "due to the discrete nature of CO problems, usual gradient-based computation is often not applicable. However, promising ways to tackle the issue of gradient estimation have already emerged" and lists Knöbelreiter et al. (2017), Wang et al. (2019, SATNet), Vlastelica et al. (2020, differentiating black-box combinatorial solvers), Mandi and Guns (2020) and Niepert et al. (2021) (§3.3.3); Brouard et al. (2020) is cited for "pushing data into CP models using graphical model learning". Concretely, two escalating options: (a) cheap — a **differentiable makespan surrogate** (soft-max over mode choices inside a longest-path/serial-SGS relaxation) whose value is compared to the CP-SAT optimum as a regret/SPO+-style loss; (b) faithful — Vlastelica-style black-box differentiation with CP-SAT's optimal cost as the black box, with the λ-regularisation it requires. Either way, weight it as an auxiliary term on top of the duration/delay/sigma losses.

**Where:** predictive (loss/training), evaluated at the decision level.
**Expected effect.** This is the only mechanism in the review set that makes the *predictive* half's quality commensurable with solver quality. It is also the correct response to the observation that accuracy within a tolerance band on a near-constant target is pre-determined (W1): a regret-based loss is defined and informative even where pointwise labels carry no information.
**Effort:** medium. **Risk:** high (DFL losses are notoriously sensitive to the interpolation hyper-parameter and can destabilise a three-head cascade; recommend adding it only to the final fine-tuning phase, after LP-FT).
**Validation.** Optimise the same architecture with and without the DFL term; report decision-level metrics — Pareto hypervolume and normalised regret vs the proven unpruned optimum at fixed budget — plus a negative control where the DFL term is fed a shuffled solver signal (if the gain survives, it was noise).

**Addresses:** W1, W2. **Does not address:** W3, W4, W5.

---

### P4 — Learn the CP-SAT *search* (configuration + variable/value ordering), not just the mode pruning, and keep it cheap

**What to change.** Replace the correctness-bearing CI pruning with two soft, optimality-preserving channels:
1. **Configuration selection.** Offline, run a fixed portfolio of CP-SAT configurations (`search_branching` ∈ {AUTOMATIC, PORTFOLIO, FIXED_SEARCH, LP}, `num_search_workers`, `random_seed`, `linearization_level`, `symmetry_level`, `cp_model_presolve`) on all 88 instances under a fixed budget; record time-to-proven-optimum. Train a small head on the *instance-graph embedding* (already computed by the HGT) to pick the configuration — the MIPLearn pattern ("a library that facilitates the learning of configuration parameters for CO solvers", §5; Ecole exposes solver decisions as MDPs, §5).
2. **Ordering guidance** in the spirit of the CP literature the survey collects: Cappart et al. (2021) drive **value selection** in CP backtracking with a GNN policy; Chalumeau et al. (2021)/Song et al. (2022) learn variable ordering from a variable–value–constraint graph; Selsam and Bjørner (2019) show that even an *indirect* learned signal ("probability of being in an unsatisfiable core", or "predict optimal solutions and use those predictions to guide solving") beats the SOTA heuristic EVSIDS. Use CP-SAT's `FIXED_SEARCH` with a learned variable order and learned value selection.

Do **not** build the SeaPearl-style tripartite graph: the survey warns that "the size of the generated graph can be prohibitive" (§3.2.3), and 4 732 activities × mode domains would be. Use the aggregate per-activity domain summary instead. And obey §4.1 — "making worse decisions fast might lead to better overall solving times than good decisions slowly" — by computing the GNN once and making in-solver decisions with a light MLP over the cached embedding (Gupta et al. 2020's hybrid).

**Where:** solver.
**Expected effect.** Cuts wall-clock on the ε-constraint sweep without any loss of the proven-optimum anchor, and removes the current situation where a hand heuristic (CI pruning) is the only thing standing between the solver and the regret measurement — i.e., regret is presently measured against *pruned* optima, which weakens the evaluation story even where the numbers are honest.
**Effort:** medium. **Risk:** medium (portfolio runs are compute; the learned selector may collapse to one dominant configuration, which is still a useful negative result).
**Validation.** Per-instance regret against a best-of-portfolio oracle at equal budget; median and 90th-percentile time-to-proven-optimum on the 88 instances; and a paired test of "same proven optimum" between the learned-search and default-search settings. Report the fraction of instances where the learned selector is worse than the single best fixed configuration (the honest baseline the survey's own critique implies).

**Addresses:** none of W1–W5 directly — this is solver-side engineering. It is included because it is the survey's strongest and best-evidenced contribution and because it repairs the evaluation's dependence on a hand heuristic.

---

### P5 — Repair Phase 0 masking: mask tokens, a learned relevance mask, out-of-project validation, dispersion-weighted reconstruction

**What to change.** Four surgical edits to the Phase-0 masked autoencoder, each traceable to §3.3.1:
1. **Stop zeroing features as the mask.** Replacing a row with zeros makes the corruption trivially detectable — the encoder can learn "this row is masked" from the row's own statistics rather than from graph structure. Use an explicit learnable mask token plus a binary mask channel, per the masking bias that made LSTM processors beat GNN processors without it (Veličković et al. 2020, footnote 11) and the conditional-masking construct of neural execution engines (Yan et al. 2020).
2. **Make the mask *predictive*, not random.** Add a head that predicts *which* activities are worth reconstructing — the survey's claim that "explicitly making the neural network predict which nodes are relevant to the current step … can therefore be impactful, and at times more important than the choice of processor" (§3.3.1). Supervise it against activity attributes that are actually informative (dispersion, mode count, float).
3. **Fix the validation protocol.** The current val set is drawn "FROM WITHIN THE MASKED SET", which measures in-distribution reconstruction of an artificially corrupted input and says nothing about transfer. Validate on **unmasked nodes of held-out projects**. This aligns with the survey's general warning that models "tend to struggle in extrapolation" and that enlarging the test input is often enough to destroy performance (§3.3).
4. **Weight the reconstruction loss by measured dispersion**, so the ~13 % of activities that carry informative dispersion dominate the objective instead of being averaged away by the symmetric majority (W1/W5). Optionally test the contrastive alternative: label-preserving graph augmentations with positive/negative instance pairs, which Duan et al. (2022) showed "can then be fine-tuned with much less labelled data" than full supervision (§3.1.2) — the correct regime in which to look for an SSL benefit.

**Where:** ssl.
**Expected effect.** If SSL has any value here, items 1–4 are what would expose it; if it still shows nothing, the result becomes a defensible negative finding rather than an artefact of a leaky mask-and-split design.
**Effort:** low. **Risk:** medium (risk is mainly that the honest answer remains "no benefit").
**Validation.** The existing LOPO protocol, plus a **label-fraction sweep** (100 % / 50 % / 25 % / 10 % of training projects) — the survey's data-efficiency framing (challenge 4, §1.1; Duan et al. 2022) — with from-scratch as the control at every fraction. Report the from-scratch baseline explicitly to avoid the failure mode of Böther et al. (2022), where an apparent gain "was not due to learning".

**Addresses:** W4 (directly re-tests SSL under a non-leaky protocol), W5 (directs capacity to the informative minority), W2 (partially). **Does not address:** W1, W3.

---

### P6 — Evaluation hygiene + retire or re-encode the shift entity (calendars as edge side-information)

**What to change.**
*Evaluation controls* — the survey supplies two directly transferable precedents: Yehuda et al. (2020)'s result that polynomial-time generators for NP-hard problems sample easier sub-problems, so "observed performance metrics … may be over-inflated" (§4.1), and Böther et al. (2022)'s debunking of a headline ML-for-CO result as "not due to learning" (§3.1.1). Add, alongside skill/R²/tolerance-band accuracy:
- a **target-permutation control** (shuffle labels within project; any skill that survives is project-level prior, not activity-level learning);
- a **"profile-oracle" baseline** that predicts the DSLIB risk profile from the 18/6/5 features and reads `duration_factor` off the profile table — this quantifies exactly how much of the reported accuracy is label construction;
- a **leave-largest-decile-out** split (train on small projects, test on the largest), per the extrapolation argument of §3.3;
- **decision-level metrics** (Pareto hypervolume and regret at a fixed CP-SAT budget) reported next to the regression metrics, because §3.1(a) notes that when optima are unknown only absolute objective value is assessable;
- **capacity reporting**: layer count, width, parameter norms and max degree, since §4.1 notes GNN generalisation bounds depend on exactly those (Garg et al. 2020).
*Shift entity* — §4.1's over-smoothing and bottleneck arguments and §1.1's challenge 3 ("side information in the form of high-dimensional vectors attached to nodes and edges … need to be considered") both point the same way: a node type carrying near-zero information still costs parameters, normalisation statistics and message-passing hops, and it dilutes the readout. Remove the `shift` node type and its two edge types, and re-attach calendar information as **(a)** an edge feature on `(task, precedes, task)` — working-day overlap, holiday count inside the lag window — and **(b)** a per-activity scalar. In the survey's own vocabulary this is moving side information from a node to an edge, and shrinking the neighbourhood the readout has to summarise.

**Where:** evaluation (with a data-representation change).
**Expected effect.** W1 and W3 stop being discussion points and become measured quantities; the parameter budget freed by dropping two edge types and one node type goes to the processor/heads of P1/P2. Cheap, and it makes every other proposal's result interpretable.
**Effort:** low. **Risk:** low.
**Validation.** Re-run the ablation table with the controls in place; assert that the profile-oracle baseline is reported for every predictive target; assert that shift removal is *neutral-to-positive* on all heads before it is merged (if removal hurts, that is itself the informative result about W3).

**Addresses:** W1, W2, W3. **Does not address:** W4, W5.

---

## 3. Coverage of the known weaknesses

| Weakness | Addressed by | Not addressed by |
|---|---|---|
| **W1** near-degenerate `duration_factor` (~85 % with E[dfac] = 1.0 exactly) | P2 (new discrete target), P3 (regret loss is informative where pointwise labels are not), P6 (profile-oracle baseline quantifies the label-construction share) | P1, P4, P5 |
| **W2** HGT ≈ constant baseline (R² ≈ 0.02 on delay) | P1, P2, P3, P5, P6 | P4 |
| **W3** shift nodes carry almost no information | P6 only | P1, P2, P3, P4, P5 |
| **W4** SSL ablation showed no benefit | P1 (replaces the pretext task), P5 (fixes the leaky mask/val design and adds the label-fraction sweep) | P2, P3, P4, P6 |
| **W5** only ~13 % of activities have informative dispersion | P5 (dispersion-weighted reconstruction, relevance head) | P1, P2, P3, P4, P6 |

Coverage is real but uneven: **W3 has exactly one, cheap answer**, and the survey contributes nothing to W5 beyond the generic observation that masking choices are worth more than processor choices. Nothing here changes the *data*; the three-point estimates in DSLIB's Risk Analysis sheet remain the ceiling on what any of these proposals can achieve.

---

## 4. Verdict for this project: **medium**

**Why medium and not high.** The survey is 58 pages of other people's results, obtained overwhelmingly on TSP, MIS, SAT, MIPLIB-scale and QBF benchmarks with orders of magnitude more instances than 88 projects. It contains **no RCPSP content at all** — scheduling appears once, in the introduction's list of application areas ("vehicle routing or scheduling"), plus a single job-shop RL reference (Zhang and Dietterich 1995). It contains **nothing stochastic** and **nothing multi-objective**. Its algorithmic-reasoning half, which is what we would most want to borrow, is described by its own authors as early-stage. So none of the proposals above is a result we can copy; every one is a transfer with an unproven payoff on a small, noisy, real dataset.

**Why medium and not low.** Two things here are genuinely load-bearing. First, the survey is the clearest available statement that **learned components belong *inside* exact solvers, with optimality preserved, and that this is where the measured wins are** (branching, cuts, node selection, warm starts, CP value ordering, CP configuration). Our system currently violates that pattern: the learned model is used for a *lossy* commitment (Criticality-Index pruning) while the "regret measured against PROVEN unpruned optima" claim silently depends on a hand heuristic. P2 and P4 fix that asymmetry with CP-SAT hints and learned search, both of which preserve the optimum by construction. Second, the survey's Fig. 6 encode–process–decode blueprint is a direct answer to *why* the predictive half contributes nothing (W2/W4): the DAG branch is trying to learn a scheduling recursion from 4 732 rows with degenerate labels. Training the processor on synthetic instances with exactly known critical paths, then freezing it and learning only the raw encoder on DSLIB, is the one idea in this review that could plausibly move the headline number rather than the diagnostics. Pair those two with P6's controls, and the project gets both a faster solver and an evaluation that would survive the kind of independent re-examination Böther et al. (2022) performed on Li et al. (2018b).

**What the paper cannot help with, at all.**

1. **Stochasticity and risk.** Every formulation in the paper is deterministic: Def. 1 minimises `c(S) = Σ_{ω∈S} w(ω)` over a feasible set `F` with no distribution over `w`. There is no treatment of three-point (optimistic/most-probable/pessimistic) estimates, PERT, chance constraints, CVaR, or schedule-robustness. The `expected_delay` hurdle and `uncertainty_sigma` heads — arguably the most interesting part of the predictive half — get **zero** guidance.
2. **Multi-objective / time–cost–risk trade-offs and Pareto frontiers.** The survey is single-objective throughout; ε-constraint methods, hypervolume and Pareto regret are never mentioned. The `solver` proposals above can make the sweep faster, but the paper offers no theory for how to learn or evaluate the frontier itself.
3. **W1-type label pathology.** §4.1's data critique is about *generators producing easy instances*, not about targets that are constant by construction. Nothing in the paper suggests how to detect or repair a target on which 85 % of labels are identical; only our own analysis (P6's profile-oracle control) does that.
4. **Heterogeneous / typed graphs.** Every representation discussed is a bipartite variable–constraint graph, a tripartite CSP graph, or a homogeneous node graph. `HGTConv`-style typed message passing across task/resource/shift nodes with five edge types is outside the survey's scope, so it offers no principled guidance on node-type ablation (W3) or on typed readout design beyond the generic over-smoothing and bottleneck remarks.
5. **Feature engineering for our tabular blocks.** The 18 task / 6 resource / 5 shift features, fold-isolated standardisation, LP-FT, and the cascading decoder with gradient detachment are all architectural choices the survey does not evaluate; it explicitly lists "principled architecture design for CO" as an open problem (§3.1.1, §4.2).
6. **Transfer cost.** The reported wins come with the caveat that scaling training to heterogeneous datasets was achieved "at a significant computational cost" (Nair et al. 2020). Nothing here suggests the same methods pay off at 88 instances; a negative result on P1/P2/P4 is a live and, in the authors' own framing, unsurprising possibility.
