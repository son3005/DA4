# KIMI_LINEAR — *Kimi Linear: An Expressive, Efficient Attention Architecture*
**Kimi Team (Moonshot AI), Technical Report, arXiv:2510.26692v2, 1 Nov 2025** (28 pages, incl. appendices A–D)

---

## 1. Theme: what the paper actually contributes

This is an **LLM sequence-architecture report**, not a scheduling, graph-learning, or stochastic-optimisation paper. Its claim is that a *hybrid linear-attention* model can beat full attention under strictly matched conditions. Four citable pillars:

**(a) Kimi Delta Attention (KDA), §3 Eq. 1.** KDA extends Gated DeltaNet's **scalar** forget gate α_t ∈ [0,1] (§2.2) into a **channel-wise diagonal gate** Diag(α_t), α_t ∈ [0,1]^{d_k}:

    S_t = (I − β_t k_t k_tᵀ) Diag(α_t) S_{t−1} + β_t k_t v_tᵀ ,   o_t = S_tᵀ q_t

with α_t produced by a **low-rank** projection (W↓α, W↑α, rank = head dim) then a decay function f(·), β_t = Sigmoid(W_β x_t), q/k = L2Norm(Swish(ShortConv(W x))), head dim 128, and a head-wise RMSNorm + **low-rank sigmoid output gate** (Eq. 10, §4). The stated motivation is precise and transferable: RoPE's strength is *fine-grained per-dimension* frequency diversity, whereas a per-head scalar decay "lacks this per-dimensional diversity" (§6.1) — so memory control should be *per-channel*, not per-head.

**(b) Explicit theory of *why* gating and delta-correction matter (§2.2, Table 7).** Plain linear attention `S_t = S_{t−1} + k_t v_tᵀ` performs online gradient descent on `L = −⟨Sᵀk, v⟩`, which "provides no criterion for which memories to erase, and the accumulated state grows unbounded, leading to interference" (§2.2). GDN/KDA instead descend on the **reconstruction objective** (β_t/2)‖S̃ᵀ_{t−1}k_t − v_t‖² over a **decayed state S̃** — i.e. decay *is* data-dependent L2 / weight decay, and the rank-1 correction *is* a targeted write. Table 7 tabulates objective↔update-rule pairs for LA, RetNet, Mamba2, GLA, Comba, RWKV7, GDN, KDA (the "TTT" view, ref [90]).

**(c) Hybridisation as a first-class design variable, plus NoPE (§4, §5.2, §6.1).** Layers are interleaved 3 KDA : 1 full MLA, and **all MLA layers use NoPE** so the linear operator is the *sole* carrier of positional/recency information. Table 1 (16 heads/16 layers, matched FLOPs) is a *non-monotonic* ratio curve:

| config | train PPL | val PPL |
|---|---|---|
| **3:1 (chosen)** | **9.23** | **5.65** |
| 0:1 (pure full attention) | 9.45 | 5.77 |
| 1:1 | 9.29 | 5.66 |
| 7:1 | 9.23 | 5.70 |
| 15:1 | 9.34 | 5.82 |
| w/o output gate | 9.25 | 5.67 |
| w/ swish output gate | 9.43 | 5.81 |
| w/o convolution layer | 9.29 | 5.70 |

Three extractable facts: an **interior** hybrid ratio is optimal (pure full attention is *worst*); **sigmoid gating** beats both no gate and Swish ("the swish gate adopted by [111] performs substantially worse than Sigmoid"); and a **short depthwise conv (kernel ≈ 4)** on q/k/v is still worth its cost. NoPE is worth +5.5 RULER (84.3 vs 78.8) and +7.6 MRCR (29.6 vs 22.0) over the RoPE variant; long-context average 54.5 vs 51.8 (Table 5). Synthetic MQAR/palindrome/Stack show KDA converging faster than GDN with Mamba2 failing outright (§5.1, Fig. 4).

**(d) Evaluation and training hygiene worth copying.**
- Validation is deliberately taken **from a distribution that differs from training**: "validation PPL is calculated on a high-quality dataset whose distribution differs significantly from the pre-training corpus, emphasizing generalization under distribution shift" (§5.2).
- **Matched-budget / identical-recipe** comparisons everywhere ("all models were trained with the same FLOPs budget and hyperparameters for a fair comparison", §5.2); scaling law fitted as loss = 2.2879·C^−0.0527 vs MLA 2.3092·C^−0.0536 → ~1.16× compute efficiency (Fig. 5).
- **Avg@k** reporting for high-variance benchmarks (Avg@8 for GPQA-Diamond, p.10; Avg@64 for AIME).
- Post-training runs the **PTX loss concurrently** with RL on a "high-quality, distributionally diverse dataset" specifically to stop the base capability from degenerating (p.10), plus difficulty-matched prompt pre-selection.

**Relevance to the STOCHASTIC MULTI-MODE RCPSP system.** Every transfer below is *by analogy*: KDA is a **sequence** operator over tokens, whereas the target is a **heterogeneous graph** over 4,732 activities in 88 projects (~54 nodes/project). The two genuine structural parallels are (i) the project's DAG residual branch is *exactly* the kind of unbounded, gated rank-1 accumulation the paper critiques, and (ii) Phase-0 masked-feature reconstruction is *exactly* the kind of "reconstruct the input" objective the paper's delta-rule/TTT framing replaces with state-reconstruction. The efficiency half of the paper (KV cache −75 %, 2.9× prefill at 1M, 6.3× TPOT at 1M: 1.84 ms vs 11.48 ms; KDA ≈ 2× faster than general DPLR at ≤64 k, §3.2/§6.2) is **irrelevant** at this graph size and must not be the reason to adopt anything.

---

## 2. Concrete proposals

### P1 — Replace the one-hop scalar-gated scatter-MAX with a **channel-wise gated topological scan** (KDA-style ancestor memory)
- **What to change.** The DAG branch currently aggregates only **direct** predecessors by scatter-MAX, projects, and mixes in via a **single learned sigmoid gate** — the scalar-gate regime the paper explicitly supersedes. Replace it with a topologically ordered recurrence over each project's activity sequence, mirroring Eq. 1: `S_v = (I − β_v k_v k_vᵀ) Diag(α_v) S_parents + β_v k_v v_vᵀ`, where `v_v` is the projected 18-feature activity vector, `β_v = Sigmoid(W_β x_v)`, and `α_v ∈ [0,1]^d` comes from the **low-rank** `W↓α W↑α` projection of the features (rank ≈ head dim), with `S_parents` a small permutation-invariant merge (mean or 1-head attention) of direct parents' states. Use `S_v` (or its readout `S_vᵀ q_v`) as the residual into each task node.
- **Where it lives.** predictive (DAG residual branch; interacts with the cascading delay/σ heads).
- **Why the paper supports it.** §2.2: predecessor-only accumulation with no erase criterion "grows unbounded, leading to interference"; §3/§4: per-channel decay is the fix; §6.1: per-dimension diversity is why RoPE beats scalar decay. A d_k×d_v state (128×128 per head, §6.3) gives an **all-ancestors** receptive field with bounded memory at O(E·d) cost — strictly more structure than 1-hop, and cheaper than 2-hop neighbourhood expansion on 4,732 activities.
- **Expected effect.** Attacks the measured near-constant performance on delay (W2) by giving the model transitive critical-path structure rather than a max over immediate parents; also exposes a per-activity decay/importance signal that is currently absent.
- **Effort / risk.** medium / medium (small-sample over-fitting on 88 projects; parameter growth must be matched against the baseline).
- **Validation.** Existing 10-fold graph-level leave-one-project-out CV, same metric set (skill vs constant/PERT, R², tolerance-band accuracy, within-project Spearman, medAE). Run a **matched-parameter** A/B: scalar gate + scatter-MAX vs channel-wise gate + scan, exactly as Table 1 does for 3:1 vs 0:1.

### P2 — **Interleave a cheap linear scan with HGTConv layers and sweep the ratio**; delegate all hop/recency signal to the scan (NoPE analogue)
- **What to change.** Instead of "N HGTConv layers", make the stack a fixed interleave of *scan layers* (P1's recurrence, no cross-node attention) and *HGTConv layers*, and **sweep** the ratio {0:1, 1:1, 3:1, 7:1} rather than assuming full attention wins. Remove explicit hop-distance / predecessor-order features from the HGTConv layers and let the scan own that information (the paper's NoPE decision, §4/§6.1).
- **Where it lives.** predictive (backbone depth/hybridisation).
- **Why.** Table 1 shows pure full attention is the **worst** configuration (0:1 → val 5.65→5.77) and 7:1/15:1 degrade on *validation* while training loss stays flat — a signature of over-fitting the train distribution, precisely the failure mode suspected here. NoPE-vs-RoPE (+5.5 RULER, +7.6 MRCR) is the evidence that the linear operator is the better position carrier.
- **Expected effect.** Better generalisation per parameter on the held-out-project folds; a principled, matched-budget answer to W3 (whether the shift entity's layers earn their keep can be decided by the same ratio sweep with the shift layer removed).
- **Effort / risk.** medium / medium-low.
- **Validation.** Identical recipe per configuration, matched FLOPs/params, early stopping on a **held-out-project** valid split, report val (not just train) curves — mirroring Table 1's train/val PPL duality.

### P3 — Rebuild the SSL phase as a **concurrent auxiliary reconstruction loss (PTX analogue)** with **informativeness-weighted masking**
- **What to change.** Two edits. (i) Stop running Phase 0 as a separate pre-training stage; keep the masked-feature reconstruction head attached **during** supervised fine-tuning as `L = L_sup + λ·L_ssl` (the paper's PTX-during-RL pattern, p.10), annealing λ. (ii) Stop masking uniformly at 25 % with "set features to 0" and Smooth-L1 — weight the masking/loss toward the ~13 % of activities with genuinely informative dispersion and toward the risk profiles that are *not* 'standard - symmetric'/'standard - no risk', following the paper's difficulty-matched data pre-selection ("we pre-selected data that matches a moderate difficulty level", §5.1.2/p.10).
- **Where it lives.** ssl (objective + masking policy) touching predictive.
- **Why.** The paper's central objective lesson (Table 7, §2.2) is that a *reconstruction* objective is only useful when it is the same objective the state itself is optimised for; a bolt-on Phase 0 that is discarded before fine-tuning is the pattern whose failure the project already measured (W4). PTX is the documented counter-measure against exactly this degeneration.
- **Expected effect.** Either recovers a positive SSL Δ or, with a distribution-shifted val (P4), falsifies SSL for this dataset in a defensible way. Should be reported per-stratum; on the informative 13 % this is the only place a real gain can appear (W5).
- **Effort / risk.** medium / medium (λ annealing is finicky; risk of swamping L_sup).
- **Validation.** Same folds; SSL-on vs SSL-off at matched budget, measured on held-out projects and on the informative stratum separately; report mean over ≥5 seeds (Avg@k, P4).

### P4 — Rebuild validation and reporting: **distribution-shifted validation, Avg@k, stratified metrics, data-scaling curve**
- **What to change.** (i) The SSL val split is currently drawn **from within the masked set** — same distribution, so it cannot detect the failure that matters. Replace with a held-out-project (or risk-profile-stratified / construction-vs-IT) validation set, per §5.2's explicit design. (ii) Report **Avg@k** over seeds/folds for all high-variance metrics, as the paper does (Avg@8 GPQA-Diamond, Avg@64 AIME). (iii) Report every headline metric **stratified**: the ~13 % informative-dispersion stratum vs the ~85 % degenerate `E[duration_factor] = 1.0` stratum, so W1's label determinism stops masking model error. (iv) Fit and report a **data-scaling curve** (loss/accuracy vs number of training projects: 10/20/40/70 of the 88), the direct analogue of Fig. 5's fitted `2.2879·C^-0.0527` vs `2.3092·C^-0.0536`.
- **Where it lives.** evaluation (+ ssl split logic).
- **Expected effect.** Converts W1/W2/W5 from unmovable aggregate numbers into measurable strata; the scaling curve distinguishes "the architecture cannot learn delay" from "88 projects is not enough signal" — the single most decision-relevant fact for this project.
- **Effort / risk.** low / low (no model change; the scaling curve costs compute).
- **Validation.** Self-validating: re-run the *existing* models under the new protocol and show whether any published comparison changes sign.

### P5 — Import the ablation-backed **parameterisation micro-fixes**
- **What to change.** (i) Use **Sigmoid** gating wherever a gate is learned (the DAG-branch gate, and add a Sigmoid output gate on the fusion MLP) rather than Swish-style gating — Table 1: sigmoid 9.23/5.65 < no gate 9.25/5.67 ≪ swish 9.43/5.81. (ii) Add a **short depthwise conv (kernel 3–4)** over each project's topologically ordered task embeddings before the first layer (the ShortConv in KDA's q/k/v parameterisation, §4), Table 1 "w/o convolution layer" costs 9.29/5.70. (iii) **L2-normalise** the projections used as keys in the predecessor/ancestor aggregation and apply **RMSNorm** to the pooled global context before the fusion MLP (KDA's L2Norm for "eigenvalues stability" and head-wise RMSNorm, §4). (iv) Keep head/state dims moderate and chunk size ≈ 64 if P1's scan is implemented (§3.1).
- **Where it lives.** predictive.
- **Expected effect.** Small but cheap and low-variance gains in optimisation stability; makes the DAG branch's gate non-degenerate (its scalar sigmoid is already correct — this protects it during P1/P2 changes).
- **Effort / risk.** low / low.
- **Validation.** One-factor-at-a-time matched-budget ablations in the style of Table 1; keep anything that improves held-out-project validation.

### P6 — Route the learned **decay/importance signal and delta-rule residual into CP-SAT** as risk-aware mode pruning
- **What to change.** P1/P3 produce, per activity, a learned per-channel decay α_v and the reconstruction residual ‖S_vᵀk_v − v_v‖ (the paper's objective, Table 7). Export both as per-activity **risk/importance features** and use them alongside (not instead of) the Criticality Index: prune crash-mode alternatives whose extra cost is not justified by predicted delay risk, and use the residual to set the ε-constraint ladder's risk axis.
- **Where it lives.** solver (consumes predictive outputs).
- **Why.** The time-cost-risk trade-off currently gets its risk from a target (`duration_factor`) that is 85 % degenerate (W1) and from a σ head informed by only ~13 % of activities (W5). A residual-based, per-activity signal is at least *not* pre-determined by label construction.
- **Expected effect.** Better-targeted pruning and a more meaningful ε-ladder; improved regret against the proven unpruned optima, especially on the minority of activities that actually carry dispersion.
- **Effort / risk.** medium / medium (pruning on a learned score risks cutting true optima — must be checked against unpruned optima on the same instances).
- **Validation.** Same 88 projects: regret vs **proven unpruned optima**, Pareto-frontier hypervolume, and a safety check that CI-only pruning vs CI+learned-risk pruning never loses the true optimum on the instances where both are computable.

---

## 3. W1–W5 coverage

| Weakness | P1 | P2 | P3 | P4 | P5 | P6 | Net |
|---|---|---|---|---|---|---|---|
| **W1** dfac ≈ 1.0 degeneracy | – | – | ✔ (reweight/stratify the loss away from the degenerate majority) | ✔ (report per-stratum so the ceiling is visible) | – | ✔ (risk from residual, not from dfac) | **partially** — root cause is label construction; the paper has no remedy for that, only ways to stop it from hiding results |
| **W2** HGT ≈ constant baseline on dfac/delay (R² ≈ 0.02) | ✔ (transitive ancestor memory) | ✔ (hybridisation + NoPE) | ~ | ✔ (diagnostic) | ✔ (minor) | – | **addressed as a hypothesis** — expressivity and aggregation are the paper's core competence; no small-data evidence |
| **W3** shift nodes uninformative | – | ~ (ratio sweep gives a matched-budget decision procedure, not a mechanism) | – | – | – | – | **not addressed** — this is a data property; the paper only supplies the ablation protocol |
| **W4** SSL showed no benefit | – | – | ✔ (PTX-style concurrent loss + informativeness-weighted masking) | ✔ (correct val distribution for SSL early stopping) | – | – | **addressed** |
| **W5** only ~13 % of activities informative | ✔ (per-channel gate + residual exposes per-activity informativeness) | – | ✔ (masking/loss weighting) | ✔ (stratified reporting) | – | ✔ (residual→risk, drives pruning) | **addressed** |

**Explicitly not addressed:** W3 (no mechanism offered; shift entities carry no signal in this corpus and the paper has nothing to say about calendar/holiday features), and the *root cause* of W1 (the paper contains no theory of label construction or of discretised/degenerate targets).

---

## 4. Verdict for THIS project: **low**

The paper is excellent at what it is — a matched-budget, ablated demonstration that a **channel-wise gated delta rule** with a **3:1 hybrid** and **NoPE global layers** beats full attention, backed by a 1.4 T-token / 48 B-parameter MoE study, synthetic retrieval benchmarks, and a fitted scaling law (`2.2879·C^-0.0527` vs `2.3092·C^-0.0536`, ~1.16×).

But the transfer to *this* system is **architectural hygiene by analogy, not a solution to its problems**:

- **Wrong data regime.** The evidence base is 1.4T–5.7T tokens and 48 B parameters; the target has 4,732 activities in 88 projects. The paper contains no small-data, tabular, or per-project-graph evidence, and no data-efficiency claim that would survive at n = 88. A richer per-node recurrence (P1) can plausibly *hurt* here.
- **Wrong object.** KDA is a sequence operator with a canonical order; a project is a DAG with heterogeneous node/edge types. Everything in P1/P2 is a re-interpretation of a recurrence the paper never applies to graphs; PyG HGTConv has no counterpart in the paper, and the paper does not study heterogeneous or edge-typed message passing at all.
- **Wrong half of the system.** The solver half — multi-mode time–cost trade-off, ε-constraint Pareto frontier, Criticality-Index pruning, regret against proven optima — has **zero** contact with this paper: no constrained optimisation, no combinatorial search, no Pareto/anytime results. P6 is the only bridge and it is speculative.
- **Wrong risk model.** The paper has no probabilistic-duration, 3-point-estimate, or uncertainty-quantification content; it cannot help with the σ head, with hurdle calibration, or with the stochastic RCPSP formulation.
- **Irrelevant selling points.** −75 % KV cache, 6.3× TPOT at 1M tokens, 2.9× prefill, 1M-token context, vLLM integration: none of this matters for ~54-node graphs. Adopting KDA for speed would be adopting it for the wrong reason.

**What it is genuinely worth:** three cheap, high-information moves — (i) the SSL redesign (P3: concurrent PTX-style loss + informativeness-weighted masking) as the most plausible fix for W4; (ii) the evaluation protocol (P4: distribution-shifted validation, Avg@k, stratified reporting, a data-scaling curve) which is the only way to learn whether this system is architecture-limited or data-limited; (iii) Table 1's discipline (interior hybrid ratio, matched FLOPs, train-vs-val PPL duality, sigmoid > swish > none) as a template for the ablations the project still owes on its DAG branch and shift entity. The headline claims — expressive linear attention replacing full attention at scale — cannot be transferred to an 88-project heterogeneous graph, and should not be cited as if they could.

**What it cannot help with:** the CP-SAT solver and the time–cost–risk trade-off mechanism; the node/edge-type schema and any heterogeneous-graph expressivity question; the stochastic-duration/3-point risk modelling; the `duration_factor` label degeneracy (W1) and the empty-shift-info problem (W3); and anything at n = 88 projects.
