# Review: *Semi-Supervised Classification with Graph Convolutional Networks*
**Kipf & Welling, ICLR 2017 (arXiv:1609.02907v4)** — read against the STOCHASTIC MULTI-MODE RCPSP / HGT + CP-SAT project.

---

## 1. Theme and what the paper actually contributes

The paper proposes the **Graph Convolutional Network (GCN)**: a layer-wise propagation rule
`H^(l+1) = σ( D̃^(-1/2) Ã D̃^(-1/2) H^(l) W^(l) )` with `Ã = A + I_N` (Eq. 2), motivated as a
first-order (K=1) truncation of a Chebyshev spectral filter (Eq. 5) plus two deliberate
simplifications: setting `λ_max ≈ 2` and collapsing the two free filter parameters into one
(Eq. 6 → Eq. 7), then rescuing the resulting `[0,2]` eigenvalue blow-up with the
**renormalization trick** `I_N + D^(-1/2)AD^(-1/2) → D̃^(-1/2)ÃD̃^(-1/2)` (Eq. 8). The payoff is
`O(|E|FC)` cost with sparse-dense matmuls, full-batch training, and — critically — a model
`f(X, A)` that **conditions on the adjacency matrix instead of adding an explicit Laplacian
regularizer** (Eq. 1), so label information is distributed over unlabeled nodes through the
architecture rather than through a loss term.

Reported numbers that matter for transfer:

| Model (Table 2) | Citeseer | Cora | Pubmed | NELL |
|---|---|---|---|---|
| LP (label propagation) | 45.3 | 68.0 | 63.0 | 26.5 |
| DeepWalk | 43.2 | 67.2 | 65.3 | 58.1 |
| ICA | 69.1 | 75.1 | 73.9 | 23.1 |
| Planetoid* | 64.7 (26s) | 75.7 (13s) | 77.2 (25s) | 61.9 (185s) |
| **GCN** | **70.3 (7s)** | **81.5 (4s)** | **79.0 (38s)** | **66.0 (48s)** |
| GCN (rand. splits) | 67.9 ± 0.5 | 80.1 ± 0.5 | 78.9 ± 0.7 | **58.4 ± 1.7** |

The **propagation-model ablation (Table 3)** is the most directly reusable artefact in the paper,
because it isolates exactly the operator choices our HGT/DAG branch makes implicitly:

| Propagation model | Citeseer | Cora | Pubmed |
|---|---|---|---|
| Chebyshev K=3 (Eq. 5) | 69.8 | 79.5 | 74.4 |
| Chebyshev K=2 | 69.6 | 81.2 | 73.8 |
| 1st-order, Eq. 6 | 68.3 | 80.0 | 77.5 |
| Single parameter, Eq. 7 | 69.3 | 79.2 | 77.4 |
| **Renormalization, Eq. 8** | **70.3** | **81.5** | **79.0** |
| 1st-order term only `D^(-1/2)AD^(-1/2)XΘ` (no self-loops) | 68.7 | 80.5 | 77.8 |
| Plain MLP `XΘ` (no graph) | 46.5 | 55.1 | 71.4 |

Two further results are load-bearing here. **Appendix A.1**: an **untrained** 3-layer GCN with
Glorot-random weights and `X = I_N` produces embeddings on Zachary's karate club "comparable to
embeddings obtained from DeepWalk, which uses a more expensive unsupervised training procedure"
— i.e. structural propagation is a *free feature extractor*. **Appendix B (Eq. 14, Fig. 5)**:
with residual connections `H^(l+1) = σ(D̃^(-1/2)ÃD̃^(-1/2)H^(l)W^(l)) + H^(l)`, best accuracy comes
at **2–3 layers**; beyond 7 layers training "can become difficult" and "overfitting can become an
issue as the number of parameters increases with model depth". Hyperparameters were 0.5 dropout,
`5e-4` L2, 16 hidden units on the citation networks, and 0.1 dropout / `1e-5` L2 / 64 units on the
much larger NELL graph. Validation protocol (Sec. 5.2): a **separate 500-example validation set**,
explicitly "we do not use the validation set labels for training."

Finally, two honesty signals. First, the `rand. splits` row shows a **~7.6-point optimism gap on
NELL** (66.0 single-split vs 58.4 ± 1.7) and 0.4–2.4 points on the citation nets — a citable
warning about single-split selection. Second, the introduction concedes that graph-based
regularization assumes "connected nodes [...] are likely to share the same label", which "might
restrict modeling capacity, as graph edges need not necessarily encode node similarity, but could
contain additional information."

**Relevance to this project:** the project's predictive half already implements the paper's
post-2017 descendants (HGTConv, typed edges, residual `h + h_prev`, per-type norms), so the paper
is not a novelty source. It *is* a high-quality source of **operator hygiene, regularization
discipline, a free structural-embedding substitute for the failed SSL stage, and evaluation
honesty**. It has no overlap whatsoever with the optimisation half.

---

## 2. Proposals

### P1 — Replace predecessor-only scatter-MAX with renormalized propagation + a *learnable* self-loop λ
**Where:** predictive.
**What to change.** The DAG residual branch currently aggregates over **direct predecessors only**
with `scatter-MAX`, projected, then mixed by a learned sigmoid gate. Replace the operator with the
paper's Eq. 8 form applied to the precedence adjacency: `Ã = A_pred + λ·I`, symmetrically
normalized `D̃^(-1/2)ÃD̃^(-1/2)`, then a linear projection — and make **λ a learned scalar per
relation type** (Eq. 11: `Ã = A + λI_N`, which the paper notes "plays a similar role as the
trade-off parameter between supervised and unsupervised loss [...] it can be learned via gradient
descent"). Keep the gate, but initialize it to favour the identity path so early training does not
inject noise. Optionally use `scatter-MEAN` under the same normalization instead of MAX: MAX
discards magnitude, and duration propagation is a *magnitude* problem (a 1-hop max over
predecessors cannot express "the max predecessor duration is 40 but it started late").
**Expected effect.** Strictly richer propagation at identical `O(|E|)` cost. Table 3 shows the
no-self-loop variant losing 1.6/1.0/1.2 points (Citeseer/Cora/Pubmed) versus renormalization, and
the naive 1st-order model losing 2.0/1.5/1.5 — the operator details the project currently treats as
incidental are worth 1–2 accuracy points in a setting with far *more* signal than ours. Recovering
even a fraction of that on `expected_delay` is the most plausible route to moving W2's R² ≈ 0.02.
**Effort:** low–medium (one branch, one normalizer buffer, one parameter).
**Risk:** low. Degree normalization on a DAG is well-defined; the only trap is projects with
degenerate precedence structure (near-empty `A_pred`), where λ·I gracefully reduces to a pure MLP —
that is a feature, not a bug.
**Validation:** 10-fold LOPO CV, 10 seeds, paired comparison on `expected_delay` (R², median abs
error, within-project Spearman, skill vs constant/PERT) and on `uncertainty_sigma`; also report the
fitted λ per edge type as a diagnostic (λ → 0 means the DAG branch is decorative).

### P2 — Delete SSL Phase 0's masked autoencoder; substitute frozen random-weight propagation embeddings
**Where:** ssl (and data/features).
**What to change.** The current Phase 0 masks task nodes by **setting features to 0** at
`mask_rate 0.25` and reconstructs the 18 features with Smooth L1, with train/val split taken *from
within the masked set* and early stopping on that val loss. Two problems the paper makes visible:
(a) zeroing is an ill-posed corruption for zero-inflated / categorical / one-hot features (0 is a
meaningful value, and a Linear→LayerNorm projection cannot distinguish "masked" from "genuinely
zero"); (b) selecting an early-stopping checkpoint on the same corrupted nodes that define the
objective is not the paper's protocol — Sec. 5.2 keeps a **disjoint** 500-node validation set and
never trains on it. Replace Phase 0 with **Appendix A.1**: run an untrained, **frozen**
random-weight multi-layer propagation (`X = I_N`-style identity or the existing 18 features,
Glorot init) over the task/resource/HGT graph and concatenate the resulting structural embeddings
to the task features. The paper's claim is that this is "comparable to embeddings obtained from
DeepWalk" at *zero* training cost. Keep the SSL stage only as an ablation arm, and if kept, use a
learned mask token instead of zeroing plus a project-disjoint validation set.
**Expected effect.** Removes a stage that W4 already shows is worthless (one variant worse than
from-scratch), recovers wall-clock, and removes a leaky early-stopping path — while still injecting
the graph-structural prior that Phase 0 was supposed to supply. Directly attacks the W4 failure.
**Effort:** low (the frozen embedder is ~20 lines; deleting Phase 0 is a subtraction).
**Risk:** low; worst case the embeddings are uninformative and the ablation shows parity with the
current baseline, which is itself a publishable negative result and costs one training run.
**Validation:** three-arm LOPO ablation — (i) from scratch, (ii) current zero-mask MAE, (iii) frozen
random-weight structural embeddings. Report mean ± SE over ≥10 seeds and the same skill score used
elsewhere. Also report masked-feature reconstruction error for zero-masking vs a learned mask token.

### P3 — Capacity control per Appendix B: cap at 2–3 layers, add first-layer L2 + dropout, tune on a nested inner split
**Where:** predictive (+ evaluation).
**What to change.** N HGTConv layers with residual is free-form today. Fix the budget to the
paper's empirical optimum — **2–3 layers** — and sweep `{1,2,3,4}` explicitly, because Fig. 5 shows
accuracy degrading past 3 and training becoming unstable past 7 *with* residuals, and the paper
attributes the degradation to the K-th-order neighbourhood growing each layer plus parameter-count
overfitting. Add the paper's regularization stack: dropout 0.5 and L2 `5e-4` on the first layer
with 16 hidden units is the small-graph setting (Cora/Citeseer/Pubmed, label rates 0.003–0.052);
NELL, which is *larger* and richer, uses 0.1 dropout / `1e-5` L2 / 64 units. With 88 project graphs
and 4,732 activities, the project sits closer to the Cora regime in graph count but closer to NELL
in edges-per-graph, so sweep both regimes. Critically, tune hyperparameters on an **inner split**
inside each training fold, not on the reported fold.
**Expected effect.** The single cheapest lever on the near-constant-baseline problem (W2) and on
seed variance: if the HGT is over-parameterised for 88 graphs, half its measurable skill is being
spent on memorising project identity. Regularization also stabilizes the SSL/fine-tune interaction
that W4 flagged.
**Effort:** low–medium (sweep, not architecture).
**Risk:** low. Risk is doing the sweep *without* the nested inner split, which would inflate the
reported number — the paper's own `rand. splits` row (58.4 ± 1.7 vs 66.0 on NELL) is the warning.
**Validation:** LOPO CV over the grid, reporting mean ± SE across seeds, plus a train-vs-test curve
by depth mirroring Fig. 5 to confirm the 2–3-layer optimum on *our* graphs.

### P4 — Shift-node hygiene: collapse 5 edge types to 4, or give shift features real content
**Where:** predictive + data.
**What to change.** The paper's NELL experiment justifies the project's edge-node trick — directed,
label-typed edges become an undirected bipartite graph with explicit relation nodes — and it pays
off handsomely (GCN 66.0 vs Planetoid 61.9, DeepWalk 58.1). But the paper also shows *why it
works*: every relation node gets "a unique one-hot representation for every relation node,
effectively resulting in a 61,278-dim sparse feature vector per node". The signal lives in the
relation node's features. Our shift nodes violate precisely this precondition (W3: 62/88 projects
are Mon–Fri 8h, holiday lists usually empty), so two shift nodes are near-identical, carry no
one-hot signal, add a node type, add two edge types, and dilute `D̃^(-1/2)` normalization by
inserting zero-information hops. Two options: **(a)** delete the shift node type and fold shift
information into edge features on the task–task / task–resource edges; or **(b)** keep it but give
it normalized, non-degenerate features (calendar-position one-hots, working-days-per-week,
effective-hours entropy) so it can carry signal. Option (a) is the smaller model; note the paper
explicitly lists "directed edges and edge features" as a current framework limitation and works
around it by *adding nodes* — so if edge features are used, they must be re-expressed as node or
message features, which the HGT already supports via edge types.
**Expected effect.** Removes a documented no-gain module (W3), cuts parameters and runtime, and
removes a normalization-diluting zero-information hop from exactly the operator P1 makes
degree-sensitive. Expect neutral-to-positive accuracy with a real efficiency win.
**Effort:** medium (edge-type plumbing, dataset re-export).
**Risk:** medium — collapsing edge types loses the ability to express precedence-vs-resource
distinctions if done carelessly; the fix is to keep `precedes` and `uses` distinct and only remove
`constrained_by` / `rev_constrained_by`.
**Validation:** LOPO ablation of the 5-edge-type graph vs the 4-edge-type graph vs a version with
enriched shift features, measuring each head plus wall-clock per epoch.

### P5 — Evaluation: report random-split variance and use a project-disjoint validation set
**Where:** evaluation.
**What to change.** Add the paper's `rand. splits` protocol. Report, for every head, both a
canonical split and the mean ± standard error over many random project-level splits / weight
initialisations, and treat a gain as real only if it exceeds ~2×SE — the paper's own NELL row shows
a 7.6-point single-split illusion. Separately, fix the SSL validation protocol: today the val set is
drawn **from within the masked set**, so the early-stopping criterion and the training objective
share nodes; the paper instead holds out 500 labeled examples and states "we do not use the
validation set labels for training." Make the SSL val set project-disjoint from the SSL train set
(e.g. hold out whole projects), and never let the reported fold's projects appear in either.
**Expected effect.** Converts W2's "close to constant baseline" from an anecdote into a
**quantified, defensible statement** (e.g. "HGT beats constant by X ± SE on `expected_delay`, which
is/is not significant"), and removes a plausible source of the W4 anomaly where an SSL variant
scored *worse* than from-scratch after early stopping on a non-independent signal. It also gives the
solver half a defensible uncertainty band: regret numbers should be reported over folds, not point
estimates.
**Effort:** low.
**Risk:** low; the only cost is compute for repeated seeds.
**Validation:** itself — rerun the existing headline table in both protocols and publish both
columns; the delta is the finding.

### P6 — Graph-Laplacian smoothing of the dispersion target, restricted to precedence edges
**Where:** predictive (loss) + evaluation.
**What to change.** W5 says only ~13% of activities carry genuinely informative dispersion. The
paper's Eq. 1 offers a principled semi-supervised response: add
`L_reg = λ · f(X)ᵀ Δ f(X) = λ · Σ_{i,j} A_ij ‖f(X_i) − f(X_j)‖²` over the `uncertainty_sigma` head,
so uncertainty is smoothed across the graph and the 87% weakly-informative activities propagate
their neighbours' dispersion information instead of contributing pure label noise. The paper's own
caveat tells us **which edges to use**: "graph edges need not necessarily encode node similarity,
but could contain additional information" — so apply smoothing to `precedes` edges (adjacent
activities plausibly share risk profile) and deliberately **exclude** shift and purely
resource-binding edges, which encode constraint, not similarity. Optionally add a λ trade-off tuned
by the inner split, mirroring `L = L0 + λ·Lreg`.
**Expected effect.** This is the only proposal here that attacks the *information* problem rather
than the architecture: it lets the uninformative 87% participate as unlabeled nodes (the paper's
core semi-supervised thesis, Sec. 1 and Sec. 3) instead of being discarded or memorised. If it
works, `uncertainty_sigma` gains real skill; if not, it cleanly confirms W5 is a data ceiling.
**Effort:** medium (one auxiliary loss term, edge-mask construction).
**Risk:** medium — over-smoothing could flatten σ across a chain and destroy the high-dispersion
13% signal; mitigate by masking the Laplacian term on activities already flagged as informative,
and monitor per-project σ variance before/after.
**Validation:** LOPO ablation with/without the Laplacian term at λ ∈ {0, 1e-4, 1e-3, 1e-2};
measure `uncertainty_sigma` R², calibration (does predicted σ cover realised delays?),
within-project Spearman, and the W5 statistic (fraction of activities with informative dispersion)
as a check that smoothing is not erasing it.

---

## 3. Coverage of the known weaknesses

| Weakness | Addressed by | Honest assessment |
|---|---|---|
| **W1** — `duration_factor` degenerate, 85% exactly 1.0 by label construction | **none** | Label construction in DSLIB's symmetric profiles is upstream of every proposal here. P6 changes how the *dispersion* label is smoothed, not how `duration_factor` is built. The paper has no leverage. |
| **W2** — HGT ≈ constant baseline on `duration_factor` (R² ≈ 0.02 on delay) | **P1, P3, P5, P6** (P2 auxiliary) | P1/P3 are genuine architecture/hygiene levers worth ~1–2 points in the paper's own ablations; P5 makes any gain statistically legible; P6 tries to move the *information* floor. But none of them guarantees a large jump, and P5 may well show the honest answer is "no significant gain". |
| **W3** — shift nodes carry almost no information | **P4** | Directly targeted. The paper supplies both the justification for edge-nodes (NELL) and the precondition we fail (relation nodes need informative features). |
| **W4** — SSL ablation showed no benefit; one variant worse than from scratch | **P2, P3, P5** | P2 removes the stage and replaces it with a zero-cost structural prior; P5 explains a plausible mechanism (val drawn from the masked set → early stopping on a non-independent signal). |
| **W5** — only ~13% of activities carry informative dispersion | **P6** (P5 for honest reporting) | P6 is the only structural response; the paper's semi-supervised framing is genuinely apt here, since the uninformative activities are exactly the "unlabeled" nodes of Sec. 3. |

**Not addressed by any proposal:** the multi-mode crashing structure, the ε-constraint Pareto
frontier, Criticality-Index-guided mode pruning, and the regret-vs-proven-optimum metric. Nothing
in this paper touches them (see §4).

---

## 4. Verdict for THIS project: **MEDIUM**

**Why medium, not high.** The paper is a 2017 *transductive node-classification* method for
citation networks and one knowledge graph — 2,708–19,717 nodes, bag-of-words features of dimension
500–3,703, label rates 0.001–0.052, three-to-210 classes, cross-entropy loss. Our task is
*regression* on 88 small graphs with a cascading hurdle/linear decoder and a graph-level
leave-one-project-out protocol. The project has already absorbed the GCN lineage (HGTConv, residual
`h + h_prev` = the paper's Eq. 14, per-node-type normalization, typed edges = the paper's NELL
bipartite trick), so there is no architectural novelty left to import. The realistic upside is
**hygiene-grade**: a better-conditioned DAG operator (P1), a capacity/regularization sweep (P3), a
free structural embedding replacing a failed SSL phase (P2), a documented no-gain module removed
(P4), an honest evaluation protocol (P5), and one information-theoretic experiment (P6). That is a
solid, low-risk, mostly-cheap improvement package — but it is unlikely to be the source of a
headline result, and it cannot touch the two biggest constraints (W1's label degeneracy and W5's
13% informative fraction), which are data properties.

**Why not low.** Unlike most papers one could hand this project, every proposal here is bounded,
implementable against the existing PyG code, and anchored in a published ablation with numbers
(Table 3 for the operator, Fig. 5 for depth, Appendix A.1 for the free embeddings, Sec. 5.2 for the
validation protocol, Table 2's `rand. splits` for evaluation honesty). P5 in particular has a real
chance of *changing the project's conclusions* rather than its accuracy — if the HGT's apparent
edge over the constant baseline vanishes once random-split SE is reported, that reframes the paper.

**What the paper CANNOT help with — full list:**
1. **No scheduling content at all.** No RCPSP, no multi-mode, no crashing, no resources, no
   calendars, no time-cost trade-off, no critical path, no makespan, no precedence-feasibility.
2. **No stochasticity.** Deterministic `f(X, A)` and cross-entropy; no 3-point (optimistic /
   most-probable / pessimistic) estimates, no distributions, no σ targets, no risk analysis sheet
   semantics. It cannot validate or improve the `uncertainty_sigma` head's *meaning*, only its
   smoothness (P6).
3. **No multi-objective or constrained optimisation.** CP-SAT, ε-constraint Pareto frontiers,
   Criticality-Index pruning, and regret-vs-proven-optimum are entirely outside its scope. The
   solver half of the project gets **zero** benefit.
4. **No transductive→inductive guidance.** The paper trains one model on one fixed graph and
   evaluates nodes in that same graph; it never demonstrates cross-graph generalisation (Planetoid's
   inductive variant appears only as a baseline). Our leave-one-project-out protocol is exactly the
   case the paper does not study, so it offers no theory, bound, or diagnostic for it — beyond
   recommending honest resampling (P5).
5. **No treatment of heterogeneous node/edge types.** It is single node type / single edge type;
   the HGT's 3 node types and 5 edge types come from elsewhere. The paper's typed-edge contribution
   is only the NELL edge-node workaround, and its `A_ij = 1` binarization discards edge weights —
   so it cannot advise on typed message passing beyond "give the relation node informative
   features" (which is our P4).
6. **No guidance on hurdle/cascading decoders or gradient detachment between heads** — the
   paper's output is a row-wise softmax with a single cross-entropy loss (Eq. 10).
7. **No calibration, tolerance-band, or skill-score methodology.** Its metric is classification
   accuracy in percent; nothing transfers to "accuracy within 10%", skill score vs constant/PERT,
   or within-project Spearman.
