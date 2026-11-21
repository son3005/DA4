# Graphormer — "Do Transformers Really Perform Bad for Graph Representation?"

Ying, Cai, Luo, Zheng, Ke, He, Shen, Liu — NeurIPS 2021 (arXiv:2106.05234v5).
Review target: STOCHASTIC MULTI-MODE RCPSP with time–cost–risk trade-off (DSLIB/PSLIB;
88 projects, 4,732 activities; PyG HGTConv predictive half + OR-Tools CP-SAT optimisation half).

---

## 1. Theme and what the paper contributes (with numbers)

Graphormer is a *standard* Transformer encoder plus three structural encodings. Its thesis is stated
flatly in the introduction: Transformer underperforms on graph leaderboards because structural
information is not encoded — "the key is to properly incorporate structural information of graphs
into the model." It then proves this empirically (NeurIPS 2021 / OGB-LSC graph-level track winner)
and theoretically (GIN/GCN/GraphSAGE and MEAN/SUM/MAX aggregation are special cases).

This is unusually well matched to the project, whose HGT already has **global** attention over task
nodes but whose only *structural* prior is a scatter-MAX over **direct predecessors** plus typed
edges. The paper's most quoted result is precisely a refutation of local/adjacency-restricted
attention.

### 1.1 The three encodings, and the ablation that prices them

| Encoding | Mechanism | Citation |
|---|---|---|
| **Centrality** | `h_i^(0) = x_i + z^-_{deg^-(v_i)} + z^+_{deg^+(v_i)}` — two learnable embedding vectors indexed by in-/out-degree, added at the **input** layer | Eq. 5, §3.1.1 |
| **Spatial** | `A_ij = (h_i W_Q)(h_j W_K)^T / sqrt(d) + b_{φ(v_i,v_j)}`, where `φ` = shortest-path distance (SPD), `-1` for disconnected; one learnable scalar per distance value, **shared across all layers** | Eq. 6, §3.1.2 |
| **Edge** | `c_ij = (1/N) Σ_n x_{e_n} (w^E_n)^T` averaged over the shortest path, added as an **attention bias** (not to node features, not to aggregation) | Eq. 7, §3.1.3 |

Ablation, PCQM4M-LSC valid MAE, 12 layers / 100K iterations (Table 5), in the order the paper adds them:

| Configuration | valid MAE | Δ |
|---|---|---|
| no encodings | 0.2276 | — |
| Laplacian PE only | 0.1483 | −34.8% |
| **SPD spatial only** | **0.1427** | −3.8% vs Laplacian PE |
| + centrality | 0.1396 | −2.2% |
| + edge encoding *via node* | 0.1328 | −4.9% |
| + edge encoding *via aggregation* | 0.1327 | −5.0% |
| + edge encoding **via attention bias (Eq. 7)** | **0.1304** | −6.6%; −42.7% vs no encodings |

Two things to note for planning: (a) SPD beats Laplacian PE, i.e. a *distance* prior beats a
*spectral* one; (b) every incremental gain is in the 2–7% relative band, so any evaluation of these
changes must be powered to see ~2% (see P6).

### 1.2 Architecture specifics worth stealing

- **[VNode]** (§3.2): one virtual node connected to every node; `h_G` is its final-layer
  representation. Virtual edges get their **own distinct** spatial-encoding scalar, because
  "the connection is not physical."
- **Pre-LN residual** (Eqs. 8–9): `h'^l = MHA(LN(h^{l-1})) + h^{l-1}`,
  `h^l = FFN(LN(h'^l)) + h'^l`. FFN inner dimension reduced **4d → d**, which
  "does not appreciably hurt the performance but significantly saves the parameters" (B.2.1).
- **Fact 1 / Appendix A.2** (the most directly usable theoretical result here): with
  `b_φ = 0` for `φ = 1` and `−∞` otherwise, `W_Q = W_K = 0`, `W_V = I`, the attention block *is*
  MEAN aggregation; SUM needs only degree centrality + FFN; **MAX** needs `W_K = e_t`, `W_Q = 0`,
  bias `T·1`, `W_V = e_t` with temperature `T` large enough to approximate hard max. Hence
  AGGREGATE–COMBINE of GIN/GCN/GraphSAGE is a special case of one Graphormer layer.
- **Fact 2**: a single Graphormer layer with *no* encodings can represent MEAN READOUT — the global
  pool already lives inside attention. The paper also reports **no over-smoothing**: "the train and
  validate error keep going down along with the growth of depth and width of models" (§4.1).
- **Appendix A.1 / Fig. 2**: 1-WL cannot distinguish two graphs whose SPD sets are
  `{0,1,1,2,2,3},{0,1,1,1,2,2}` vs `{0,1,1,2,3,3},{0,1,1,1,2,2}`. Multi-hop distance is strictly
  more discriminative than 1-hop adjacency — i.e. than any message-passing over the adjacency matrix.
- **Appendix D, explicit invitation**: "Performance improvement could be expected by leveraging
  **domain knowledge powered encodings** on particular graph datasets", and both the centrality
  measure and `φ` are left as free design choices (they demo general degree / unweighted SPD, and
  suggest e.g. L2 distance for 3D structures).

### 1.3 Local-only attention loses — the directly transferable headline

GT (Dwivedi & Bresson) restricts attention to the adjacency mask: the graph analogue of the
project's "direct predecessors only" DAG branch. The paper measures it:

- PCQM4M-LSC (Table 1): GT 0.1400 vs Graphormer 0.1234 valid MAE. GT-Wide (83.2M params) = 0.1408,
  and "we do not observe a performance gain along with the growth of parameters of GT" (§4.1).
- ZINC (Table 4): GT 0.226±0.014 vs **GraphormerSLIM 0.122±0.006** with only **489,321** parameters.
- Headline: 11.5% relative validate-MAE reduction over GIN-VN (0.1395 → 0.1234); 0.1200 test MAE with
  an ExpC ensemble, first place on the OGB-LSC graph-level track.
- Other tasks: MolPCBA AP 31.39±0.32 (best GNN 29.79±0.30); MolHIV AUC 80.51±0.53 (best GNN 79.42±1.20).

Local structure + more parameters does not recover the gap. Global attention + structural bias does.

### 1.4 Small-data guidance (relevant: 88 projects, ~54 task nodes/project)

- **Embedding dropout = 0**, because "the molecular graph is relatively small (i.e., the median of
  #atoms in each molecule is about 15), making graph property more sensitive to the embeddings of
  each node" (B.2.1). The project's ~54-node project graphs are in the same regime.
- **Attention dropout raised 0.1 → 0.3** "in both pre-training and fine-tuning to prevent the model
  from over-fitting" on MolPCBA (B.2.2). FFN dropout kept at 0.1.
- **FLAG adversarial data augmentation** (Kong et al. 2020, ref [27]) used to fight over-fitting:
  `m ∈ {1,2,3,4}` perturbation steps, step size `α`, and a FreeLB-style **projection step** with
  maximum perturbation `ε ∈ {0, 0.001, 0.01, 0.1}`. The paper stresses that "the different choices
  of hyper-parameters of FLAG … would greatly affect the performance" on the small dataset (B.2.3).
  This is an **augmentation** remedy for small graphs, not a pretraining one.
- **Tiny model under a parameter budget**: GraphormerSLIM = 12 layers, `d = 80`, 8 heads, head dim
  10, 489K params, 400K steps, weight decay 0.01 (Table 10).
- **Statistics**: all small-data numbers are "the mean of 10 independent runs with random seeds"
  (B.2.2, B.2.3), reported with ±std.
- **Pretraining metric ≠ downstream metric**: the Graphormer used for MolPCBA pretrained to
  **0.1253** valid MAE, "slightly worse than the reports in Table 1" (0.1234), yet was chosen because
  it fine-tuned better (B.2.2).
- **Pretraining does not transfer to every architecture**: fine-tuning a pretrained GIN-VN gives
  29.02±0.17 AP (MolPCBA) and 77.80±1.82 AUC (MolHIV) — *below* its own from-scratch peers — while
  Graphormer-FLAG leads both tables. SSL helps the architecture that can already exploit it.
- **Honest counterweight the authors print themselves** (Table 12, MolHIV, 41,127 graphs):
  **Morgan fingerprints + Random Forest, 230K params, 80.60±0.10 AUC**, edges out
  Graphormer-FLAG (47.0M params, 80.51±0.53). On the paper's *smallest* dataset a shallow
  non-neural model on hand-crafted features is competitive-to-better.

### 1.5 Cost caveat, and why it does not bite here

Attention is quadratic in `n` (§6, Appendix D) and "may be prohibitively expensive for large `n`."
The project's graphs average 4,732/88 ≈ **54 task nodes per project** — dense global attention is
free at this size, so the paper's main weakness is irrelevant to this application and the
SPD/centrality biases are essentially computationally costless (they add a lookup table of scalars,
not a new attention pass).

Minor reproducibility nit worth noting if the recipe is copied: §4.1 states AdamW `(β1, β2) =
(0.99, 0.999)` while Table 7 states `(0.9, 0.999)`.

---

## 2. Proposals

Each proposal lists: what to change / where it lives / expected effect / effort / risk / how it would
be validated / which of W1–W5 it addresses.

### P1 — Replace the direct-predecessor DAG branch with a bucketed SPD attention bias on task→task

**Where:** predictive.
**What to change.** Compute, inside each project DAG, a distance `φ(v_i, v_j)` for every ordered task
pair and add `b_φ` as a learnable scalar bias to the task→task attention logits, exactly Eq. 6.
Do **not** use unweighted hop count; use the schedule-domain `φ` that Appendix D explicitly invites:
bucket by **(a)** hop distance in the precedence DAG (cap at ~8, `-1` for unreachable) and
**(b)** longest-path (critical-path) length between the pair, bucketed into e.g. deciles of the
project's own total duration. Share the bias table across all HGT layers, as the paper does.
Then demote the existing scatter-MAX-over-direct-predecessors branch to an *ablation arm* rather than
a permanent component: by Fact 1 / Appendix A.2, a bias-rich attention layer can already implement
MAX aggregation over a node set (set `b_φ = 0` on the predecessor set and `−∞` off it, temperature
`T` large). If the hand-built branch still helps after P1, that is evidence that the learned attention
temperature cannot reach the hard-max regime — a useful, falsifiable finding either way.
**Implementation caveat (be honest about this).** PyG's `HGTConv` exposes no additive attention-bias
argument and no edge-feature input in its public API, so `b_φ` cannot be dropped in as an argument.
Two routes: (i) a small custom heterogeneous attention layer (~100 lines) that reproduces HGT-style
typed message passing *with* an additive bias — preferred, and cheap because `n ≈ 54`;
(ii) a cheap fallback that keeps `HGTConv` unchanged and instead widens the DAG branch from direct
predecessors to **all ancestors**, weighted by `softmax(b_φ)` over the SPD buckets — this captures
most of the argument (multi-hop structure, learnable distance prior) with a one-line change to the
existing scatter.
**Expected effect.** This is the highest-upside item. The paper's d2 measurement is that local-only
attention loses 0.1400 vs 0.1234 (PCQM4M-LSC) and 0.226 vs 0.122 (ZINC) to globally-biased attention;
adding the SPD bias alone was worth 0.2276 → 0.1427. Realistically for delay `R²` (W2, currently
~0.02) expect a *small but non-zero* shift; the value is that multi-hop critical-path context enters
in one layer instead of requiring N layers of 1-hop propagation, which is exactly what a shallow
model on 88 projects cannot afford to spend layers on.
**Effort:** medium (custom attention or widened scatter + SPD precompute per project).
**Risk:** medium — attention-bias gains in the paper are real but the largest single jump
(0.2276 → 0.1483/0.1427) came from *having any* structural prior at all, and the project already has
typed edges; the marginal gain may be inside noise. Mitigated by P6.
**Validation.** 10-fold graph-level leave-one-project-out CV, ≥3 seeds per fold. Arms: (a) current
direct-pred DAG branch; (b) SPD bias + DAG branch; (c) SPD bias, no DAG branch; (d) hop-SPD only
vs longest-path-bucketed `φ`. Report `R²` and MAE on delay and sigma, plus within-project Spearman.
Also report per-target on the W5 informative-dispersion subset (~13% of activities) separately,
because that is where any real signal must appear.
**Addresses:** W2, W5. **Does not address:** W1 (no encoding makes `E[dfac] ≡ 1` informative), W3, W4.

### P2 — Add centrality encodings to task nodes (degree + schedule-domain centrality)

**Where:** predictive.
**What to change.** Per Eq. 5, add learnable embedding vectors indexed by bucketed **in-degree and
out-degree in the precedence DAG** to the task node input, alongside the existing 18 features — before
the per-node-type Linear→LayerNorm→GELU→Dropout projection. Then extend the same mechanism to
schedule-domain centrality, which is exactly the "domain knowledge powered encoding" Appendix D
invites: **total float** bucket, **critical-path membership** (binary + on-path position), and
**resource-contention degree** (number of other activities overlapping this one on any resource,
undirected). These are `O(1)` per activity to compute from DSLIB and cost one embedding table each.
**Expected effect.** Table 5 prices centrality at 0.1427 → 0.1396 (−2.2% relative) on a graph task
where degree carries far less semantics than in a schedule; the paper calls it "indispensable."
Float and criticality are the schedule analogues of degree and are plausibly the strongest single
predictive features available for `expected_delay` — and, usefully, they are the features a shallow
baseline would use (see P6), so they must be in the model too or the comparison is unfair.
**Effort:** low (input-side change to the projection; no new layers).
**Risk:** low. Possible failure mode is redundancy with the 18 existing features, which the ablation
will show directly.
**Validation.** LOPO CV, ablation arm "features only" vs "features + centrality", ≥3 seeds. Report the
marginal `ΔR²` on delay and sigma, and check the W5 hypothesis explicitly: does the
centrality-encoder improve `R²` **specifically on the ~13% informative-dispersion activities**
(high float variance / resource contention), with no change on the 87% profile-degenerate ones? If
yes, this is a clean, reportable win that does not depend on W1.
**Addresses:** W2, W5. **Does not address:** W1, W3, W4.

### P3 — Replace one-shot mean+max pooling with a [VNode] project node

**Where:** predictive.
**What to change.** Add a single virtual **project node** connected to every task node (and, if
useful, to resource nodes), with its own edge type and — following §3.2 — its **own distinct spatial
encoding scalar** rather than a physical distance, because the connection is not physical. Read `h_G`
from that node's final-layer representation. Keep the current mean-pool / max-pool / concat-onto-every-
task-node fusion as an ablation arm. Note the paper's justification: a Graphormer layer can already
represent MEAN READOUT (Fact 2), so a *separate* late pooling module is not required — and unlike a
one-shot pool applied after N layers, a [VNode] is updated in **every** layer, so project context
flows into the cascading decoder heads throughout, not through one terminal fusion MLP.
**Secondary motivation specific to this dataset (W1).** DSLIB's dominant profiles are project-level
constants ('standard - symmetric' 68%, 'standard - no risk' 16% — 84% combined). A dedicated project
node gives the model an explicit place to represent "this project's profile ⇒ `duration_factor ≡ 1`"
as a *project-level* scalar, instead of forcing 54 activity embeddings to jointly encode a constant.
That does not create information, but it should improve calibration and stop capacity being burned on
a per-node redundancy.
**Expected effect.** Modest on point accuracy; largest on (a) sigma calibration and (b) stability of
the cascading heads, because the head cascade currently conditions on a detached global vector
produced once.
**Effort:** medium (graph construction, edge type, readout plumbing, decoder input change).
**Risk:** medium — extra parameters on 88 projects; the paper resolves exactly this class of
over-fitting risk with embedding dropout 0 / attention dropout 0.3 (P5/P6 protocol), so pair the two.
**Validation.** LOPO CV, arm "mean+max fusion" vs "[VNode] readout" vs "both". Report per-head metrics
(duration_factor, delay hurdle probability, delay magnitude, sigma) and a reliability/calibration
curve for sigma, plus parameter count — GraphormerSLIM's win at 489K params (Table 4) is the reason
to report params next to every metric.
**Addresses:** W2, partially W1 (makes the profile degeneracy explicit rather than forcing it into
per-node embeddings). **Does not address:** W3, W4, W5.

### P4 — Rebuild Phase-0 SSL: mask *structure*, not features; select checkpoints on downstream, not masked-val loss

**Where:** ssl.
**What to change.** Three separable edits, each independently citable.
1. **Change the masking unit.** Currently the 18 features of a masked node are *set to 0* (rate 0.25)
   and reconstructed with Smooth L1. But W1 says the dominant DSLIB profiles are symmetric, so a
   large fraction of nodes carry a near-**constant** feature vector; reconstructing a constant vector
   is a near-zero-information objective. That is the simplest available explanation of W4. Mask
   **structure** instead: hold out whole task nodes, task→task edges, and task→resource incidences,
   and predict structural targets that are non-degenerate by construction — SPD bucket to a held-out
   node, the node's in-/out-degree bucket, longest-path length, resource-overlap count, calendar
   density inside the activity window. This is the paper's own thesis applied to pretraining
   ("the key is to properly incorporate structural information of graphs into the model"), and
   Appendix A.1 is the argument for why these targets are more discriminative than any 1-hop
   adjacency feature.
2. **Fix checkpoint selection.** Stop early-stopping on val loss computed "from within the masked
   set" — that selects on the loss that is *most* decoupled from the downstream task, and the val
   subset is a non-representative slice of an already tiny corpus. The paper's own precedent is the
   opposite: it chose a pretrained Graphormer whose pretraining MAE (0.1253) was **worse** than the
   best reported (0.1234) because it fine-tuned better (B.2.2). Select the SSL checkpoint on the
   downstream LOPO fold metric (nested: select inside the training folds, evaluate on the held-out
   project), or drop SSL.
3. **Or replace SSL with adversarial augmentation.** The paper's actual small-graph remedy is not
   pretraining but **FLAG**: adversarial perturbation of node features, `m ∈ {1,2,3,4}` steps, step
   size `α`, and a FreeLB-style projection with maximum perturbation `ε`; combined with embedding
   dropout 0 and attention dropout 0.3. This needs no external corpus and no masked-reconstruction
   objective, and the paper explicitly reports that FLAG's hyper-parameters "greatly affect"
   small-dataset performance — so grid the `α`/`ε`/`m` triad rather than fixing it.
**Expected effect.** Either SSL starts contributing, or W4 is *explained* rather than merely
re-measured. Both are reportable. Realistically the FLAG arm (3) is the cheapest chance of a win;
the structural-masking arm (1) is the scientifically interesting one.
**Effort:** medium.
**Risk:** medium — arm (1) may simply confirm W4. That is an acceptable outcome *if* the paper
reports it as such, which requires P6's power fix.
**Validation.** Four arms under identical LOPO folds and ≥3 seeds: from-scratch; current SSL
(features→0); structural-masking SSL; from-scratch + FLAG. Report mean±std and paired per-fold
deltas. Explicitly test the paper's warning that pretraining may not transfer
(Table 2/3: fine-tuned pretrained GIN-VN at 29.02±0.17 AP / 77.80±1.82 AUC sits *below* its
from-scratch peers): include a from-scratch control for every SSL arm, and treat "SSL ≤ from-scratch"
as a live, expected possibility rather than a bug.
**Addresses:** W4 (directly), W5 (via structural targets), W1 (by removing the constant-vector
reconstruction objective that W1 makes vacuous). **Does not address:** W2 by itself, W3.

### P5 — Dissolve the shift node type into task-level scalar encodings

**Where:** data.
**What to change.** W3 records that the shift entity is near-constant (62/88 projects Mon–Fri 8h,
holiday lists usually empty) and that its ablation shows no gain. Apply the centrality-encoding
*pattern* — "a scalar attribute gets a learnable embedding added to node features" — instead of an
entity with its own node type and two edge types: delete the `shift` node type and the
`(task, constrained_by, shift)` / `(shift, rev_constrained_by, task)` edge types, and add to each
task node (a) working hours/week in the task's planned window, (b) holiday hours falling **inside**
that window, (c) window length, and (d) a small learned embedding for the project's calendar profile
id. The HGT collapses from 3 node types / 5 edge types to 2 node types / 3 edge types.
**Why this matters mechanically, not just cosmetically.** Typed heterogeneous attention splits head
capacity per relation; heads allocated to an uninformative relation are heads not modelling
precedence or resource contention. The paper's ablation logic is the same one that makes its
edge-encoding comparison meaningful — it compares *how* a signal is routed, not just whether it is
present (Table 5: via node 0.1328, via aggregation 0.1327, via attention bias 0.1304).
**Second, more interesting payoff (W5).** Holiday/calendar density *inside an activity's window* is
one of the few quantities in DSLIB that does not collapse to a project-profile constant, and it is a
plausible member of the ~13% genuinely informative-dispersion set. Routing it as a per-task scalar
encoding rather than as a shared calendar node makes it directly available as a dispersion covariate.
**Expected effect.** Likely small on delay `R²`; the honest expected effect is a **capacity and
clarity** gain (fewer parameters, fewer relation-specific head budgets wasted) plus one new candidate
feature for sigma on the informative subset.
**Effort:** low–medium (schema change in the graph builder + feature extraction; no new layers).
**Risk:** low — and it is a strictly *fewer-parameters* change, which is the right direction on
88 projects.
**Validation.** LOPO CV, arms: current 3-node/5-edge HGT vs 2-node/3-edge HGT + scalar calendar
encodings vs 2-node/3-edge HGT with the calendar features *removed*. The third arm is essential: it
separates "the shift node was useless" (already known, W3) from "the calendar *content* is useless",
which is not yet established. Report sigma `R²` on the calendar-varying subset specifically.
**Addresses:** W3, W5. **Does not address:** W1, W2 by itself, W4.

### P6 — Evaluation protocol: power the deltas, and add the shallow structural baseline the paper itself got beaten by

**Where:** evaluation.
**What to change.**
1. **≥3 seeds per fold, report mean±std**, mirroring "the mean of 10 independent runs with random
   seeds" (B.2.2/B.2.3). Every ablation gain this paper reports (0.1427 → 0.1396; 0.1396 → 0.1304) is
   in the 2–7% relative band; with 88 projects and 10 LOPO folds, single-seed per-fold numbers cannot
   resolve deltas of that size. The paper's own Table 5 is a single val-MAE column with 100K
   iterations for compute reasons — a weakness not to inherit.
2. **Paired per-fold tests** (Wilcoxon signed-rank over the 10 fold differences) for every claimed
   gain, and specifically for the two "no gain" claims in W3 (shift ablation) and W4 (SSL). Right now
   "no benefit" may be an underpowered observation rather than a fact; the paper's pretraining
   evidence (Table 2/3: pretrained GIN-VN *below* from-scratch peers; MolPCBA pretrained model worse
   at pretraining yet better downstream) shows how easily this direction is misread.
3. **Add a shallow structural baseline**, and make it a gate rather than a footnote. Table 12 of this
   paper reports **Morgan fingerprints + Random Forest, 230K params, 80.60±0.10 AUC** on MolHIV
   (41,127 graphs) beating **Graphormer-FLAG, 47.0M params, 80.51±0.53**. The papers' own authors
   printed a shallow model winning on their smallest dataset. The project must therefore fit a
   gradient-boosted / random-forest model on explicit structural features — per-activity SPD profile,
   in-/out-degree, longest-path length, total float, critical-path membership, resource-contention
   count, calendar density, project profile id — and require the HGT to beat **that**, not merely the
   constant/PERT baselines it currently beats.
4. **Report per-target, with parameter counts.** duration_factor accuracy-in-band (with the W1
   caveat stated in the table caption), delay `R²`, sigma calibration/reliability, within-project
   Spearman, median absolute error, and the skill score vs constant/PERT. Report parameter count next
   to every number, because GraphormerSLIM's 489K-parameter ZINC win (0.122±0.006) and the
   `4d → d` FFN reduction are the paper's evidence that on small graphs the small model is the
   operating point.
**Expected effect.** Does not raise accuracy by itself, but it changes what can be *claimed* about
W2–W4 — which is the binding constraint on the whole predictive half. It also produces the honest
reporting format the paper models: mean±std, 10 runs, params beside every metric.
**Effort:** low (harness change + one shallow baseline).
**Risk:** low. The main risk is discovering that the HGT does not beat the shallow baseline on the
new structural features — which is exactly the finding that should be published.
**Validation.** Self-validating: apply the new protocol retroactively to the existing W2/W3/W4
ablations and report whether the "no gain" conclusions survive the power fix.
**Addresses:** makes W2, W3, W4 verdicts testable. **Does not address:** W1 (a data problem), W5.

### W1–W5 coverage summary

| | W1 label degeneracy | W2 HGT ≈ constant | W3 shift nodes useless | W4 SSL no benefit | W5 13% informative dispersion |
|---|---|---|---|---|---|
| P1 SPD bias | ✗ | ✓ | ✗ | ✗ | ✓ |
| P2 Centrality | ✗ | ✓ | ✗ | ✗ | ✓ |
| P3 [VNode] | partial | ✓ | ✗ | ✗ | ✗ |
| P4 SSL rebuild | partial (root cause) | — | ✗ | ✓✓ | ✓ |
| P5 Shift → scalars | ✗ | — | ✓✓ | ✗ | ✓ |
| P6 Evaluation | ✗ | ✓ (testability) | ✓ (testability) | ✓ (testability) | — |

**Not addressed by any proposal: W1.** No structural encoding can make
`E[duration_factor] = 1.0` exactly informative for the 84% of activities sitting in DSLIB's
'standard - symmetric' (68%) and 'standard - no risk' (16%) profiles. That is label construction,
and the fix is data-side (re-derive `dfac` from the Risk Analysis sheet's dispersion, or change the
target from a mean to a spread/quantile). This paper offers nothing for it. P3 and P4 only stop the
model and the SSL objective from pretending that constant is signal.

---

## 3. Verdict for THIS project

**Medium.**

**Why medium and not high.** The mechanism maps onto the project's actual design gap better than
almost any other paper could: the HGT has global attention but feeds structure in only through typed
edges and a **1-hop** scatter-MAX over direct predecessors, and this paper's headline empirical
result is that exactly that kind of adjacency-restricted attention loses badly (GT 0.1400 → Graphormer
0.1234 on PCQM4M-LSC; GT 0.226 → GraphormerSLIM 0.122 on ZINC), and that SPD is more discriminative
than 1-hop structure (Appendix A.1) and beats spectral positional encodings (0.1427 vs 0.1483,
Table 5). P1 and P2 are cheap, low-risk, and citable. P6 is a genuinely valuable correction to how
the W2–W4 conclusions are drawn.

**Why not high.** Three ceilings, stated plainly:
1. **W1 sets the ceiling.** 85% of `duration_factor` labels are degenerate and 84% of activities sit
   in two symmetric DSLIB profiles. The paper is a *modelling* paper; it cannot add information to a
   constant label. Gains will land on delay and sigma, not on `duration_factor`, so the headline
   "accuracy within 10%" metric will remain largely label-determined after all six proposals.
2. **The paper's own numbers caution against the payoff.** Every ablation gain it reports is 2–7%
   relative MAE, and its Table 12 shows a 230K-parameter random forest beating a 47M-parameter
   Graphormer on the paper's smallest dataset. With 88 projects and ~54 nodes per project, that is
   the live risk, and P6 exists specifically to detect it.
3. **The paper is 4–5 orders of magnitude away in data scale.** Its small regime is 12,000 graphs
   (ZINC) — roughly 136× the project's 88 projects — and even its "small" MolHIV task uses 41,127
   graphs. Directions (embedding dropout 0, attention dropout 0.3, FLAG, tiny `d`, multi-seed
   reporting) transfer; magnitudes absolutely do not.

### What the paper CANNOT help with

- **W1 / label construction.** Zero mechanisms. Stated above.
- **The solver half — the strongest "cannot help".** There is no CP-SAT, no pruning, no
  epsilon-constraint, no multi-objective, and no mode/crashing machinery anywhere in the paper. It
  cannot improve the Pareto frontier, the crashing-mode enumeration, or the Criticality-Index-guided
  pruning. Its only lever on the solver is indirect: better `expected_delay` and
  `uncertainty_sigma` numbers parameterise the CP-SAT model, and *if* P1/P2 improve sigma calibration
  then the payoff must be realised by adding a risk axis to the epsilon-constraint frontier and
  re-measuring regret against the **proven unpruned optima**. The one tempting extrapolation —
  Appendix A.1's "SPD beats 1-WL" argument — is about *representation discriminability*, not about
  search-pruning criteria, and the paper never tests pruning; using it to justify replacing the
  Criticality Index would be extrapolation, not a citation. Do not do that.
- **Uncertainty quantification.** The paper is point regression with MAE. It says nothing about the
  project's hurdle model (probability logit + magnitude), the sigma head, or calibration. P3 and P4
  can only be expected to help empirically; there is no theory here to appeal to.
- **Cascading heads / gradient detachment / the loss cascade.** The paper has one readout and one
  regression (or classification) objective. The detached cascade `dfac → delay → sigma` is outside
  its scope entirely.
- **Any statistical guarantee at n = 88 projects.** The paper's small-data advice is empirical
  guidance from datasets ≥136× larger. Treat it as a prior over hyper-parameters, not as evidence
  that it will work here.

### Reading-order recommendation

Cheapest-first: **P6** (evaluation harness + shallow baseline — without it, nothing else can be
credited) → **P2** (centrality, input-side only) → **P5** (fewer node/edge types, fewer parameters)
→ **P4** (SSL: structural masking or the FLAG replacement) → **P1** (SPD attention bias, the
highest-upside and highest-effort item) → **P3** ([VNode], only after the regularization protocol
from P4/P5 is in place).
