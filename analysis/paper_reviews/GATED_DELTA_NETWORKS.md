# GATED DELTA NETWORKS — review for the Stochastic Multi-Mode RCPSP / HGT system

**Paper:** *Gated Delta Networks: Improving Mamba2 with Delta Rule* (Yang, Kautz, Hatamizadeh), ICLR 2025, arXiv:2412.06464v3. Code: `NVlabs/GatedDeltaNet`; kernels in FLA (`fla/ops/generalized_delta_rule`).

---

## 1. Theme / what the paper contributes

The paper is a **sequence-mixer** architecture paper, not a scheduling paper. Its contribution is a *memory-update rule* plus a *hardware-efficient training algorithm* for it.

**(a) The rule (Eq. 10, §3.1, p. 4).** A bounded matrix state `S_t ∈ R^{d_v×d_k}` is updated by

```
S_t = S_{t-1} ( α_t (I − β_t k_t k_tᵀ) ) + β_t v_t k_tᵀ
```

Two data-dependent scalars per step: **α_t ∈ (0,1)** (decay / erase) and **β_t ∈ (0,1)** (write strength; footnote 2 on p. 3 notes β_t ∈ (0,2) is admissible to allow negative eigenvalues, citing Grazzi et al. 2024 / Siems et al. 2025). The paper's framing is that the two prior families are each half-blind: **Mamba2** (`S_t = α_t S_{t−1} + v_t k_tᵀ`) decays *all* key–value associations uniformly, so "if the model needs to forget a specific key–value association, all key–value associations are equally forgotten" (p. 2); **DeltaNet** (`S_t = S_{t−1}(I − β_t k_t k_tᵀ) + β_t v_t k_tᵀ`) replaces one association precisely but "lacks the ability to rapidly clear outdated or irrelevant information, especially during context switches" (p. 2). The gated delta rule does both: α_t → 0 clears memory fast, α_t → 1 reduces to the pure delta rule (p. 2).

**(b) Why it should work — the online-learning reading (Table 1, p. 5).** Each architecture is the closed-form solution of an online objective. DeltaNet is one-step SGD on the regression loss `L(S_t) = ½‖S_t k_t − v_t‖²`, with **β_t as an adaptive learning rate**; the gated version is the same SGD with an **adaptive weight decay α_t** (explicitly connected to Krogh & Hertz 1991 and to Titans). The Gated DeltaNet objective is

```
‖S_t − α_t S_{t−1}‖_F² − 2⟨S_t k_t, β_t (v_t − α_t S_{t−1} k_t)⟩
```

This is the paper's most transferable *idea*, independent of language modelling: **the write is proportional to the prediction error `(v_t − α_t S_{t−1} k_t)`** — if the memory already predicts the observation, β·error ≈ 0 and nothing is written; if the observation is new, it is written in. That is a principled, error-gated update, and it is not what an ordinary MLP head or a scatter-MAX aggregator does.

**(c) The algorithm (§3.3, p. 6).** Naive forms are not GPU-friendly. The paper extends Yang et al. (2024b)'s chunkwise/WY/UT-transform derivation to include gating: `Ũ_[t] = [I + strictLower(diag(β)(Γ ⊙ K Kᵀ))]^{−1} diag(β) V`, then `S_[t+1] = γ̃ S_[t] + (Ũ − W̃ S_[t]ᵀ)ᵀ K̃`, `O_[t] = Q̃ S_[t]ᵀ + (QKᵀ ⊙ M)(Ũ − W̃ S_[t]ᵀ)`. Matmul-only, linear-time, chunk-parallel — i.e. **the rule is trainable at the scale of the actual model, not just a toy recurrence.**

**(d) The evidence.** 1.3B / 100B tokens of FineWeb-Edu, identical recipe (AdamW, lr 4e-4, wd 0.1, clip 1.0, 4K train length, SWA window 2K for hybrids; p. 6):

| Claim | Numbers (1.3B) |
|---|---|
| Better LM than the closest baselines | Wiki ppl **16.42** (Gated DeltaNet) vs 16.56 (Mamba2), 17.71 (DeltaNet), 17.92 (Mamba) — Table 3, p. 7 |
| Better commonsense | Avg **55.32** vs 54.89 (Mamba2), 52.14 (DeltaNet), 54.00 (Samba) |
| Better real-world retrieval | Avg **30.6** vs 29.8 (Mamba2), 26.2 (DeltaNet) — Table 4, p. 7 |
| LongBench (Table 5, p. 9) | Avg **16.6** vs 13.5 (Mamba2); the gains concentrate in **Code 18.7 vs 17.9**, **SSM 23.0 vs 8.4**, **TRC 30.0 vs 13.0** — the paper attributes this to "retrieval, in-context learning, and state tracking" |
| Hybrids help, order matters | H1 (GatedDeltaNet+SWA) 56.40, H2 56.18 avg commonsense; Table S.2 (p. 22) Mamba2+GatedDeltaNet+SWA = 48.73 vs 47.88/47.54/47.92 for other orders |
| Cost | "essentially the same throughput as DeltaNet", marginally below Mamba2 (2–3K tok/s), single H100 — §4, p. 8, Fig. 3 |

**The regime decomposition (Table 2, p. 5 — S-NIAH) is the sharpest result for a systems audience:** on *retention* (S-NIAH-1, synthetic) decay hurts — DeltaNet 97–99% at all lengths, Mamba2 collapses from 99.2 (1K) to 65.4 (4K) to 30.4 (8K); on *filtering* (S-NIAH-2, real essay context) the gate is what saves you — DeltaNet collapses (98.4 → 18.6 → 14.4 at 1K/4K/8K) while Gated DeltaNet holds 100.0/92.2/29.6; on *pattern memorization* (S-NIAH-3, UUIDs) the delta rule is what saves you — 86.6/84.2/27.6 vs Mamba2 64.4/47.6/**4.6**. Three failure modes, three different mechanisms, one aggregate number hides all of it.

**Ablations that are directly portable (Table S.1, p. 22; 400M/15B):** reference row 27.35 ppl / 47.26 acc; **w/ naive Delta Rule** (no gate) 30.87 / 45.12; **w/o Short Conv** 28.95 / 46.16; **w/o Output Gate** 29.12 / 45.46; **w/o Output Norm** 27.55 / 47.07 (marginal); **L2-norm & SiLU** best of the normalization/feature-map grid (L1&ReLU 30.79/45.92); head dim 128 chosen as the efficiency/accuracy knee (256 gives 27.13/47.38, marginal). Section B.2 concludes "both the short convolution and output gate are crucial… L2 normalization to be essential… SiLU consistently outperformed".

---

## 2. Concrete proposals

Mapping to the system: the paper has **no** contact with CP-SAT, stochastic RCPSP, multi-mode crashing, resource calendars, or 3-point estimates. What it offers is (i) a better *sequence/propagation* mechanism for the DAG branch and (ii) an *error-gated update* formalism that can be re-read as a target-construction and loss-design device for the Risk Analysis sheet. Proposals below are ordered by expected value.

---

### P1 — Replace the 1-hop scatter-MAX DAG branch with a topological gated-delta path-state

**What to change.** The current DAG residual branch does `scatter-MAX over DIRECT PREDECESSORS ONLY`, projects, and mixes through a learned sigmoid gate. A topological order of the activity DAG is a well-defined sequence (the same structure the paper assumes for token order), so maintain one state `S_t ∈ R^{d×d}` per project and scan it in topological order:

```
k_t = W_k h_t,  v_t = W_v h_t,  q_t = W_q h_t
α_t = σ(w_α · h_t),  β_t = σ(w_β · h_t)          # per-activity, data-dependent
S_t = S_{t-1} ( α_t (I − β_t k_t k_tᵀ) ) + β_t v_t k_tᵀ      # Eq. 10
o_t = S_t q_t   →  Linear → add into h_t (reuse the existing residual gate)
```

Chunk by topological level (chunk size 8–32) and use the chunkwise WY form (Ũ, W̃, Γ) so the scan is matmuls, not a Python loop — this is the one place where the paper's §3.3 algorithm is load-bearing for feasibility. Keep L2 norm on k and q and a short conv over the level-ordered sequence (see P6). To be explicit about depth: a single `S` shared across the whole project gives unbounded receptive field in one layer; a per-layer `S` gives the paper's stacked-recurrence behaviour.

**Where:** predictive (DAG residual branch), replacing/augmenting the scatter-MAX + sigmoid gate.

**Expected effect.** The system's own ledger says the DAG branch's job — propagating delay/uncertainty along chains — is exactly the job at which the HGT is at chance (W2: R² ≈ 0.02 on delay). A 1-hop MAX cannot see depth ≥ 2 at all; a state-based scan can. The paper's own evidence that this class of mechanism wins specifically on **state tracking** (LongBench SSM 23.0 vs 8.4 for Mamba2) and **associative recall** (S-NIAH-3 8K: 27.6 vs 4.6) is the right evidence class for chain-delay propagation. Realistic goal: first configuration in this project to beat the constant baseline on `expected_delay` by a non-trivial margin, and better within-project Spearman on deep chains. Do **not** expect it to fix `duration_factor` (see P3, W1).

**Effort:** high (new scan kernel/vectorised chunked scan + 10-fold CV re-runs).
**Risk:** medium-high. Three real hazards: (i) N=88 projects / 4,732 nodes is tiny next to the paper's 100B tokens — every added parameter is a licence to overfit; (ii) topological order among *independent* activities in the same level is arbitrary, so the "sequence" has no semantics there (fix: run the scan level-synchronously, so no intra-level order dependence); (iii) the paper's own caution (p. 8) that mechanism differences shrink when the data does not contain the structure being exploited.
**Validation.** Four-way ablation mirroring Table S.1 and Table 1: (a) current scatter-MAX, (b) **decay-only** (drop `I − β k kᵀ`, i.e. Mamba2-style), (c) **delta-only** (α ≡ 1), (d) gated (Eq. 10). Report leave-one-project-out R², skill score, within-project Spearman, median abs error on `expected_delay` and `uncertainty_sigma`. Add a synthetic propagation probe (analogue of S-NIAH passkey): inject a known delay at a root activity, measure recovery at depth 5/10 — this isolates propagation from everything else and will show the effect long before end-metric noise resolves on 88 projects.

**Addresses:** W2 (directly), W5 (indirectly — gives the informative-dispersion minority a dedicated pathway), W4 (indirectly). Does not address W1 or W3.

---

### P2 — Fix Phase 0: masked-autoencoding of *keys* is the wrong SSL task; use key-preserving / value-masked associative recall with the delta-rule error-correction loss

**What to change.** Phase 0 currently masks task nodes by **setting features to 0** (mask_rate 0.25) and reconstructs all 18 features with Smooth L1, with the train/val split taken **from within the masked set** and early stopping on that val loss. Setting features to 0 destroys the *key* as well as the *value*, so the pretext task is an autoencoder over a corrupted node — and W4 says it delivered no benefit (one variant worse than from scratch). Re-specify it as the paper's actual setting: a key–value associative memory. Keep the key (the activity's non-masked context + its graph position) and mask only the **value** (`v_t` = the Risk Analysis triple / risk profile), then require recall through the state: `Ŝ_t q_t` must recover `v_t`. Train with the Table 1 (row 5) objective, `‖S_t − α_t S_{t−1}‖_F² − 2⟨S_t k_t, β_t(v_t − α_t S_{t−1} k_t)⟩`, i.e. error-corrective Smooth L1 on the *residual* rather than on the raw feature. Fix the split: hold out **projects** (not masked nodes) for Phase-0 early stopping, matching the leave-one-project-out protocol of the downstream CV, so the SSL val loss is not a within-project interpolation of the same distribution it early-stops on.

**Where:** ssl (Phase 0 pretext task + loss + early-stopping split).

**Expected effect.** The paper's three S-NIAH regimes are exactly a diagnostic of *which* preprocessing destroys which capability: value-masking with the key present is S-NIAH; key-and-value masking is a reconstruction task with no retrieval structure. Delta/gated models hold up on value-recall (S-NIAH-2/3: 92.2 / 84.2 at 4K) while collapsing on nothing-recall (DeltaNet 18.6 / 22.4 at 4K on the same tasks). If the current SSL gives no gain because it is teaching the wrong thing, this is the cheapest high-upside repair; and because the new objective *is* the downstream objective's mechanism, Phase 0 becomes a warm start for P1's state rather than a generic denoiser.

**Effort:** medium (relabelling + new loss + split change; the encoder is unchanged).
**Risk:** medium. Value-only masking may be *too easy* at 25% (the state can interpolate from neighbours); tune mask rate and report the SSL "skill" as an associative-recall accuracy at several sequence depths, S-NIAH-style, so an uninformative pretext task is detected rather than assumed.
**Validation.** Re-run the existing SSL-vs-scratch and SSL-variant comparison, but score Phase-0 itself with a depth-bucketed recall metric; then check downstream leave-one-project-out R²/skill. A reliable outcome either way: if the new pretext task still gives no downstream gain, W4 is confirmed as data-scale, not task-design, and that is worth knowing before spending on more SSL.

**Addresses:** W4 (directly), W5 (indirectly — recall is only strained on the informative minority), W2 (indirectly). Not W1, not W3.

---

### P3 — Re-define the duration target using the paper's `(v, β)` error-correction form so symmetric profiles stop dominating the loss

**What to change.** W1 says ~85% of activities have `E[duration_factor] = 1.0` exactly because DSLIB's dominant profiles are symmetric around the planned duration, so the "within 10%" accuracy metric is largely label-constructed. The paper's rule says the written value is a **convex blend of the new observation and the old prediction**, `v_new = β v_t + (1 − β) S_{t−1} k_t`, with `β` the credibility/learning-rate of the new observation, and the loss is driven by the residual `(v_t − α_t S_{t−1} k_t)`. Instantiate that on DSLIB directly:

- Let `v_t` be the Risk-Analysis "new observation" (e.g. the optimistic/pessimistic deviations, or the realised delay when available) and let `S_{t−1} k_t` be the planned-duration prediction.
- Derive a **profile-level β** from the Risk Analysis sheet (spread, skew, profile label) — symmetric profiles get β ≈ 0 by construction; asymmetric ones get β > 0.
- Train the `duration_factor` head to predict **both** the write value and the write strength (two heads, or a β-conditioned mixture), under the Table 1 error-correction objective instead of plain Smooth L1 on a z-scored scalar.

This makes the degenerate 84% contribute ≈ zero gradient *by the model's own construction* rather than by post-hoc reweighting, and it gives the 13% informative activities (W5) the whole capacity budget.

**Where:** data (target/label construction from the Risk Analysis sheet) + predictive (loss and head).

**Expected effect.** W1's root cause is label construction — no architecture fixes it — but this proposal makes the reported metric honest and the optimisation problem well-posed: `R²`/skill computed on a target where 85% of the variance is a constant is a near-useless statistic for the delay/duration heads. A β-weighted target also produces a *calibration* output (predicted credibility of the update) that the solver can consume (see P4). Realistic expectation: better skill on the asymmetric stratum, and a defensible explanation for the rest.

**Effort:** medium (relabelling pipeline + loss; no new architecture).
**Risk:** medium. β must be derived from fields that exist in the sheet and must not leak the target; if β is derived from the same triple used to build `v_t`, the head can trivially recover it — construct β from profile/spread metadata and `v_t` from the point estimates, and verify with a leakage check (shuffle test).
**Validation.** Report metrics **stratified** by profile and by spread magnitude (see P5), plus a β-vs-realised-error calibration curve. Re-run the full 10-fold leave-one-project-out CV; the falsifiable claim is "skill on the informative stratum improves while the degenerate stratum is untouched".

**Addresses:** W1 (the operational mitigation), W5 (directly). Not W3; W2 only insofar as a better-conditioned target is easier to fit.

---

### P4 — Reuse the learned `α, β` gates as risk-criticality weights for CP-SAT mode pruning

**What to change.** The solver currently prunes mode alternatives using the **Criticality Index**, then measures regret against **proven unpruned optima**. After P1/P3, each activity carries learned `α_t` (how much accumulated path risk it clears) and `β_t` (how much new risk it writes). Both are per-activity, cheap, and derived from the same graph/feature context the solver's activity set is built from. Use `(1 − α_t)·β_t` (write-sensitivity) as the pruning key instead of, or combined with, CI: rank alternatives by predicted risk-sensitivity and keep the top-k the same way, and/or non-uniformly allocate the epsilon-constraint grid points where predicted time–cost curvature is highest rather than on a uniform epsilon sweep.

**Where:** solver (mode pruning / epsilon-constraint grid).

**Expected effect.** Better regret-per-unit-time at equal keep-ratio, and a risk-aware rather than purely topological pruning order. This is a *hypothesis* — the paper contributes the gate semantics (write strength / erase rate as learned importance), not any CP-SAT insight — but it is unusually cheap to falsify because the project already has proven unpruned optima.

**Effort:** medium (export α/β per activity, wire into the pruning heuristic + grid; reruns).
**Risk:** medium-high. Two failure modes: α/β may be near-constant across activities (exactly the W1/W5 regime), making the ranking no better than CI; and pruned alternatives must never remove the mode that is optimal in the *stochastic* sense — the regret metric will catch this, but only if the keep-ratio and the frontier definition are held fixed across arms.
**Validation.** Same instances, same keep-ratio, same time budget: compare CI-pruning vs (1−α)β-pruning vs (1−α)β+CI on (i) regret vs proven optimum, (ii) fraction of the true Pareto frontier recovered, (iii) nodes/conflicts explored. Add a null arm with α, β **shuffled across activities** to rule out the ranking being an artifact of any scalar field.

**Addresses:** W5 (indirectly — value only exists if dispersion-aware features exist). None of W1–W4 directly.

---

### P5 — Adopt the paper's regime decomposition as the evaluation protocol: stratify, and plot skill vs chain depth

**What to change.** Replace the single aggregate skill score with the paper's three-regime table shape (Table 2) plus its length-extrapolation curve shape (Fig. 2). Two axes:

1. **Regime (capability) strata:** (a) `standard - symmetric` / `standard - no risk` activities (the ~84% degenerate population); (b) dispersion-bearing asymmetric activities (~13%, W5); (c) shift-constrained vs unconstrained. Report skill score, R², tolerance-band accuracy, within-project Spearman and median abs error **per stratum**, not pooled — the pooled number currently mixes a stratum where the answer is predetermined (W1) with the only stratum where the model can show skill.
2. **Depth extrapolation:** bucket by longest-predecessor-chain length (equivalently: by topological depth), train on truncated sub-paths (chains ≤ 8) and evaluate on full-depth chains. This is the paper's train-at-4K / test-at-20K protocol (Fig. 2: six long-context benchmarks, perplexity vs length; "Gated DeltaNet exhibits relatively more robust performance"). It converts "does the model propagate delay?" from a pooled-R² question into a readable curve, and it is the metric that will decide whether P1 or P2 worked long before pooled R² moves on 88 projects.

Also report the **rule ablation table** in the paper's own format (naive/decay/delta/gated, Table 1 + Table S.1) rather than only present-vs-absent ablations.

**Where:** evaluation.

**Expected effect.** Immediately changes conclusions rather than scores: it will likely show that the near-constant HGT (W2) is partly a pooling artifact and will show *where* the residual headroom actually is. It also makes the W1 caveat a table row instead of a footnote.

**Effort:** low.
**Risk:** low. Main risk is small per-stratum n (13% of 4,732 ≈ 615 activities; 88 projects) — report bootstrap CIs over the leave-one-project-out folds rather than point estimates, and state the n behind each cell.
**Validation.** Re-run existing 10-fold CV with stratified metrics; publish the per-stratum table alongside the pooled row and check that every reported gain is bootstrappable.

**Addresses:** W1 (makes it visible and quantifies the degenerate share), W2 (localises the failure), W5 (isolates the informative stratum). Not W3 (that stratum already shows null-by-construction).

---

### P6 — Port the three cheap, measured block components: short conv, output gate, L2-normalised q/k

**What to change.** The current per-node projection is Linear→LayerNorm→GELU→Dropout, and the readout is a fusion MLP; there is no short convolution and no output gate. Table S.1 measured both at 400M/15B: removing the **output gate** costs 1.8 avg accuracy points (47.26 → 45.46) and 1.77 ppl, removing **short conv** costs 1.1 points (→ 46.16) and 1.60 ppl, and the paper calls both "crucial" (§B.2). Add, on the level-ordered task sequence and on the P1 state paths: a depthwise short conv (kernel 3–4) before the nonlinearity; an **output gate** `SiLU(W_g h) ⊙ Norm(state-output)`; and **L2-normalise k and q** in the state path (the paper: "L2 normalization to be essential", and the ablation grid shows L1 variants at 30.18–30.79 ppl vs L2 at 27.58–27.67). Keep LayerNorm where it is.

**Where:** predictive (task encoder block + readout).

**Expected effect.** A modest but measured, published-as-ablation-backed improvement in the encoder, independent of difficulty. It is the lowest-risk item here because the paper reports the exact deltas for exactly these three components with everything else controlled.
**Effort:** low-medium.
**Risk:** low (three small, removable components). Caveat: the paper's deltas come from a 400M/15B LM run; the sign should transfer, the magnitude will not.
**Validation.** Component-wise ablation in the project's own CV: baseline / +short conv / +output gate / +L2 on k,q / all three, with the W1-degenerate stratum reported separately (P5) so none of the gain is credited to the label-degenerate majority.

**Addresses:** W2 (plausibly, modestly), W4 (as a diagnostic — if a better encoder still gives no SSL gain, W4 is data-scale). Not W1, W3, W5.

---

## 3. Coverage summary across W1–W5

| Proposal | W1 dfac degeneracy | W2 HGT ≈ constant | W3 shift nodes empty | W4 SSL no benefit | W5 13% dispersion |
|---|---|---|---|---|---|
| P1 topological gated-delta path-state | no | **yes** | no | indirect | indirect |
| P2 SSL = key-preserving value recall + error-correction loss | no | indirect | no | **yes** | indirect |
| P3 `(v, β)` target from Risk Analysis sheet | **yes (mitigation)** | indirect | no | no | **yes** |
| P4 α/β as CP-SAT pruning weights | no | no | no | no | indirect |
| P5 regime-stratified + depth-extrapolation evaluation | **yes (visibility)** | **yes (localise)** | no | indirect | **yes** |
| P6 short conv / output gate / L2 q,k | no | yes (modest) | no | diagnostic | no |

**What this paper cannot help with — and must not be claimed to:**

- **W1's root cause is unfixable by architecture.** The degeneracy lives in DSLIB's profile distribution (68% `standard - symmetric` + 16% `standard - no risk`). The paper offers no label-construction device for that; P3 only reweights and makes the metric honest. Any "accuracy within 10%" number over the pooled population remains label-determined.
- **W3 is a data sparsity fact.** Shift nodes carry almost no information because 62/88 projects are Mon–Fri 8h with empty holiday lists. A more expressive sequence mixer cannot create signal in an all-default feature; no proposal above touches W3, and none should be expected to.
- **Nothing here touches the optimisation half's semantics.** No CP-SAT modelling, no stochastic-duration calibration, no multi-mode crashing theory, no epsilon-constraint correctness argument. P4 borrows two scalars as a heuristic and is falsifiable only because the project independently has proven optima.
- **The paper is not about uncertainty.** `uncertainty_sigma` is a signed-z regression head here; the paper's α_t is a *decay* parameter, not a variance, and reading it as risk dispersion is an analogy, not a result. Calibration must be validated on its own terms.
- **Scale mismatch.** Every reported number is 400M–1.3B parameters / 15B–100B tokens. The measured gaps over the *closest* baseline are small (Gated DeltaNet vs Mamba2: +0.43 avg commonsense points, +0.14 Wiki ppl, +0.8 retrieval avg). At N=88 projects and 4,732 nodes, differences of that size are far below the fold-to-fold noise of a leave-one-project-out CV. Expect the *mechanism* (P1/P2/P3) to be informative; do not expect the paper's *margins* to reproduce.
- **Its own failure mode is a warning here.** The paper attributes a shrunken gap on real-world retrieval to "instruction-unaligned small language models being prone to repetition errors… largely independent of the update rule choice" (p. 8). The analogous condition in this project is a dataset with 84% degenerate labels and 13% informative ones: a mechanism that wins only when the data contains the structure it exploits will show a shrunken or null effect here.

---

## 4. Verdict for THIS project

**Medium.**

The paper is a genuine mechanism paper with a clean theory-to-ablation chain, and two of its components are *directly* actionable on parts of this system that are known to be broken: the DAG branch is a 1-hop scatter-MAX doing a long-range propagation job (P1), and Phase 0 masks the key along with the value while validating on a split taken from inside the masked set (P2). Both are specific, testable, and falsifiable with the CV protocol the project already runs, and both are cheap to ablate in the paper's own four-way naive/decay/delta/gated format. P3 and P5 are cheap and improve the *honesty* of the headline numbers on a label-degenerate target — arguably the highest value-per-effort items here, since they change conclusions rather than scores.

It is not **high** because the paper does not know about scheduling, stochasticity, resources, or CP-SAT: roughly half the system (the entire optimisation half, the calibration of the predictive distribution, the multi-mode trade-off) gets nothing from it. Its evidence base is language modelling at 400M–1.3B parameters on 15–100B tokens, where its margin over the nearest neighbour is under half a point; a 4,732-node, 88-project graph is three to four orders of magnitude below that regime, and the paper's own discussion of when its advantage shrinks is a fair description of the risk here.

It is not **low** because the mechanism is not decoration: the delta rule is the one update rule in this family whose *stated* advantage — precise, error-gated rewriting of a specific stored association rather than uniform decay — lines up exactly with the pathology the system measured (W2: no propagation ability) and with the pathology it has not been able to explain away (W4: SSL that does nothing). P1, P2, P3 and P5 together are a coherent, paper-grounded plan for the predictive half; P4 and P6 are side bets. If a time-boxed trial of P1+P2+P5 shows no movement on the depth-bucketed delay metric, the correct conclusion is that this project's bottleneck is data-scale and label construction, not sequence mixing — which is itself the most valuable thing this paper can tell the project.
