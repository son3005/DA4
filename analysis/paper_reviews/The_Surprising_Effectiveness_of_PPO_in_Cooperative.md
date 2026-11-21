# Review: *The Surprising Effectiveness of PPO in Cooperative Multi-Agent Games*
**(Yu, Velu, Vinitsky, Gao, Wang, Bayen, Wu — NeurIPS 2022 Datasets & Benchmarks; arXiv:2103.01955v4)**
Source read in full: `C:\Users\ADMIN\AppData\Local\Temp\papers_txt\The_Surprising_Effectiveness_of_PPO_in_Cooperative.txt` (30 pages, main text + Appendices A–E).

---

## 1. Theme / what the paper contributes

The paper is **not** a new algorithm. It is a controlled empirical study arguing that a plain PPO variant (MAPPO = PPO with a centralized value function; IPPO = fully decentralized) is competitive with SOTA off-policy MARL methods on four cooperative benchmarks, and — the real contribution — it isolates **five implementation/hyperparameter factors** that dominate performance, with concrete recommendations:

1. **Value normalization (PopArt-style).** Value targets are standardized with running mean/std and de-normalized before GAE. Claim: "using value normalization never hurts training and often improves the final performance of MAPPO significantly"; declared *critical* in MPE Spread where episode returns span "below −200 to 0" (Sec. 5.1, Fig. 2). **Suggestion 1: use value normalization.**
2. **Input representation to the centralized value function** (Sec. 5.2, Figs. 3–4). Four options compared: `IND` (local only), `CL` (concatenation of all agents' local observations), `EP` (environment-provided global state), `AS` (EP ⊕ agent-local), `FP` (AS with *overlapping features pruned*). Findings: the high-dimensional `CL` state is **ineffective, "particularly in maps with many agents"**; `EP` is strong but subpar on difficult maps because it "omits important local data such as agent ID and available actions"; `AS` and `FP` are best, with `FP` winning on several maps. **Suggestion 2:** include *both* local agent-specific and global features, and *"check that these features do not unnecessarily increase the input dimension."*
3. **Training data usage** (Sec. 5.3, Figs. 5–6). MAPPO degrades when samples are reused too often: "when training with 15 epochs, MAPPO consistently learns a suboptimal policy, with particularly poor performance in the very difficult MMM2 and Corridor maps," while 5–10 epochs work. With 4 mini-batches MAPPO "fails to solve any of the selected maps"; **1 mini-batch is best on 22/23 maps**. **Suggestion 3:** ≤10 epochs on difficult / 15 on easy environments; avoid mini-batching.
4. **PPO clipping** (Sec. 5.4, Fig. 7). ε = 0.05 learns slower but has "consistently high" final performance and smaller std; ε ∈ {0.2, 0.3, 0.5} "often result in sub-optimal performance" — note Table 17 shows the authors still *adopt* ε = 0.2 for most easy maps and 0.05 only for 3s_vs_5z, 5m_vs_6m, 8m_vs_9m. **Suggestion 4:** keep ε < 0.2.
5. **Batch size** (Sec. 5.5, Fig. 8). There is a **critical batch size**: below it final performance collapses ("NaN" = threshold win-rate never reached); above it, further increases can *hurt sample efficiency* but not help final performance. **Suggestion 5:** use a large batch first, then tune down for sample efficiency.

Three secondary findings matter as much for us:

* **Parameter sharing is decisive** (Table 4): MAPPO vs MAPPO-Ind (per-agent networks) on selected SMAC maps — 6h_vs_8z **88.3(3.7) vs 11.4(2.5)**, MMM2 **90.6(2.8) vs 13.0(3.7)**, 5m_vs_6m 89.1 vs 44.4, 3s5z_vs_3s6z 84.4 vs 37.8, corridor 100.0 vs 82.2, 1c3s5z 100.0 vs 99.1.
* **"Death masking"** (Appendix C.3, Figs. 10, 19–23): when an agent is inactive/dead, replace the value input with a **fixed vector `0a` = zeros + agent ID**, rather than (2) the raw non-zero global state, (3) dropping post-death transitions, or (4) a zero state *without* agent ID. Variant (1) wins clearly; including the agent ID matters most in role-heterogeneous maps (3s5z vs 3s6z, where variant 4 degrades). Mechanism argued: dead states are only ≈**20 %** of timesteps, so raw dead-state inputs are rare/OOD and carry large value-prediction error ("it is also possible that training on these out of distribution inputs harms the feature representation"), whereas a single fixed vector lets the critic fit the average post-death return. Fig. 22: the mask also yields **lower value loss in the vast majority of SMAC maps**. Their GAE argument against variant (3): collapsing a whole post-death return into one timestep turns a 1-step estimate into a (T−d)-step estimate, "eliminating potential benefits of value function truncation … potentially leading to higher variance."
* **Reporting protocol** (Sec. 4.3, Table 1 caption, Table 3): SMAC performance = win rate over 32 evaluation games per iteration, then the **median of the final ten** evaluations per seed; ≥3 (Hanabi) to 10 (MPE) seeds; results reported as **median with std**, and "we bold all values within 1 standard deviation of the maximum." Baselines are re-tuned with a **grid search of size equal to the one used for MAPPO/IPPO** (Sec. 4.1); common hyperparameters (Table 7) include `huber loss` (δ = 10.0), `gradient clip norm 10.0`, reward + feature normalization, orthogonal init, Adam (SMAC lr 5e-4).

---

## 2. Why any of this transfers to our pipeline

Our system is: HGT (PyG `HGTConv`) over task/resource/shift nodes → cascading heads (duration_factor → hurdle delay → uncertainty σ) → CP-SAT multi-mode time–cost–risk. The paper's five factors have *structural* analogues, not algorithmic ones:

| Paper concept | Our analogue | Paper evidence |
|---|---|---|
| `CL` (concat of all local observations) vs `AS`/`FP` | Hybrid readout: mean+max pooled global context **concatenated back onto every task node** | CL ineffective, worse with more agents; FP (pruned) best; Suggestion 2 |
| Dead-agent masking (`0a` = zeros + agent ID) | SSL Phase 0 masks by **setting features to 0** | Variant (1) ≫ (2),(3),(4); agent ID needed; lower value loss |
| Sample-reuse / epochs / mini-batch / clip / batch size | LP-FT schedule over **88 projects**, LOPO folds | 15 epochs suboptimal; 4 mini-batches fails everywhere; ε<0.2 |
| Parameter sharing + agent ID | Per-node-type projection; shift entity carries ~no signal (W3) | Table 4 gaps up to 77 win-rate points |
| Medians, std, "within 1 std of max", equal tuning budgets | 10-fold LOPO point estimates; untuned constant/PERT baselines | Table 1 caption; Sec. 4.1, 4.3 |

Note the caveats: all four testbeds are **discrete-action, cooperative, mostly homogeneous-agent** games (stated as a limitation in Sec. 6); there is no scheduling, no graph learning, no uncertainty calibration, and the analysis is explicitly "primarily empirical."

---

## 3. Proposals

### P1 — Replace the CL-style mean/max readout with a feature-pruned, task-specific global state (`AS`/`FP` analogue)
* **Where:** predictive.
* **What to change:** today every task node receives `[h_task ‖ mean_pool(tasks) ‖ max_pool(tasks)]` → fusion MLP. The paper's controlled comparison is precisely against this design: concatenated-pooled global context (`CL`) is the **worst** variant and degrades with node/agent count, while the winning states include *agent(task)-specific* features and *prune* features already present locally (`FP`). Concretely, build the decoder/fusion input as `[h_t ‖ g_project]` where `g_project` is a **pruned** project-level vector (only features *not* already in the task node: project size, resource capacity profile, project-level risk profile) and drop the pooled task vector entirely — or keep a **project-level attention pool with task node h_t as query** so the global signal is task-conditioned rather than broadcast. Per the paper, also decide explicitly `IND` (no global) vs `AS` vs `FP` rather than silently taking the concatenation. Include a task **identity/role embedding** (agent-ID analogue) alongside `h_t`.
* **Expected effect:** directly targets **W2** (HGT ≈ constant baseline on duration_factor/delay) by removing a high-dimensional, redundant input that is broadcast identically to all nodes and can dominate the fusion MLP. The paper's testable side-prediction: the `CL` penalty grows with the number of agents, so a pooled-context readout should be *worst on our largest projects* — check this before committing.
* **Effort:** medium (readout + fusion rewrite; 4 variants × 10 folds).
* **Risk:** medium — the readout may not be the bottleneck; W2 may be label-driven (W1), in which case all four variants tie and the null result is itself informative.
* **Validation:** 10-fold graph-level LOPO, identical seeds and folds, four readout variants (`IND`, `CL` = current, `AS`, `FP`), metrics already in place (skill vs constant/PERT, R², tolerance-band accuracy, within-project Spearman, MedAE). Report **median ± std across folds**. Falsifiable prediction: the largest gain appears on the largest projects (paper: `CL` is "particularly" ineffective with many agents).
* **Addresses:** W2 (primary), W3 (secondary, via dimensionality reduction).

### P2 — Stop using zeros as the SSL mask; use a learned mask token that preserves node identity
* **Where:** ssl.
* **What to change:** Phase 0 currently masks by **setting the 18 features to 0** at `mask_rate = 0.25` and reconstructs them with Smooth L1. The paper's death-masking study is the exact analogue of this design choice and says zeroing raw features is the *wrong* inactive-entity encoding: the winning variant is a **single fixed learned vector that retains an identity/role marker**, and the *zero state without identity* (variant 4) is specifically worse than the *zero state with identity* (variant 1) in role-heterogeneous maps. Change to: (a) replace features with a **learned `[MASK]` embedding** (BERT/MAE-style) rather than 0; (b) concatenate an explicit **`is_masked` flag plus node type/role ID** so the encoder can distinguish "masked" from "genuinely zero"; (c) keep the Smooth L1 objective but reconstruct from the masked token, and (d) **repair the evaluation of the SSL objective**: the current val split is drawn from within the masked set and drives early stopping, so the stopping signal measures reconstruction of inputs that are 25 % artificial and — under zero-masking — often trivially predictable as 0. Add an unmasked/held-out-project probe criterion instead.
  * This matters concretely for DSLIB: the paper's own argument is that raw features at an inactive slot produce a distribution shift and OOD inputs that "harms the feature representation." With zero-masking, a masked row is indistinguishable from a genuine `standard - no risk` row (16 % of profiles per W1) and from absent resource/shift features — so the model can score well on masked reconstruction while learning nothing.
* **Expected effect:** first real test of **W4** (SSL showed no benefit; one variant *worse* than from scratch). The paper supplies the mechanism for why: the masked state was encoded in a way that collides with legitimate zero-valued states. Also partially mitigates **W1/W5** by preventing "predict 0" shortcuts on the ~85 %/13 % degenerate strata.
* **Effort:** low–medium (mask encoding + flag; no architecture change).
* **Risk:** low (cheap, reversible; worst case the ablation ties again).
* **Validation:** SSL ablation with {zero-mask (current), learned mask token, mask token + identity flag} × {early stop on masked-val (current), early stop on held-out-project probe}, all at identical folds/seed. Additionally, a **diagnostic**: train a probe to classify masked-vs-genuine-zero rows from the encoder output; if the current encoder cannot separate them, SSL is provably degenerate and the fix is justified independent of downstream score.
* **Addresses:** W4 (primary), W1, W5 (secondary).

### P3 — Import the sample-reuse / batch / clip discipline into LP-FT
* **Where:** predictive.
* **What to change:** the paper's most quantitative recommendations concern *how much you reuse a finite sample*: 15 epochs "consistently" gives suboptimal policies with catastrophic behaviour on the hardest maps (MMM2, Corridor); 4 mini-batches fails to solve any selected map while 1 mini-batch wins on 22/23; ε < 0.2 for stability; and there is a **critical batch size** below which performance collapses. Our setting is far more sample-starved (4,732 activities over 88 projects; a LOPO training fold ≈ 87 projects) and currently uses a multi-epoch LP→FT schedule. Change to: (a) sweep and *cap* fine-tune epochs (grid {5,10,15,25}), (b) **full-batch gradient steps** (no mini-batching) per fold, (c) tighten the update magnitude (lower LR and/or a trust-region-style ratio cap equivalent to small ε; the paper's constant `gradient clip norm 10.0` is the closest knob), and (d) treat update budget as a **swept hyperparameter with a documented grid**, sized equally for every variant (as the paper does for baselines, Sec. 4.1) rather than a fixed default.
* **Expected effect:** addresses the "variation is indistinguishable from noise" regime (**W2**, **W4**) — with 88 projects, epoch count and mini-batching can easily account for the entire observed gap between HGT and the constant baseline, in either direction.
* **Effort:** low (training-loop knobs; cache the fold splits).
* **Risk:** low. If the sweep changes nothing, the negative result is still publishable evidence that W2 is not an optimisation artefact.
* **Validation:** grid {epochs} × {mini-batch ∈ 1,2,4} × {LR/update cap} on fixed folds; report per-fold deltas and the **fraction of folds improved**, not just the mean (the paper's own reporting style); declare a configuration only if the improvement exceeds fold-level std.
* **Addresses:** W2, W4.

### P4 — Delete the shift entity and fold shift information into a pruned project-level vector
* **Where:** data (with a knock-on in predictive).
* **What to change:** W3 says 62/88 projects are Mon–Fri 8h with usually-empty holiday lists, and the shift node + ablation show no gain. The paper's `FP` result is the general lesson: **pruning redundant/low-information inputs from a centralized representation can improve performance**, and the authors note pruning "requires knowledge of which features overlap" — knowledge we already have. Since shift has exactly 2 edge types attached to it out of 5, replace the shift *node type* with: (a) a small project-level calendar/conditioning vector fed to the pruned global state of P1 (or as a per-node scalar feature), and (b) delete `(task,constrained_by,shift)` / `(shift,rev_constrained_by,task)`. This reduces 3 node types → 2 and 5 edge types → 3, halving the number of relation-specific attention parameters that must be fitted from 4,732 activities.
* **Expected effect:** removes a measured-useless entity and the parameter burden it imposes (**W3**); fewer relation-specific parameters is the same argument the paper makes for parameter sharing (Table 4), where reducing per-entity capacity/heterogeneity moved win rates by tens of points. Indirect **W2** benefit via a smaller, better-conditioned model on a tiny dataset.
* **Effort:** low (graph construction + one config change).
* **Risk:** low — but keep it as an *ablation with the same folds*, because the paper's own result is that pruning helped on "only several maps," i.e. pruning is not universally better.
* **Validation:** direct A/B on the same 10 LOPO folds: 3-node/5-edge (current) vs 2-node/3-edge (pruned) vs a third variant where shift features *are* present as per-project globals. Report median ± std and the within-1-std-of-best convention; also report parameter count.
* **Addresses:** W3 (primary), W2 (secondary).

### P5 — Adopt the paper's reporting protocol: medians, dispersion, non-inferiority, equal tuning budget, stratified metrics
* **Where:** evaluation.
* **What to change:** our headline numbers are point estimates from 10 LOPO folds, compared against untuned constant/PERT baselines, on a target that is ~85 % pre-determined (W1) and where the model's advantage is ~0.02 R² (W2). The paper's protocol is the corrective and is fully citable: per-seed metric computed from the **median of the final ten evaluations** (not the best); results as **median ± std** over ≥3–10 seeds; and the explicit rule "**we bold all values within 1 standard deviation of the maximum**" — i.e. differences inside one std are *not* claimed as wins. Adopt: (a) report median ± std (and IQR) over LOPO folds for every metric; (b) mark all results within 1 std of the best as ties, and require a proposed change to beat that band; (c) give baselines the **same tuning-budget** treatment (the paper re-tunes QMix/MADDPG with a grid *equal in size* to MAPPO's — an untuned constant/PERT baseline is not a fair floor, and conversely a *tuned* PERT baseline may erase part of the reported skill score); (d) **stratify** metrics by label stratum — all activities vs the ~13 % informative-dispersion stratum (W5) vs the ~85 % `E[dfac]=1.0` stratum (W1) — and exclude the degenerate stratum from model selection. Also adopt the "median of last-k" spirit by reporting the across-fold dispersion of the *selected* configuration rather than the best fold.
* **Expected effect:** reframes W1/W2/W5 from "the model is weak" to a measurable statement — is there any skill *on the 13 % that can actually move the solver*? It also protects the CP-SAT regret claims (`regret vs proven unpruned optima`) from being the only rigorous number in the paper: everything else gets a noise band.
* **Effort:** low (recomputation from stored fold predictions).
* **Risk:** low; the main risk is rhetorical (existing gains may become "within 1 std" and hence unclaimable).
* **Validation:** re-run the existing results table through the protocol and check reproducibility of every claim under it; a claim that survives is a claim worth keeping.
* **Addresses:** W1, W2, W5.

### P6 — Calibrate mode pruning against dispersion, and sweep the pruning threshold like a "critical batch size"
* **Where:** solver.
* **What to change:** CI-guided pruning of mode alternatives uses a criticality index that is a point-estimate construct, yet only ~13 % of activities have informative dispersion (W5) — so on the 87 % the index is essentially deterministic, and any mode that is only competitive under the pessimistic scenario can be pruned with no signal to warn us. Two paper-inspired changes: (a) compute the CI on **upper-confidence (pessimistic) durations**, not expected ones, so a mode can be pruned only if it cannot enter the Pareto set under an uncertainty-covered scenario; (b) treat pruning aggressiveness as a **swept hyperparameter with a critical threshold**, exactly as the paper treats batch size (Fig. 8: below a critical batch size MAPPO's final performance collapses to "NaN"; above it, extra capacity only costs efficiency). Report the pruned-vs-unpruned regret curve against proven unpruned optima as a function of pruning ratio, and identify the knee.
* **Expected effect:** makes the solver's headline metric (regret vs proven optima) robust rather than a function of an unexamined pruning rule; links the predictor's σ head to the pruning decision, giving the uncertainty head a *purpose* it currently lacks given W5.
* **Effort:** medium (second CI computation + sweep over Pareto instances).
* **Risk:** medium — UCB-based pruning is more conservative, so the speed-up claimed for CI pruning may shrink; that is the honest trade and should be reported as a curve, not a point.
* **Validation:** for each benchmark instance, compute unpruned optimum (proven), then regret at pruning ratio ∈ {0, 10 %, 25 %, 50 %, 75 %}, with CI computed on expected vs pessimistic durations; report the ratio at which regret exceeds one activity-duration unit.
* **Addresses:** W5 (primary), W1 (secondary, via pessimistic scenarios).

---

## 4. Coverage of the known weaknesses

| Weakness | Addressed by | Notes |
|---|---|---|
| **W1** duration_factor near-degenerate (85 % exactly 1.0) | **P2, P5, P6** (partial) | The paper offers **no** fix for label construction. P5 makes the degeneracy measurable (stratified metrics + non-inferiority band); P2 removes the zero-masking collision with 'standard - no risk' rows; P6 restores signal from the pessimistic scenario. None of these creates information that is not in DSLIB. |
| **W2** HGT ≈ constant baseline (R² ≈ 0.02 on delay) | **P1, P3, P4, P5** | P1 attacks the most plausible architectural cause (pooled-context readout, `CL` in the paper's terms); P3 removes optimisation artefacts; P4 reduces parameter burden; P5 supplies the noise band. If after P1+P3 the gap is still inside 1 std, W2 is a label problem, not a model problem. |
| **W3** shift nodes carry almost no information | **P4** (primary), P1 | The paper's `FP` result (prune redundant inputs; "only several maps" improves) is the direct licence — and the direct warning that pruning is not universally better, so A/B it. |
| **W4** SSL ablation showed no benefit (one variant worse) | **P2** (primary), P3 | Death masking is the closest published controlled study of "how to encode an inactive entity," and it says zeroing raw features with no identity marker is the losing variant (variant 4 worse than variant 1 in role-heterogeneous maps; dead states ≈20 % of timesteps and OOD). |
| **W5** only ~13 % of activities carry informative dispersion | **P5, P6** (partial) | Stratified evaluation isolates the 13 %; uncertainty-aware pruning stops the σ head from being decorative. The paper cannot manufacture dispersion. |

---

## 5. What this paper cannot help with (honest limits)

* **No scheduling / RCPSP content at all.** Nothing about multi-mode time–cost trade-offs, precedence graphs, resource calendars, epsilon-constraint Pareto frontiers, or regret against proven optima. The solver half of our system gets *no algorithmic content* — only the meta-lesson of sweeping a threshold until it has a documented critical point (P6), which we could have derived without this paper.
* **No fix for W1.** Duration-factor degeneracy is a property of DSLIB's Risk Analysis profiles. The paper's norms give us a way to *report* around it (P5) and a masking detail that interacts with it (P2), but it cannot create asymmetric risk information that DSLIB does not record.
* **No graph learning, no heterogeneous GNN, no node/edge typing.** The `AS`/`FP` discussion is about a flat concatenated value-function input, not about attention over typed relations. The analogy in P1 is structural, not mechanistic — do not expect the paper to tell us how `HGTConv` should aggregate.
* **No uncertainty quantification or calibration.** σ is a regression head here; the paper has no probabilistic forecasting, no hurdle models, no coverage/calibration metrics. P6's UCB pruning is *our* construction, justified by their threshold-sweep methodology, not by their results.
* **Domain mismatch on the axes they explicitly flag as limitations (Sec. 6):** discrete actions, cooperative, homogeneous agents, no continuous control, no heterogeneous-agent study. Our setup is a heterogeneous multi-relational graph with continuous regression targets and a solver in the loop.
* **Their headline numbers do not transfer as calibration targets.** SMAC/GRF/Hanabi win rates and Hanabi scores say nothing about expected effect sizes on our metrics; use them only as *direction and methodology*.

---

## 6. Verdict for THIS project

**Verdict: medium.**

Reason: as a *domain* paper it is close to irrelevant — cooperative MARL on discrete-action games, no scheduling, no graph learning, no uncertainty calibration, and its own authors call the work "primarily empirical." But it is one of the few papers that runs **controlled ablations on the exact design choices our pipeline makes by intuition**: how to encode an *inactive/masked* entity (our zero-masking in SSL Phase 0), how to build the *centralized input* for per-node prediction (`CL` vs `AS` vs `FP` — our mean/max-pool readout), how much to *reuse* a small sample (epochs/mini-batch/clip/batch size — our LP-FT schedule), the value of *parameter sharing and identity signals* (our per-node-type projections and role information), and how to *report* results when differences are small (medians, std, "within 1 std of max", equal tuning budgets). Four of the six proposals above are low-effort and two of them (P2, P4) attack measured weaknesses W3/W4 with a clear mechanism, which is more than most papers supply. It gets no higher than medium because it supplies **no mechanism** for our two hardest problems — the degenerate duration_factor label (W1) and stochastic RCPSP optimisation — so the ceiling on what it can buy us is "a cleaner, better-ablated predictor and an honest evaluation," not a better system.

**Cheapest credible experiment to run first:** P2 (learned mask token + identity flag + masked-vs-genuine-zero probe) followed by P4 (shift-node A/B), both re-scored under P5's reporting protocol on the existing LOPO folds. If P2's probe shows the current encoder cannot distinguish masked from genuine zeros, W4's null result has a concrete, citable cause and a one-line fix.
