# Review: *Masked Autoencoders Are Scalable Vision Learners* (He, Chen, Xie, Li, Dollár, Girshick — FAIR, arXiv:2111.06377v3)

Target system: stochastic multi-mode RCPSP with time–cost–risk trade-off; HGTConv predictive stack over
3 node types / 5 edge types on DSLIB ("PSLIB", 88 projects, 4,732 activities), CP-SAT multi-mode
time–cost trade-off with ε-constraint Pareto frontier, 10-fold leave-one-project-out CV.

This paper is a computer-vision pre-training paper. It has **no** bearing on the CP-SAT half. Its entire
relevance to this project is concentrated in **SSL Phase 0** (the masked autoencoder on task nodes) and, at
one remove, in the **decoder/detachment design** and in **how the SSL phase is validated**. That is also
where the project's own ablation says it is weakest (W4: "the SSL ablation showed no benefit; one SSL
variant was WORSE than from scratch"). That is the right entry point.

---

## 1. Theme: what the paper actually contributes

**One-sentence thesis.** MAE pre-trains by masking a *very high* fraction of input patches (75%) and
reconstructing the removed pixels, using an **asymmetric encoder–decoder** in which the encoder sees only
the visible patches and never sees mask tokens, while a **lightweight decoder** (8 blocks, width 512,
~9% of encoder FLOPs per token) receives the full token set including mask tokens and absorbs the
reconstruction-specific computation. The decoder is discarded after pre-training.

Reported headline numbers (all from the paper):

| Claim | Reported evidence |
|---|---|
| High masking ratio is optimal | 75% is best for both protocols; linear probing rises monotonically 54.6% → 73.5% from low ratio to 75%, then falls to 66.1% at 95% (Fig. 5). Fine-tuning is flat-ish over 40–80% and *all* ratios beat training from scratch (82.5%). |
| Asymmetric design = accuracy **and** speed | Encoder *without* mask tokens: 84.9 ft / 73.5 lin vs 84.2 / 59.6 *with* mask tokens — **a 14-point linear-probing drop** when mask tokens are fed to the encoder (Table 1c). FLOPs 1× vs 3.3×; wall-clock 2.8× (ViT-L, 8-block decoder), 3.7× (1-block), 3.5–4.1× (ViT-H) (Table 2). |
| Decoder depth matters **only for linear probing** | Depth 1 / 2 / 4 / 8 → lin 65.5 / 70.0 / 71.9 / 73.5, but ft 84.8 / 84.9 / 84.9 / 84.9 (Table 1a). "A reasonably deep decoder can account for the reconstruction specialization, leaving the latent representations at a more abstract level… up to 8% improvement in linear probing." |
| Reconstruction target | Per-patch normalized pixels > unnormalized (85.4 ft / 73.9 lin vs 84.9 / 73.5); PCA targets **hurt** (84.6 / 72.3) — "high-frequency components are useful"; dVAE tokens give no advantage over normalized pixels (∆≈0.0 across IN1K/COCO/ADE20K, Table 7). |
| Masking *is* the augmentation | Works with crop-only; **color jitter degrades** (84.3/71.9); "behaves decently even if using no data augmentation"; contrastive methods lose 13–28% with cropping-only. |
| Sampling strategy | Random uniform 75% (84.9/73.5) > block 50% (83.9/72.3) > block 75% (82.8/63.9) > grid 75% (84.0/66.0). Grid/block are *easier* (lower training loss, sharper reconstructions) yet give **worse representations**. |
| Long schedules keep helping | Linear probing 57.3 → 64.4 → 69.7 → 73.5 → 75.1 for 100/200/400/800/1600 epochs, with **no saturation observed at 1600**; footnote: loss on masked patches only is worth ~0.5%. |
| Linear probing is the wrong lens | MAE is *less* linearly separable than MoCo v3 (75.8 vs 77.6 lin) yet wins at every partial-fine-tuning depth; tuning **one** block lifts 73.5 → 81.0, and one MLP sub-block alone gives 79.1 (Fig. 9). |
| Transfer | COCO APbox ViT-B 50.3 vs 47.9 supervised (+2.4); ViT-L 53.3 vs 49.3 (+4.0); ADE20K ViT-L 53.6 vs 49.9 supervised (+3.7). IN1K ViT-H 86.9 (224) / 87.8 (448), "best among methods that use only ImageNet-1K data". |

**The transferable idea for this project is not "MAE on graphs."** It is the following atomic claim:
*if the masked-prediction task can be solved by cheap local extrapolation, the self-supervised phase
contributes nothing, and the paper's remedy is to make the task hard by (a) removing a large fraction of
the signal, (b) physically excluding the removed content and its tokens from the encoder, and (c) giving
the reconstruction objective a dedicated capacity that the representation does not have to carry.*

The project's Phase 0 violates all three. It masks by **setting 18 features to 0** at mask_rate 0.25,
i.e. it adds an "unmasked-looking" zero vector to the encoder's input (exactly the Table 1c failure mode),
at a ratio that is the paper's *worst* regime (Fig. 5: the lin curve is still climbing steeply at low
ratios, and this project's 25% is below the paper's whole ablated range of 40–80%), and reconstructs with
what is presumably a thin head. No wonder the ablation is flat-to-negative.

---

## 2. Concrete proposals

### P1 — Block edges at masked nodes; stop masking by zeroing features (MAE's "remove, do not token-insert")
- **What to change.** In Phase 0, do not construct a zero feature vector for a masked task node and leave
  it in the graph. Instead, mask at the *node* level: exclude masked task nodes from HGTConv message
  passing for that step (drop their features *and* their incoming/outgoing edges from the attention), and
  re-insert learned **mask tokens only in the reconstruction head**, after the encoder, with a learned
  position/type embedding. Equivalently: give a masked task node a single shared learned vector and gate
  it out of every edge type it participates in.
- **Where.** `ssl`.
- **Why (cited).** Table 1c: encoder *without* mask tokens 84.9/73.5 vs *with* mask tokens 84.2/**59.6** —
  "there is a gap between pre-training and deploying: this encoder has a large portion of mask tokens in
  its input in pre-training, which does not exist in uncorrupted images." Zeroing features is precisely a
  mask token in the encoder's input; at deployment no node is ever all-zero, so the pre-training
  distribution is off-manifold. The same table gives a 3.3× FLOP reduction and 2.8–3.7× wall-clock
  speedup as a secondary benefit, which matters because the project must run 10 folds × 88 projects.
- **Expected effect.** Removes the most likely cause of W4. Recovers an unknown but plausibly large
  fraction of the paper's 14-point gap. Cheaper SSL phase.
- **Effort.** Medium (requires touching HGTConv input construction and the readout mask).
- **Risk.** Medium: for a *DAG* the task is genuinely harder than for an image — a masked activity's
  duration is partly determined by its predecessors, so full edge-blocking may make the task
  under-determined. Mitigate by blocking only edges *into and out of* masked nodes while keeping the
  predecessor subgraph visible (see P2 for the honest version of this trade-off).
- **Validation.** A/B against the current zeroing scheme, identical folds and budget: downstream R² on
  `expected_delay`, within-project Spearman, and median absolute error. Report both the reconstruction
  loss *and* downstream metrics — per §4.3 these need not move together.

### P2 — Sweep the masking ratio up to the paper's regime, and pick it on downstream metrics, not reconstruction loss
- **What to change.** Replace the fixed `mask_rate = 0.25` with a swept, **node-level** ratio, e.g.
  {0.25, 0.40, 0.55, 0.70, 0.85}, sampled uniformly at random per step and **re-sampled every epoch**
  (the paper's "masks are different for each iteration and so they generate new training samples
  regardless of data augmentation"). Crucially, select the ratio by downstream label-side validation, not
  by masked-reconstruction loss — the paper's block/grid results show the *harder* task (higher loss,
  blurrier reconstruction) yields the *better* representation, and its grid results show the easier task
  (lower loss, sharper reconstruction) yields the worse one.
- **Where.** `ssl` (with a selection-protocol change in `evaluation`).
- **Why (cited).** Fig. 5: linear probing "accuracy increases steadily with the masking ratio until the
  sweet point: the accuracy gap is up to ∼20% (54.6% vs 73.5%)", and BERT's 15% is explicitly called out
  as too low for vision because "images… have heavy spatial redundancy". 25% is in the paper's
  clearly-suboptimal region.
- **Expected effect.** This is the single highest-leverage knob for W4. Real risk that 75% *over*-masks a
  4,732-node corpus — which is exactly why the sweep must be run rather than assumed, and why the
  selection criterion must be downstream.
- **Effort.** Low (one hyper-parameter plus a selection-procedure change; the sweep is embarrassingly
  parallel across the existing 10 folds).
- **Risk.** Low.
- **Validation.** Ratio × {zeroing, node-drop} grid; report the downstream metric curve with fold-wise
  standard error, plus training-loss curves to confirm the task stays nontrivial at each ratio. A flat
  reconstruction loss across ratios is itself the diagnostic that the task is too easy.

### P3 — Give the reconstruction its own deep/wide decoder; make the encoder's output more abstract
- **What to change.** Today the reconstruction appears to be a thin head on the HGT encoder output. Split
  it: encoder (HGTConv stack) → linear projection to a decoder width → an **8-block (or swept
  1/2/4/8) dedicated decoder** with its own parameters → per-feature reconstruction. The decoder runs
  only in Phase 0 and is discarded. In the same change, make the encoder's supervised-facing output
  deliberately lower-dimensional/abstracted (bottleneck) rather than directly the quantity being
  reconstructed.
- **Where.** `ssl` (with read-through to `predictive`).
- **Why (cited).** Table 1a: depth 1→8 buys **+8 points of linear probing** (65.5 → 73.5), and the paper's
  explanation is explicit — "the last several layers in an autoencoder are more specialized for
  reconstruction, but are less relevant for recognition. A reasonably deep decoder can account for the
  reconstruction specialization, leaving the latent representations at a more abstract level." Table 1b:
  the decoder can be narrower than the encoder; and the decoder costs only ~9% FLOPs/token, so this is
  nearly free in wall-clock.
- **Expected effect.** Improves *representational* quality (linear-probe-visible), which the project's
  current setup cannot show at all. May not move full fine-tuning much (Table 1a ft is flat) — hence the
  expected gain is concentrated in the LP-FT linear-probe stage and in the small-data folds where LP
  behavior dominates.
- **Effort.** Medium.
- **Risk.** Low.
- **Validation.** Depth/width ablation reported at **both** stages of the existing LP-FT protocol
  (linear-probe and fine-tune), per fold. If the LP stage does not improve, the decoder is not doing the
  work and the fix should be reverted rather than kept.

### P4 — Change the reconstruction target from raw features to per-target normalized residuals, and report a target ablation
- **What to change.** Do not reconstruct the 18 raw features with plain Smooth L1 on heterogeneous scales.
  Normalize the target per feature (z-score / quantile transform) and per **instance**, i.e. ask the model
  to predict the standardized deviation of a masked activity's feature vector from its project's
  (or its profile's) prior — the "normalized pixels" analogue. Ablate against: raw features; PCA/rank-k
  low-frequency targets; a discretized/binned target (the paper's token analogue).
- **Where.** `ssl` (read-through to `predictive`: the `uncertainty_sigma` head is literally a signed
  z-score, so a normalized SSL target is aligned with what the downstream head must produce).
- **Why (cited).** Table 1d: normalized pixels beat unnormalized (85.4/73.9 vs 84.9/73.5) and "this
  per-patch normalization enhances the contrast locally"; PCA targets *degrade* accuracy (84.6/72.3) with
  the explicit conclusion that "the high-frequency components are useful in our method"; Table 7 shows
  tokenization buys nothing over normalized pixels (∆ ≈ 0.0, statistically insignificant) — so do **not**
  invest in a discrete tokenizer / VQ-style target for this project.
- **Expected effect.** Modest but real; most valuable for W5, because per-instance normalization stops the
  87% of low-dispersion activities from dominating a raw-magnitude loss and forces capacity onto the
  residual structure that the 13% informative activities carry.
- **Effort.** Medium.
- **Risk.** Low–medium (quantile transforms can be unstable on 4,732 rows; verify per-fold, since
  fold-isolated standardization is already a project rule).
- **Validation.** Target ablation scored on the tail-sensitive downstream metrics already in the harness:
  `uncertainty_sigma` R² and Spearman, plus a dispersion-stratified MAE (top-13%-dispersion activities vs
  the rest) — a target change that only helps the easy majority is not an improvement.

### P5 — Stop selecting the SSL checkpoint by reconstruction loss; treat masking as the augmentation and spend the budget on schedule length
- **What to change.** (a) Abolish "train/val split taken from within the masked set, early stopping on that
  val loss" as the *selection* rule. Either (i) select the SSL checkpoint by the downstream labeled
  objective inside each CV fold (nested selection), or (ii) fix the schedule length and let the linear
  probe — not reconstruction — decide. (b) Removed: any other data-augmentation machinery intended to
  regularize SSL; the paper's evidence is that random masking *is* the augmentation. Add only the cheapest
  legitimate augmentation for a DAG (random masking + periodic re-sampling of which nodes are masked),
  and consider adding mask-sampling variants only as an ablation, expecting them to **lose**: random
  uniform is the paper's best (84.9/73.5) versus block-50% (83.9/72.3), block-75% (82.8/63.9) and
  grid-75% (84.0/66.0).
- **Where.** `ssl` + `evaluation`.
- **Why (cited).** Fig. 7: linear probing keeps improving to 1600 epochs "Indeed, we have not observed
  saturation of linear probing accuracy even at 1600 epochs", versus MoCo v3 which "saturates at 300
  epochs". Reconstruction quality is *anti*-correlated with representation quality in the sampling
  ablation. Picking a checkpoint by reconstruction loss therefore selects against the metric you care
  about. Table 1e: color jitter hurts; "role of data augmentation is mainly performed by random masking."
  Footnote 1: loss on masked patches only is worth ~+0.5% — the project already does this.
- **Expected effect.** Directly targets W4's "one SSL variant was WORSE than from scratch": a variant that
  is early-stopped on an easier-by-construction objective is being *selected* to be worse. Also removes a
  subtle leak/optimism in the reported numbers, because selecting on reconstruction loss derived from the
  same masked nodes the model is scored on is not a clean protocol.
- **Effort.** Low for (a), low for (b).
- **Risk.** Low. Cost is compute (longer SSL), which P1/P3 partly refund.
- **Validation.** Compare three selection rules (reconstruction-val early stop, fixed long schedule,
  nested downstream selection) on identical folds; also report the joint (reconstruction loss, downstream
  metric) trajectory per epoch to expose the point where they diverge.

### P6 — Add a reconstruction-gallery diagnostic (MAE Fig. 2/4 analogue) stratified by DSLIB profile, before any further SSL work
- **What to change.** For a held-out project, plot masked activity ground truth vs SSL reconstruction,
  grouped by DSLIB "Risk Analysis" profile — `standard - symmetric` (68%), `standard - no risk` (16%), and
  the informative remainder — and by whether the activity's dispersion is in the informative ~13%. Add the
  paper's zero-shot stress test: train at the selected ratio, evaluate reconstruction at 75/85/95%
  ("The predictions differ plausibly from the original images, showing that the method can generalize").
- **Where.** `evaluation` + `data` (diagnostic only; no model change).
- **Why (cited).** The paper leans on *qualitative* reconstructions (Figs. 2, 3, 4, 10, 11) as evidence that
  "the model infers missing patches to produce different, yet plausible, outputs… It makes sense of the
  gestalt of objects and scenes, which cannot be simply completed by extending lines or textures." That
  qualitative test is exactly the discriminating instrument this project lacks for W1/W5: it separates
  "the model learned cross-activity structure" from "the model re-emitted the profile prior of ~1.0."
- **Expected effect.** No accuracy gain by itself. High diagnostic value: it converts "SSL showed no
  benefit" into a named cause — trivial imputation of the symmetric prior — which then justifies P1–P5 in
  a specific order instead of by guesswork.
- **Effort.** Low.
- **Risk.** None.
- **Validation.** The check is falsifiable: if reconstructions of `standard - symmetric` activities are
  near-perfect while `no risk`/informative-dispersion activities are near-prior, the SSL task is a prior
  re-emitter and P1+P2 must both be applied before any claim of SSL value.

---

## 3. Coverage of known weaknesses

| Weakness | Addressed? | How / why not |
|---|---|---|
| **W1** — `duration_factor` ≈ 1.0 in ~85% of activities by label construction | **Partially, indirectly (P4, P6)** | The paper cannot change DSLIB's symmetric labels. But P4 stops the loss being dominated by near-zero-residual majority instances, and P6 makes the degeneracy *visible* per profile. Neither creates information that is not in the data. |
| **W2** — HGT ≈ constant baseline on `duration_factor` (R²≈0.02 on delay) | **Partially (P3, P4)** | The paper's "linear separability is not the sole metric" result (§4.3, Fig. 9: +7.5 points from tuning one block) argues for reporting partial-fine-tuning curves rather than one LP number — a cheap, honest way to show whether any nonlinear signal exists. It does not manufacture signal that isn't there. |
| **W3** — shift nodes near-uninformative | **Not addressed** | Nothing in this paper speaks to node-type ablation. Honest expectation: P1's node-level masking *might* incidentally reveal a harmful shift-node shortcut, but the paper gives no basis for claiming so. |
| **W4** — SSL ablation showed no benefit; one variant worse than from scratch | **Directly and centrally (P1, P2, P3, P5, P6)** | This is the paper's core competence: masking ratio (Fig. 5), no mask tokens in the encoder (Table 1c), decoder depth (Table 1a), target normalization (Table 1d), masking-as-augmentation and long schedules (Table 1e, Fig. 7), plus a reconstruction-quality diagnostic (Figs. 2–4). |
| **W5** — only ~13% of activities carry informative dispersion | **Partially (P4, P6)** | Per-instance normalization + dispersion-stratified error reporting focuses evaluation and loss on the informative tail. The paper's "high-frequency components are useful" (Table 1d PCA result) is the closest supporting analogy. It cannot increase the 13%. |

---

## 4. Verdict for THIS project: **MEDIUM**

**Why medium and not high.** The paper is about a *scale* regime this project does not occupy. MAE's
claims are demonstrated at 1,000-class ImageNet with ViT-L/H (304M/632M params) and 800–1600-epoch
schedules; this project has 4,732 activities and 88 graphs. The paper's own finding that the optimal
masking ratio is *surprisingly high* rests on image spatial redundancy, which does **not** transfer
one-to-one to a DAG where a masked node's value is partly implied by its predecessors — so the most
citable result (75%) is the one that most needs local re-validation. Equally, the paper's best-evidenced
downstream wins are on transfer to *dense prediction from a big corpus* (COCO +2.4/+4.0 AP, ADE20K +3.7
mIoU); this project's binding constraint is not representation quality but label degeneracy and 88
independent graphs.

**Why medium and not low.** The project's SSL phase currently sits in exactly the failure regime the paper
diagnoses and fixes, and the project's own ablation independently confirms the failure (W4). Proposals
P1, P2 and P5 are low-to-medium effort, cite specific tables/figures, and are cheap to falsify with the
existing 10-fold harness. Even a null result from P1+P2+P5 would be valuable: it would establish that SSL
has no headroom on this corpus for *architectural* reasons rather than leaving "SSL didn't help" as an
unexplained ablation line.

**What this paper CANNOT help with — state plainly.**
1. **Nothing in the optimisation half.** No guidance on CP-SAT modelling, ε-constraint Pareto frontiers,
   criticality-index pruning, or the regret-vs-proven-optimum measurement. Zero transfer.
2. **Nothing about label degeneracy (W1).** The 68% `standard - symmetric` / 16% `standard - no risk`
   profile structure is a *data* fact. MAE cannot make an exactly-1.0 target informative.
3. **Nothing about shift-node informativeness (W3)** or holiday calendars.
4. **Nothing about the stochastic/time–cost–risk coupling** — the hurdle model, the cascading decoder's
   semantics, or risk-averse mode selection.
5. **Not a licence to scale parameters.** "Scalable" here means *pre-training stays cheap while the
   encoder grows*; with 4,732 nodes the project likely cannot exploit that, and the paper itself notes
   that bigger models mainly help by reducing overfitting at large data scale. Do not read Table 3
   (86.9/87.8%) as an argument for a larger HGT on PSLIB.

**Recommended order if only some of this is done:** P6 (diagnose, ~1 day) → P1 + P2 together (removes the
mask-token-in-encoder gap and the too-easy ratio; one experiment) → P5 (fixes the selection rule that may
be actively choosing the worse checkpoint) → then, only if the LP stage moves, P3 and P4.
