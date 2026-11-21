# Heterogeneous Graph Transformer (Hu, Dong, Wang, Sun — WWW '20)

**Reviewed against:** STOCHASTIC MULTI-MODE RCPSP with a time–cost–risk trade-off (DSLIB/PSLIB: 88 projects, 4,732 activities; PyG `HGTConv` predictive half + OR-Tools CP-SAT optimisation half).

**Source read:** `C:\Users\ADMIN\AppData\Local\Temp\papers_txt\Heterogeneous_Graph_Transformer.txt` (1,457 lines; full document including references).

---

## 1. Theme — what the paper actually contributes

HGT is an architecture for **web-scale heterogeneous graphs** built on one organizing idea: parameterize every operator by the **meta relation** triplet ⟨τ(s), ϕ(e), τ(t)⟩ — source node type, edge type, target node type — instead of by node type *or* edge type alone. The paper's stated reason is directly relevant to rare relations:

> "All of them use either node type or edge type alone to determine GNN weight matrices. However, the node or edge count of different types can vary greatly. **For relations that don't have sufficient occurrences, it's hard to learn accurate relation-specific weights.** To address this, we propose to consider parameter sharing for a better generalization." (§2.3, txt L268–285)

Four citable components:

1. **Heterogeneous mutual attention** (§3.2, Eq. 3): `ATT-head_i(s,e,t) = (K_i(s) · W^ATT_{ϕ(e)} · Q_i(t)^T) · µ⟨τ(s),ϕ(e),τ(t)⟩ / √d`, where `K-Linear_i_{τ(s)}` is indexed by *source* node type, `Q-Linear_i_{τ(t)}` by *target* node type, `W^ATT_{ϕ(e)}` by *edge* type, and **µ ∈ R^{|A|×|R|×|A|}** is "a prior tensor to denote the general significance of each meta relation triplet, serving as an adaptive scaling to the attention" (§3.2, txt L452–453).
2. **Heterogeneous message passing** (§3.3, Eq. 4): `MSG-head_i(s,e,t) = M-Linear_i_{τ(s)}(H[s]) · W^MSG_{ϕ(e)}`, and **target-specific aggregation** with residual (§3.4, Eq. 5): `H^{(l)}[t] = A-Linear_{τ(t)}(σ(H̃^{(l)}[t])) + H^{(l-1)}[t]`. Softmax over `N(t)` makes attention sum to 1, so aggregation is an attention-weighted average requiring no degree normalisation.
3. **Relative Temporal Encoding — RTE** (§3.5, Eq. 6–9): with `ΔT(t,s) = T(t) − T(s)`, `Base(ΔT,2i)=sin(ΔT/10000^{2i/d})`, `RTE(ΔT) = T-Linear(Base(ΔT))`, added to the *source* representation: `Ĥ[s] = H[s] + RTE(ΔT(t,s))`. The motivation is explicitly **generalisation to unseen gaps**: "the training dataset will not cover all possible time gaps, and thus RTE should be capable of generalizing to unseen times and time gaps" (txt L573–575). Validated by a temporal case study — WWW's top-5 neighbours move from SIGMOD/VLDB/NSDI (2000) to KDD/SIGIR/WSDM (2020); KDD 2020 pulls in NeurIPS, AAAI, EMNLP; NeurIPS 2020 pulls in the then-new ICLR (Table 3, txt L1327–1351).
4. **HGSampling** (§4.1, Algorithm 1): a **separate node budget `B[τ]` per node type**, sampled with importance probability `prob[τ][s] ∝ B[τ][s]² / ‖B[τ]‖²₂` (Algorithm 1 line 9), because "directly using [homogeneous samplers] for heterogeneous graphs is prone to get sub-graphs that are extremely imbalanced regarding different node types" (§4.1, txt L615–618). Plus **inductive timestamp assignment** (Algorithm 2 line 6): *plain* nodes (no intrinsic time) "inherit the timestamps from event nodes" they link to.

**Reported numbers (Table 2, txt L955–1235).** OAG / CS / Med. OAG Paper–Field (L1) NDCG: GCN .508±.141, RGCN .511±.128, GAT .534±.103, HetGNN .543±.084, HAN .544±.096, **HGT .615±.084**; MRR HGT **.702±.081** vs HAN .622, GCN .556. Headline: "relative performance gains over baselines by 15–19% in terms of NDCG and 18–21% in terms of MRR" (OAG P–F L1); vs HAN specifically, average NDCG gains of **11% / 10% / 8%** on CS / Med / OAG; "on average, HGT outperforms GCN, GAT, RGCN, HetGNN, and HAN by **20%**". Efficiency is reported as a first-class result: **HGT+RTE+Heter = 8.20M params at 1.50 s/batch** vs HAN 9.45M / 2.27 s and RGCN 8.80M / 1.24 s — the parameter-sharing argument is cashed out empirically.

**Ablations (txt L1268–1279).** Removing heterogeneous parameterization (`HGT+RTE−Heter`) costs **4%**; removing RTE (`HGT−RTE+Heter`) costs **2%**. The paper is honest that these are small. A per-relation matrix baseline could not even be trained for lack of GPU memory — reinforcing the sharing argument.

**Protocol details worth stealing (Table 2 / §5.2).** Hidden dim **256**, **8 heads**, **3 layers** — depth chosen "so that the receptive fields of each network are exactly the same" (txt L949–951); AdamW + cosine annealing, 200 epochs, model selected by lowest validation loss; **time-based split**: papers <2015 train, 2015–2016 val, 2016–2019 test; **"All models are trained for 5 times and, the mean and standard variance of test performance are reported"** (txt L885–886); ranking metrics **NDCG and MRR**; and an explicit anti-leakage rule: **"To avoid data leakage, we remove out the links we aim to predict (e.g., the Paper-Field link as the label) from the sub-graph"** (txt L926–928). Schema practice (§5.1): five node types, a **'Self'** self-loop relation, **every relation except Self has an inverse ϕ⁻¹**, and fine-grained edge sub-typing — author order (first / last / others), venue type (journal / conference / preprint), field level **L0–L5** (txt L855–865). Interpretability: per-layer attention mass is plotted as a meta-relation hierarchy (Figure 5), recovering **PVP, PFP, IAP** meta paths with no manual design. Future work explicitly includes "whether we can **pre-train HGT to benefit tasks with scarce labels**" (txt L1377).

**Relevance.** The system already uses `torch_geometric.nn.HGTConv`, which reproduces the meta-relation triplet decomposition of Eq. 3–4 in spirit (per-node-type K/Q projections + per-edge-type `W^ATT`/`W^MSG`). The exploitable delta is therefore *not* "adopt HGT" — it is the four things PyG's layer and this pipeline omit: **(a) edge features / RTE, (b) the µ prior, (c) the paper's schema-completeness and sampling/anti-leakage protocols, (d) the reporting discipline**. Concrete anchors in the repo:

- `ai_pipeline/models/hgt_model.py:121` instantiates `HGTConv(hidden_dim, hidden_dim, metadata, heads)` and `forward` (line 186) passes **only** `(x_dict, edge_index_dict)` — no `edge_attr`.
- `ai_pipeline/models/hetero_graph_builder.py:219,237,241,279,283` **builds 4-dim `edge_attr` for `precedes`** (`[log1p(lag_hours), is_FS, is_SS, is_FF]`), 1-dim for `uses`/`rev_uses` (required qty), and 3-dim for `constrained_by`/`rev_constrained_by` (`[est_weeks_norm, start_week_norm, start_day_norm]`). A repo-wide grep for `edge_attr` returns **only these write sites — nothing ever reads them.** The temporal/lag signal is computed and then discarded before it reaches the network.
- `ai_pipeline/models/config.py:42-44`: `hidden_dim=64`, `num_heads=4`, `num_layers=2` (paper: 256 / 8 / 3).
- `ai_pipeline/models/config.py:89`: a **single** `seed: int = 42`; `ai_pipeline/models/scripts/train_universal_pipeline.py:1015` already aggregates mean ± std **across folds**, with no seed-level replication.
- `ai_pipeline/models/scripts/train_universal_pipeline.py:346-347`: SSL masking is `masked_task_x[mask_idx] = 0.0` with all incident edges retained; `:386` re-draws `torch.randperm` in the validation loop **every epoch**, so early stopping tracks a moving target.
- `ai_pipeline/models/config.py:118`: `ci_pruning_threshold: float = 0.20` is the heuristic pruning knob for the CP-SAT half.

---

## 2. Proposals

### P1 — Make the graph time-aware: RTE (Eq. 6–9) over the `edge_attr` the builder already computes

**What to change.** Implement a custom heterogeneous layer (subclass of `HGTConv`, or a drop-in replacement) that consumes `edge_attr_dict`. For each edge, add `RTE(ΔT) = T-Linear(Base(ΔT))` to the *source* node representation before the K and V projections, exactly as Eq. 6–9. Two `ΔT` sources already exist:
- `('task','precedes','task')`: use the stored `log1p(lag_hours)` (invert, or keep log-space as the basis argument) as the precedence gap — this is the case where the system currently knows only *that* a precedence exists, never *how much* time it transfers.
- shift edges: use `start_week_norm` / `start_day_norm` from the 3-dim shift `edge_attr` as the calendar timestamp of the activity — i.e. the paper's *event timestamp*.

Additionally adopt the paper's **inductive timestamp assignment** (Algorithm 2, line 6): `resource` and `shift` nodes are *plain* nodes with no intrinsic time; let them inherit the timestamp of the `task` they attach to, so RTE is defined on all five edge types and not only on precedence.

**Minimal-effort variant (if a full custom layer is too invasive):** restrict RTE to the existing DAG branch (`hgt_model.py:220-227`). Replace `pred_ctx = scatter(fused[src_pred], dst_succ, 'max')` with `scatter(fused[src_pred] + rte(edge_attr), dst_succ, 'max')`, which is a <15-line change to a branch that is already a hand-rolled predecessor aggregation.

**Where:** predictive (touches `hetero_graph_builder.py` for pass-through, `hgt_model.py` for the layer).

**Expected effect.** Gives the model the only quantity that determines how far a delay propagates along a chain: the lag. The paper's own ablation prices RTE at **2% relative**, and its distinctive claim — the sinusoid basis *generalises to unseen gaps* — matters here precisely because PSLIB's 3-point estimates (optimistic / most-probable / pessimistic) generate gaps the training folds never contain. The shift edges gain a defensible role as calendar *timestamps* rather than as an uninformative node type. This is the single highest expected-value change in this review because the required information is **already computed and currently thrown away**.

**Effort:** low (minimal variant) to medium (full custom layer with RTE on all edge types).
**Risk:** medium. Many precedence links in construction schedules have `lag_hours = 0`, so `ΔT` may be near-constant for a large share of edges; the model then degenerates to the status quo. Mitigate by first histogramming `lag_hours` and reporting the fraction of non-zero lags; if that fraction is small, gate the RTE term on `dependency_type` and rely on the shift-calendar timestamps instead.
**Validation.** 2×2 factorial ablation in the paper's own style (`±RTE`, `±µ`), not one-at-a-time: report within-project Spearman and median absolute error on `expected_delay` per fold, plus the Hurdle probability AUC; compare the RTE arm against the current branch at matched parameter count. Include a "shuffled ΔT" control arm — if permuting lags does not hurt, RTE is not being used.

---

### P2 — Fix the SSL Phase-0 shortcut and its moving target (mask by edge removal, exclude masked nodes from the readout, type-balanced masking budgets)

**What to change.** Three defects, all fixable without new data:

1. **Masking is a feature-zeroing shortcut over an intact graph.** `masked_task_x[mask_idx] = 0.0` (train_universal_pipeline.py:347) leaves every incident edge in place, while the reconstruction target is read off `fused_task_embed`, which fuses a **global mean/max pool over all task nodes** (`hgt_model.py:208-218`). Reconstructing a masked node is therefore largely a matter of recalling the project's mean feature profile plus the node's degree — structural reasoning is optional. The paper's explicit counter-practice is to **remove the links whose quantity is being predicted**: "To avoid data leakage, we remove out the links we aim to predict … from the sub-graph" (§5.2, txt L926–928). Apply this literally: **drop the masked node's incident edges** (or, in a second arm, mask the *incoming messages* to the masked node) and **compute the hybrid readout over unmasked task nodes only**, so the reconstruction must come from the neighbourhood.
2. **Uniform random masking starves rare node types.** `dropedge_rate=0.15` is applied *uniformly* to non-DAG edges (`DAG-Preserving DropEdge`, train_universal_pipeline.py:92). This is exactly the failure HGSampling was invented to prevent: "directly using them for heterogeneous graphs is prone to get sub-graphs that are extremely imbalanced regarding different node types" (§4.1, txt L615–618). Replace the uniform draw with **per-node-type budgets `B[τ]` and importance probability `prob[τ][s] ∝ B[τ][s]²/‖B[τ]‖²₂`** (Algorithm 1, line 9) over the `{'task','resource','shift'}` types, keeping the DAG edges protected as the current code already does.
3. **The validation objective moves every epoch.** `perm = torch.randperm(n_tasks)` is re-drawn inside the val loop (line 386) each epoch, so early stopping selects on a different target every step. Fix the val mask once per validation graph (seeded deterministically) so that "lowest validation loss" means what it says, mirroring the paper's **fixed** chronological train/val/test split (txt L881–883).

**Where:** ssl (`ai_pipeline/models/scripts/train_universal_pipeline.py`, `ai_pipeline/models/pretrainer.py`, `ai_pipeline/models/config.py` `PretrainConfig`).

**Expected effect.** Turns Phase 0 from a project-mean-memorisation task into a genuine structural task, which is the only way the objective can produce representations that transfer to the delay head. Directly targets the measured result that **SSL showed no benefit and one variant was worse than from scratch** — a negative result consistent with a shortcut objective rather than with SSL being useless.

**Effort:** medium (masking logic + readout change + one new config field).
**Risk:** medium. The paper's own component ablations are small (−Heter 4%, −RTE 2%), so even a correct SSL change may move Phase-1 metrics by very little on 88 graphs. Also, removing incident edges for 25% of nodes can disconnect small projects (some PSLIB projects have few activities) — cap masking so the graph stays connected, or mask 25% of nodes but only their non-DAG edges.
**Validation.** Four-arm ablation reported as one table (the paper's own style): `{zero-mask, edge-drop mask} × {uniform, HGSampling-budget}`, with fixed val masks; plus an `edge-drop mask + readout-over-unmasked-only` arm. Report the *linear-probe* score after Phase 0 (that is what SSL is for) alongside the fine-tuned score, so a Phase-0 gain that washes out in Phase 1 is visible rather than hidden.

---

### P3 — Complete the schema the paper's way: inverse `precedes`, FS/SS/FF as distinct meta relations, and the µ prior

**What to change.** The paper's schema practice is explicit (txt L855–865): **every relation except `Self` has an inverse ϕ⁻¹**, and semantically different relations between the same node-type pair get **distinct relation types** (author order, venue type, field level L0–L5). Measured against that, the current 5-edge schema has two gaps:

- **`precedes` has no inverse.** Messages flow only predecessor → successor, so no task can see its successors, even though resource contention and downstream crowding are successor-side phenomena. Add `('task','rev_precedes','task')` as a sixth edge type — this is not label leakage: the full plan is known at planning time, and the SSL/fine-tune split is by project, not by time-within-project.
- **FS / SS / FF are collapsed into one relation.** The builder already one-hot encodes `is_FS, is_SS, is_FF` in `edge_attr` (line 219), but they are pooled into a single `W^ATT_{precedes}`. Split them into three meta relations (`precedes_fs`, `precedes_ss`, `precedes_ff`), which is precisely the "differentiate the different author orders and venue types" move, and which lets the attention mass *report* which dependency logic drives delay.

Then add the missing **µ ∈ R^{|A|×|R|×|A|}** prior tensor as adaptive attention scaling (Eq. 3), which PyG's `HGTConv` does not expose. Two honest caveats: (i) µ is *learned* in the paper and initialised neutrally — it is not a channel for injecting domain priors, so any domain knowledge would have to enter as an explicit initialisation/regulariser, which is an **extension beyond the paper**, not a claim of it; (ii) adding relation types is risky exactly where the paper warns: "for relations that don't have sufficient occurrences, it's hard to learn accurate relation-specific weights." So **gate any new relation type on occurrence count** and fall back to the shared triplet parameterization for rare ones — which is the paper's stated remedy, and is why HGT achieves 8.20M params / 1.50 s against HAN's 9.45M / 2.27 s.

**Where:** predictive (`hgt_model.py` metadata + a custom layer for µ; `hetero_graph_builder.py` for the new edge type).

**Expected effect.** Two benefits. First, successor-side context becomes available for the delay head. Second, and more importantly for the review at hand, **per-edge-type attention mass becomes a measurement instrument**: instead of the all-or-nothing shift ablation that currently shows "no gain", you can report the attention share of `constrained_by` per layer and say *how much* the shift relation contributes. That converts W3 from a binary claim into a number. The paper demonstrates exactly this diagnostic (Figure 5: attention mass plotted per layer, recovering PVP/PFP/IAP).

**Effort:** medium (shares the custom layer with P1 — implement RTE and µ in one `HGTConvRTE` rather than two forks).
**Risk:** medium-high. Six edge types plus three precedence sub-types over 88 graphs risks the sparse-relation failure the paper itself flags, and parameter count grows in `W^ATT`/`W^MSG`. `rev_precedes` roughly doubles the precedence message volume and could dampen the DAG directionality that the gated residual branch was added to protect.
**Validation.** Report per-layer, per-edge-type attention mass as the primary evidence (paper Figure 5 method); leave-one-edge-type-out ablation for each of the six types; and a matched-parameter comparison against the current schema so any gain is not just added capacity. If the `constrained_by` attention mass is at the uniform floor, that is a *quantified* confirmation of W3 and should be reported as such.

---

### P4 — Use learned meta-relation attention as the CP-SAT pruning priority (replace/augment the heuristic Criticality Index)

**What to change.** The solver prunes mode alternatives with a heuristic Criticality-Index threshold (`ci_pruning_threshold: 0.20`, config.py:118), and regret is measured against **proven unpruned optima** — an unusually strong evaluation asset. Replace or augment the heuristic ordering with a **data-driven importance score derived from HGT attention**: aggregate `Attention^HGT(s,e,t)` over the `precedes`/`rev_precedes` meta relations into a per-activity score, then, when pruning to a budget of k crashing modes per activity, guarantee the top-k modes on the highest-attention activities and prune most aggressively where attention is lowest.

This is grounded in the paper's central empirical claim about attention: the learned attention recovers task-relevant meta paths *without supervision* (PVP, PFP, IAP; Figure 5), i.e. attention identifies what matters for the downstream objective rather than merely what is structurally central. Note the honest asymmetry: the CP-SAT half has a **proven optimum**, while the predictive half is the weak half (R² ≈ 0.02 on delay) — so this proposal's most likely value is not a frontier win but a **diagnostic**: if attention-weighted pruning does no better than CI-weighted pruning at matched pruning ratios, you have shown that the learned attention carries no task-relevant signal on this dataset, which is an independent, sharper measurement of W2 than R² alone.

**Where:** solver (`ai_pipeline/models/cpsat_pareto_solver.py`; consume the attention scores emitted by the predictive half).

**Expected effect.** Better regret at equal pruning ratio, or equal regret at a higher pruning ratio. Failing that, a clean negative result that links the predictive half's weakness to the solver's heuristic.
**Effort:** medium (export attention, wire into the pruning order, sweep pruning ratios).
**Risk:** medium-high. Attention ≠ criticality; the paper's attention is trained for node classification / link prediction, not for schedule makespan. With W2 (near-constant predictive performance) the attention map may be near-uniform, in which case attention-derived pruning is strictly worse than CI. Also, solver time limits (`solver_time_limit = 15.0 s`, 8 workers) mean regressions in pruning quality may be absorbed by search and be invisible at small instances.
**Validation.** Regret-versus-pruning-ratio curves against **proven unpruned optima**, crossed with ε-constraint Pareto levels, comparing attention-guided vs CI-guided at *matched* numbers of retained modes; report median and worst-case regret across the 5 Pareto targets. Include a uniform-attention null arm to check that any gain survives removal of the attention signal.

---

### P5 — Adopt the paper's reporting discipline: seed-level replication, tie-aware ranking metrics, and efficiency reporting

**What to change.** Four low-risk hygiene items, three of which are literally what Table 2 does:

1. **≥5 seeded repeats with mean ± std.** The paper reports "All models are trained for 5 times and, the mean and standard variance of test performance" (txt L885–886); the pipeline has a **single** `seed = 42` and its existing ± is across folds only (`train_universal_pipeline.py:1015`). Repeat the 10-fold LOPO across ≥5 seeds so seed variance is reported separately from fold variance — the paper's own table shows why this matters: GCN on OAG P–F L1 is `.508±.141`, an order of magnitude larger spread than HGT's `.014` on CS.
2. **Tie-aware ranking metrics on the degenerate target.** W1 means ~85% of `duration_factor` labels sit at exactly 1.0. Undiscounted accuracy-within-tolerance is then partly a property of the label distribution, and Spearman on heavily tied data is unstable (the code even guards `np.std(t) < 1e-9`, line 227). Report the **tied-pair fraction** and use a tie-corrected rank statistic (Kendall's τ-b or Spearman with average ranks) on the delay target, which is where the paper's NDCG/MRR framing transfers.
3. **A chronological split as a second protocol, not a replacement.** The 10-fold graph-level leave-one-project-out CV answers "does it transfer to an unseen project"; the paper's protocol answers "does it transfer forward in time" (train <2015 / val 2015–2016 / test 2016–2019). Running both distinguishes *project* generalisation from *temporal* generalisation, and RTE (P1) is specifically a claim about the latter.
4. **Report parameters and batch time next to scores**, as Table 2 does. This is what lets you argue that a schema or depth change bought accuracy rather than capacity — the paper's own credibility on this point comes from HGT being *both* better and smaller than HAN.

**Where:** evaluation.
**Expected effect.** Error bars that separate the sources of variance; W1 stops being laundered into a flattering accuracy number and instead becomes a reported property of the label distribution; efficiency claims become checkable.
**Effort:** low.
**Risk:** low. Main risk is runtime: 5 seeds × 10 folds × (Phase 0 + LP + FT) is a substantial multiple of the current budget — start with 5 seeds on a reduced fold count for the screening decision and reserve the full grid for the final table.
**Validation.** Rerun the existing 10-fold LOPO at ≥5 seeds and publish the variance decomposition (fold vs seed); confirm the tied-pair fraction on `duration_factor` matches the ~85% at 1.0 claim; verify that a constant predictor is *not* competitive under the tie-corrected delay ranking — if it is, that is the honest headline for W2.

---

### P6 — Attack the information ceiling at the data layer: stratify on risk profile and stop predicting a symmetric target

**What to change.** The paper's conclusion points at the right lever for a small-label regime: "whether we can **pre-train HGT to benefit tasks with scarce labels**" (txt L1377). But the binding constraint here is not the encoder — it is that the dominant DSLIB risk profiles ('standard - symmetric' 68%, 'standard - no risk' 16%) make `E[duration_factor] = 1.0` exactly for ~85% of activities, and only ~13% of activities carry genuinely informative dispersion. Concrete data/measurement changes:

1. **Stratify every reported metric by DSLIB risk profile**, and report the informative stratum separately. Aggregate R² over a target that is constant for 85% of rows is dominated by the degenerate stratum, which makes the HGT look worse than it is in the stratum that matters and makes a constant baseline look better than it is overall.
2. **Re-target to realized overrun** (actual − planned duration), which is informative on the 15% non-symmetric profiles and is not definitionally pinned to 1.0, and keep `duration_factor` as a secondary target for continuity.
3. **Balance the strata during fine-tuning**, not just the node types — the same principle HGSampling applies to node types ("keep a similar number of nodes and edges for each type", txt L622–623) applies to *label* strata: rare informative activities must not be drowned by the symmetric majority in a per-graph mean loss. The existing `asymmetric_delay_weight = 2.0` is a step in this direction but is applied to the delay magnitude only.

**Where:** data (+ evaluation for the stratified reporting).
**Expected effect.** Moves the bottleneck from architecture to label construction. Makes W1 and W5 explicit measurement facts rather than confounds, and creates at least one target on which the HGT can demonstrably beat a constant — or proves that it cannot, which is a publishable negative result.
**Effort:** medium (requires joining realized/actual durations to the planned schedule and defining the strata).
**Risk:** medium. The informative stratum may shrink to a few hundred activities, giving low statistical power and unstable fold metrics; if realized durations are unavailable for many DSLIB projects, the re-targeting collapses to the same 3-point estimates and adds nothing.
**Validation.** Report metrics per risk profile; check that a constant predictor is **not** competitive inside the informative stratum (this is the actual test of W2, and the current aggregate R² cannot pass or fail it); report stratum sizes and per-stratum confidence intervals.

---

## 3. Coverage of the known weaknesses

| Weakness | Addressed by | How completely |
|---|---|---|
| **W1** — `duration_factor` near-degenerate (~85% exactly 1.0; accuracy within 10% pre-determined by label construction) | **P5** (tie-aware ranking metrics, tied-pair fraction), **P6** (strata + re-target to realized overrun) | **Partially, and only as measurement.** No architecture can undo a target that is constant for 85% of rows. HGT offers no relabelling mechanism — P5/P6 are the ceiling of what this paper can contribute here, and they are contributions to *diagnosis*, not to accuracy. |
| **W2** — HGT close to constant baseline (R² ≈ 0.02 on delay) | **P1** (lag/RTE — the missing causal quantity), **P3** (successor-side context, FS/SS/FF separation), **P4** (sharpens the diagnosis), **P5** (variance decomposition), **P6** (tests W2 inside the informative stratum) | **Partially.** Only P1/P3 plausibly move the number, and the paper's own ablations price its components at 2% and 4% relative on a *favourable* dataset. Expect small, honestly-measured movement, not a step change. |
| **W3** — shift nodes carry almost no information; ablation shows no gain | **P3** (attention mass quantifies contribution instead of a binary ablation), **P1** (shift edges as calendar timestamps via RTE + inductive timestamp assignment), **P2** (type-balanced budgets stop starving rare types) | **Partially, and mostly as quantification.** This is the honest reading: HGSampling and RTE give better *use* of a type, but neither *creates* information. If 62/88 projects are Mon-Fri 8h with empty holiday lists, the correct outcome is a reported attention-share near the uniform floor — P3 makes that citable; it does not make shift nodes informative. |
| **W4** — SSL showed no benefit; one variant worse than from scratch | **P2** (primary), **P5** (reporting the four SSL arms rather than one) | **Directly.** This is the best-matched weakness in the set: the paper supplies both the diagnosis (uniform sampling of a heterogeneous graph yields imbalanced sub-graphs, §4.1) and the anti-leakage rule that the current zero-mask-plus-global-pool readout violates (§5.2). Whether it converts to a *gain* is uncertain; it should at least convert to a clean result. |
| **W5** — only ~13% of activities carry informative dispersion | **P6** (stratified targets and metrics), **P1** (marginally — pessimistic-case lags are where dispersion actually shows up) | **Partially.** The paper contains no noise, heteroscedasticity, or dispersion machinery whatsoever; P6 is a data-layer answer that does not require the paper at all. |

**Not addressed by any proposal:** the CP-SAT half's combinatorial guarantees (only P4 touches the solver, and it changes a heuristic, not the ε-constraint or Pareto correctness), the LP-FT/fold-isolation protocol (already sound), and the Hurdle head's structure.

---

## 4. Verdict for this project: **MEDIUM**

**Honest reason.** The paper is a genuine landmark and it is the *right* paper to have read — but for this project the reusable content is narrower than its billing, because the system **already runs `HGTConv`**. The meta-relation triplet decomposition of Eq. 3–4 is, in substance, already present (per-node-type K/Q projections + per-edge-type `W^ATT`/`W^MSG`). What the paper can still hand over is real but incremental:

- **High-confidence, near-zero-risk:** the finding that `precedes`/`uses`/`constrained_by` `edge_attr` — lag, FS/SS/FF, required quantity, calendar position — is computed by `hetero_graph_builder.py` and **never read by the network**. RTE (Eq. 6–9) is the paper's exact, principled mechanism for consuming a continuous, unbounded relative gap and generalising to unseen ones, and the paper's *inductive timestamp assignment* even tells you how to give the timestamp-less `resource`/`shift` nodes a time. This is the single most actionable item in the review, and P1's minimal variant is a small edit to the existing DAG branch.
- **Methodological, cheap, and honest:** P5 (5-seed mean ± std, tie-aware ranking, chronological split, params/batch time) and P2's fixes (the zero-mask + global-pool readout shortcut violates the paper's explicit anti-leakage rule; uniform edge-dropping is the failure HGSampling exists to prevent; the validation mask moves every epoch). These improve the *credibility* of whatever number the system reports, which for a paper about a measured negative result on SSL is worth more than a marginal accuracy gain.
- **Genuinely uncertain:** P1 and P3 moving R² on delay, and P4 moving solver regret.

**What the paper cannot help with.** (i) **W1's root cause is label construction in DSLIB**, and HGT contains no relabelling or target-design machinery — no architecture fixes a target that is constant for 85% of rows. (ii) **There is no uncertainty quantification anywhere in the paper** — no probabilistic output, no calibration, no quantile or heteroscedastic loss. The system's `uncertainty_sigma` head and its Beta-PERT Monte Carlo (and the subtle `sigma_is_hours` unit trap documented at `config.py:108-116`) get *nothing* from HGT; the encoder can only improve sigma indirectly by improving representations. (iii) **Scale mismatch.** HGT's wins are demonstrated on 178.6M nodes / 2.236B edges (txt L839–841), where structure carries the signal and the parameter-sharing argument pays for itself. PSLIB is 4,732 activities across 88 graphs — six orders of magnitude smaller — so the inductive biases HGT optimises for (web-scale sampling, billion-edge parameter budgets, meta-path discovery) have little to exploit. (iv) **The paper offers no scarce-label recipe**; "pre-train HGT to benefit tasks with scarce labels" is one sentence of future work (txt L1377), not a method — so P6 has to be designed here rather than imported. (v) **The solver half is out of scope** except through P4's attention-as-priority idea, and even that is an extension: the paper never connects attention to combinatorial optimisation.

**Bottom line.** Adopt P1 (RTE over existing edge attributes) and P2 (SSL anti-shortcut + HGSampling-style balanced masking) as the two substantive changes; run P5's reporting discipline alongside them so the results are believable either way; treat P3 and P4 as gated experiments with pre-registered kill criteria (non-uniform attention mass on shift edges; attention-guided pruning beating CI at matched ratios). Expect the honest outcome to be *better measurement and a small delay-head gain*, not a resolution of W1 or W5 — and note that the paper's own ablations (−Heter 4%, −RTE 2%) set exactly that expectation.
