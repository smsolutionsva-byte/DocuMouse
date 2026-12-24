# Preregistration — Project Butterfly

Frozen by the git commit that first adds this file. Later changes go in the **Deviations log** at the end, never into
the frozen text. Settings: `configs/environmental.yaml`, `configs/corruption.yaml`.

## 0. What was already known when this was frozen

Stated because it limits how "confirmatory" anything here can be.

- We read Kono et al. (Nat. Commun. 15, 3950, 2024), including its figures and the *code and printed outputs* of the
  authors' notebooks. We therefore knew that excitation probability is phase-locked to the pulse tube, its mean
  (P_E 1.25 %), and its range (about 0.2 % to about 20 %).
- We had inspected array shapes, NaN padding (alignment shifts) and accelerometer traces of run 751. **No qubit outcome
  of run 751 had been analysed by us**, and no split-specific statistic had been computed.
- Synthetic data only were used to debug the pipeline. This changed the design once: the first A2 comparison gave the
  telemetry model look-ahead in phase that the qubit-only model lacked, producing a spurious 5–10 % gain in a
  world where none existed. Both sides now receive the same phase functions.
- One telemetry-only check was made: matching the first 1.0 s of vibration against trace 0 reproduced the authors'
  whole-trace alignment within 5.4 ms on 10/10 raw traces (0.5 s: 9/10, one 321 ms failure at low correlation).

## 1. Data

EPFL run 751 (DOI 10.5281/zenodo.11034817): 3,100 sequences × 4,096 single-shot readouts × 2 transmons, one shot per ms,
both oscilloscope and readout started by one trigger. Telemetry: a per-sequence vibration alignment offset (all sequences) and
raw acceleration (first 10 sequences only — the archive's code saves only ten).

**Consequence:** for most data, "environmental telemetry" means *pulse-tube phase measured by an accelerometer*. No
temperature, pressure, humidity, magnetic, radiation or line-voltage data exist here, and no claim will be made about them.

Labels: G/E/F by a Gaussian mixture fitted to separate preparation files (617–619), as in the authors' code. Event =
not G. Labels include readout error (published: G error ≲0.08 %, E error ≲2–5 %).

Exclusions: none by outcome. Shots before index 1,500 are not scored, so that every prediction has ≥2 pulse-tube periods of
qubit history and ≥1 s of vibration behind it. A sequence is dropped only if it holds NaN after alignment.

## 2. Experiment A hypotheses

- **A1** (outcome): will the readout of qubit q at shot t be non-G, given information up to shot t−1?
- **A2** (error event): will at least one *joint* excitation (both qubits non-G in the same shot) occur in the next 50 ms?

Simultaneous readout of either qubit at shot t is treated as leakage and never used.

| ID | H0 | Statistic |
|---|---|---|
| **P1** (primary) | Telemetry adds nothing to A1 beyond qubit history | log loss(best history model) − log loss(best combined model), pooled over qubits |
| **P2** (primary) | Same for A2 | same |

"History" includes a **qubit-only Bayesian phase tracker** that infers pulse-tube phase from past outcomes with the
trained rate profile. It is deliberately strong; if it matches telemetry, telemetry is redundant.

Models: constant rate; phase-only inhomogeneous Bernoulli ("known physical model"); qubit-only tracker; logistic regression
and histogram gradient boosting on history, telemetry, or both. Best-in-family is chosen on validation log loss; the test
set is scored once.

Split by sequence index: first 60 % train, next 20 % validation, last 20 % test, 20 sequences dropped at each boundary.
The archive gives no timestamps; index order is assumed chronological.

**Inference.** Block bootstrap over 10 consecutive sequences (4,000 resamples), one-sided test, Holm across P1 and P2,
family α = 0.01, 99 % CIs.
**Minimum meaningful effect:** 1 % of the constant-rate log loss.

**Power** (synthetic, amplitude-noise world, scaled to 620 test sequences): SE ≈ 0.01 % of baseline for P1, so 90 % power at about
0.04 %; SE ≈ 0.07–0.5 % for P2, so 90 % power somewhere between 0.3 % and 2 %. P1 can resolve effects far below the meaningful
size, hence the effect-size rule.

**Decision for each primary test**
- *Meaningful*: Holm p ≤ 0.01 and 99 % CI lower bound ≥ 1 %.
- *Detectable but not meaningful*: Holm p ≤ 0.01 and CI upper bound < 1 %.
- *Size inconclusive*: Holm p ≤ 0.01, CI spans 1 %. Requires more data.
- *Not rejected*: otherwise.

Hypothesis A as worded ("additional information after known models and history") is **supported** only if P1 or P2 is
*meaningful* and every control below passes.

### Positive and negative controls
- **PC** telemetry-only beats constant (known effect). If this fails the pipeline is broken; stop.
- **NC1** offsets permuted across sequences, full refit: P1 and P2 must not reject.
- **NC2** telemetry circularly shifted at random in test only: telemetry-only skill must be ≤ 0.
- **NC3** unrelated periodicity (1.1 × period), full refit: telemetry-only skill < 0.1 %.
- **NC4** pulse-tube-off recordings: no autocorrelation peak at the pulse-tube period; between-qubit MI consistent with 0.

### Secondary (Benjamini–Hochberg, q = 0.05)
- **S1** *Beyond phase:* does the raw acceleration waveform add to phase + tracker? Ten sequences, leave-one-sequence-out;
  offset = logit of the combined prediction from a profile trained without those ten; features = log RMS of acceleration in
  0–200, 200–1000, 1000–5000 Hz over the last 5, 20 and 50 ms, each minus its phase-conditional mean from the training folds.
  Statistic: log-loss gain, sequence bootstrap. **Low power (n = 10): a null is not evidence of absence.**
- **S2** history adds to telemetry (combined vs best telemetry model): non-phase memory.
- **S3** I(Q0;Q1 | phase) vs a within-phase permutation null: is the correlation fully explained by the shared rate?
- **S4** transfer: Q0's profile applied to Q1; run-751 model applied to a different recording (562, one 8 s trace, descriptive only).
- **S5** telemetry skill under added timing error (0–200 ms).
- **S6** cold start: skill of telemetry and tracker against number of shots observed.
- **S7** (A1b) IBM QRNG bit files: does a history model beat the per-device bias? 36 device–algorithm pairs, plus software PRNG
  controls. No telemetry exists, so **this cannot bear on Hypothesis A.**

## 3. Experiment B hypotheses (synthetic)

Grid: 0, .01, .1, 1, 5, 10, 20, 35, 50, 65, 80, 90, 95, 99, 99.9, 100 %. These are model parameters.
Processes with identical marginal error probability: iid, Gilbert–Elliott, streaky Markov, periodic, drifting, spatial common-cause.

- **B1a** learned predictors gain over constant for processes with memory, and gain < 0.002 bit for iid.
- **B1b** (protects H0) learned predictors never beat the exact Bayes filter of the generating model. One-sided z over blocks,
  Holm across all cells, α = 0.01. **A rejection is treated as a bug until proven otherwise.**
- **B2a** at matched marginals, recoverable information differs between processes by ≥ 0.01 bit for some code at p in [0.05, 0.5].
- **B2b** no decoder exceeds the exact mutual-information or capacity bound; Monte Carlo agrees with enumeration (99.9 % band, Bonferroni).
- **B2c** surface code, matched mean noise: shot-to-shot rate fluctuation raises logical error over constant noise (established by
  others; replication only).
- **B3** Aer density matrices agree with explicit Kraus algebra (max |Δ| < 1e-6) and with analytic fidelities.
- **B-bridge** measured Q0 transition rates (EPFL Fig. 4i) drive data-qubit idle noise in a rotated surface code (1 µs cycle,
  0.2 % circuit noise, 3d rounds). Does a decoder told the pulse-tube phase beat one using the phase-averaged rate?
  Paired on identical shots. Primary: d = 5. Meaningful: ≥ 5 % relative reduction with 99 % CI excluding 0.
  *Hybrid: real rates, simulated code. Not a hardware result.*

Hypothesis B is **supported** only if information is recovered beyond the exact bound of the generating channel model — which would
signal an error first. Agreement with bounds means H0 (established channel theory explains persistence) stands.

Known-answer controls: 99 % flip → 99 % by inversion; 50 % iid flip → 0 bits in that basis; full depolarisation → 0 bits in every basis.

## 4. Conditions requiring further experiments
Any control failure; a *size inconclusive* primary; S1 positive (needs the unreleased 3,090 raw traces); any B1b/B2b violation.

## 5. Exploratory
Everything not listed above. It will be labelled exploratory and cannot change a verdict.

---
## Deviations log
Everything below was written after the freeze commit `64ffa1a`. No frozen text above was changed.

**Before any qubit outcome was used for prediction**

1. *Label orientation.* The PCA sign in our G/E/F classifier mirrored Q0 relative to the authors' stored data (P_E 1.12 % against the
   published 1.34 %). The published-number reproduction caught it. Fixed, with a regression test.

**After results had been seen**

2. *NC3 failed.* Refitted with a 1.1x period, telemetry alone still scored about 13 % skill (limit: 0.1 %), and P1 and P2 both
   rejected. We found two design faults and no leak:
   - A scored record covers only 3.6 pulse-tube cycles, so a clock that is 10 % wrong still orders shots by true phase (coherence 0.82).
     With offsets permuted, skill is zero at every period tested (`results/environmental/clock`).
   - The implementation gave the wrong period to the qubit-only tracker as well, which weakened the baseline and inflated P1 and P2.

   NC3 stays recorded as a **failed control**. Two post hoc runs replace it, both with the history side intact: **NC3b**, a periodic
   sensor with random phase (what NC3 was meant to test), and **NC3c**, true offsets read with the 10 % wrong clock (diagnostic).
   Being post hoc, they explain the failure but do not turn NC3 into a pass.
3. *S7 loader.* The first run skipped the 32,768-bit "Type 3" files, so only 27 of the 36 registered groups were tested. The first 8,192 bits of
   each file are now used. This change was made after seeing the 27-group result.
4. *S7 follow-ups* on the two groups that rejected (faulty-file removal, within-group correlation) are post hoc.
5. *Matched-learner comparison.* Added after NC3b showed a 0.45 % joint-event "gain" from a random sensor. It repeats P1 and P2 with the same learner on
   both sides (`results/matched_models_posthoc.json`). It explains P2 and does not replace its verdict.

**Implementation details that differ from, or were not fixed by, the text**

6. S1: upper band edge 4,900 Hz (not 5,000, the Nyquist limit after decimation); phase-conditional means use 60 bins; the comparator gets the same free
   intercept; training sequences start at index 30 so that none is close to the ten test sequences.
7. S7: a 2 % gap separates training and test files; there is no validation set because only one model is fitted.
8. S3 uses all shots of the test sequences, not only those after shot 1,500.
9. NC4 and the S4 cross-recording test use a single threshold on the stored I quadrature in place of the G/E/F mixture, because we
   found no matching preparation files for those recordings.
10. S4-S6 have no single p-value, so they are treated as descriptive and are not in the Benjamini-Hochberg family (S1, S2 x2, S3, S7 x36).
