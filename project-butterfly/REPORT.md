# Research report

*Project Butterfly, 24 December 2026. Protocol frozen at commit `64ffa1a`; metrics produced at commit `cde5ffb`. Figures, tables and the matched-learner check are derived from those metrics. Settings, seeds and run times are in `results/*/run.json`.*

## 1. Verdicts

**Hypothesis A: telemetry adds predictive information beyond known models and history. Not supported.**
Vibration strongly predicts qubit excitation, as its discoverers reported. But a model that sees only past qubit readouts does as well or better, because
the vibration is periodic and the qubits reveal its phase. Adding telemetry to that history removes a further 0.13 % of the baseline loss for the next shot
(99 % CI 0.07 % to 0.18 %). That is statistically detectable and about eight times smaller than the 1 % we had fixed as meaningful. For joint error events the
effect was 0.57 % (CI −0.05 % to 1.23 %), which is not significant. That interval does not exclude 1 % by itself, but most of the apparent effect came from the choice of learner (section 4).

**Hypothesis B: corrupted systems keep structure that channel theory does not explain. Not supported.**
Correlated noise does leave far more recoverable information than independent noise at the same mean corruption. Established theory predicts how much, and no
decoder or learner exceeded an exact bound.

**Quantum randomness.** Nothing here shows that a quantum measurement outcome on a superposition is predictable. The EPFL qubits were idle.

## 2. What was verified, what failed, what is uncertain

| Verified | Failed | Uncertain |
|---|---|---|
| Archive checksums match the published MD5 values | **NC3** (preregistered control) rejected when it should not have | Whether the raw waveform adds to phase: 10 traces only |
| Published EPFL numbers reproduced (section 3) | Our first label orientation; caught by the reproduction and fixed | Joint events (P2): the preregistered interval includes 1 %; only a post hoc check excludes it |
| Positive control, NC1, NC2, NC4 | Alignment from only 0.25-0.5 s of vibration: errors up to 321 ms | A small qubit-qubit dependence left after phase |
| Simulators agree with exact theory | The decoder told the vibration phase: no useful gain | Any other device, lab or sensor type |

## 3. Reproduction of the published analysis

| Quantity (Kono et al.) | Published | Ours |
|---|---|---|
| Excited population, tube off, Q0 | 0.1237 % | 0.1121 % |
| Excited population, tube on, Q0 | 1.2496 % | 1.2476 % |
| Second excited state, tube on, Q0 | 0.1457 % | 0.1409 % |
| G / E / F, Q0, run 751 | 0.98479 / 0.01345 / 0.00177 | 0.98478 / 0.01345 / 0.00177 |
| G / E / F, Q1, run 751 | 0.98486 / 0.01314 / 0.00200 | 0.98485 / 0.01296 / 0.00218 |
| Mutual information between qubits | 0.002781 bit | 0.002781 bit (0.002799 with our classifier) |
| Mutual information of state flips | 0.1328 bit | 0.1324 bit |
| Pulse-tube period | 714.48 ms | 714.74 ± 0.29 ms |

"Published" values are those printed in the authors' notebooks. The tube-off population differs by 9 %: it rests on few events and on the details of the mixture fit.

![Vibration and excitation, folded on the pulse-tube cycle](results/figures/fig1_phase_profile.png)

*Real data. Top: ten raw acceleration traces. Bottom: training sequences of run 751.*

## 4. Experiment A

**Setup.** Real data: 3,100 sequences of 4,096 readouts of two transmons, one per millisecond. The first 60 % train, the next 20 % select models, the last 20 % test, with gaps. The test
set has 620 sequences and 3.2 million scored shots. Features use only the past, and simultaneous readout of the other qubit is excluded as leakage.

**Score.** The share of the constant-rate log loss that a model removes ("skill").

![Skill of each model](results/figures/fig2_model_skill.png)

| Model (test set) | Next shot, Q0 | Next shot, Q1 | Joint event in 50 ms |
|---|---|---|---|
| Telemetry: phase profile | 0.2461 | 0.2408 | **0.4633** |
| Telemetry: logistic | 0.2478 | 0.2426 | 0.4657 |
| Telemetry: boosting | **0.2552** | **0.2508** | 0.4606 |
| History: phase tracker | 0.2476 | 0.2423 | **0.4632** |
| History: logistic | 0.2590 | 0.2532 | 0.4684 |
| History: boosting | **0.2666** | **0.2605** | 0.4645 |
| Both: logistic | 0.2596 | 0.2533 | **0.4690** |
| Both: boosting | **0.2678** | **0.2619** | 0.4645 |

Bold marks the model of each family chosen on validation data. Boosting did best for single shots. For joint events, logistic regression did best on the test set.
Balanced accuracy, Brier score, AUC and calibration error are in [results/TABLES.md](results/TABLES.md); probabilities are well calibrated apart from the slow drift in rate ([figure](results/figures/fig6_reliability.png)).

### Primary tests

| Test | Extra loss removed by adding telemetry | 99 % CI | Holm p | Preregistered verdict |
|---|---|---|---|---|
| P1, next shot | 0.13 % | 0.07 % to 0.18 % | 0.0005 | Detectable but **not meaningful** |
| P2, joint event in 50 ms | 0.57 % | −0.05 % to 1.23 % | 0.011 | **Not rejected** |

The reverse comparison is about nine times larger for single shots: history adds 1.19 % to telemetry. History holds the phase *and* what phase
lacks. In an exploratory ablation the largest single part was the outcomes at the same phase one and two cycles earlier, then the sequence's average rate and the last 5-80 ms.

**P2 is mostly a change of learner, not a sensor effect** *(post hoc)*. Validation picked the raw phase tracker for history but a logistic model for "both". Replacing the real sensor
with a random one (NC3b) still "improved" joint events by 0.45 %. With the same learner on both sides:

| Task | Learner | Telemetry gain | 99 % CI |
|---|---|---|---|
| Next shot | logistic | 0.04 % | 0.01 % to 0.06 % |
| Next shot | boosting | 0.13 % | 0.07 % to 0.18 % |
| Joint event | logistic | 0.05 % | −0.02 % to 0.12 % |
| Joint event | boosting | 0.00 % | −0.26 % to 0.24 % |

Every interval lies below 1 %. This analysis was added after seeing the results, so it explains P2 but does not replace its preregistered verdict.

### When telemetry does help

![Cold start and timing error](results/figures/fig4_when_telemetry_helps.png)

Before the first few pulse-tube bursts, the qubits have not yet revealed the phase. Over the first 50 shots, vibration phase removes 25 % of the loss and the qubit-only
tracker 15 %. The gap closes after about 0.8-1 s. One caveat: the offset came from longer vibration records. A causal estimate itself needed about 1 s of vibration
to be reliable, so this advantage exists only if the accelerometer is already running before the qubits start.

Telemetry skill is almost unchanged at 1 ms of timing error, falls by a third at 20 ms and is gone by 80 ms.

### Controls

![Telemetry-only skill in each control](results/figures/fig5_controls.png)

| Control | Requirement | Result |
|---|---|---|
| PC real phase vs constant | Must win | Pass: skill 0.243 |
| NC1 offsets permuted, full refit | P1, P2 must not reject | Pass: both negative |
| NC2 random phase shift at test | Skill ≤ 0 | Pass: -0.211 |
| **NC3 period 1.1x, full refit** | Skill < 0.001 | **Fail: skill 0.131 / 0.127; P1 and P2 reject** |
| NC4 pulse tube off | No period peak, no mutual information | Pass, narrowly: peak z = 1.9, MI p = 0.08; no joint events seen, about 2 expected |
| NC3b sensor with random phase *(post hoc)* | Skill < 0.001, no rejection | Pass: skill −0.0001 on both qubits; no rejection |
| NC3c true offsets, 10 % wrong clock, history intact *(post hoc)* | Diagnostic | Skill 0.131 / 0.127; adds 0.09 % to intact history for the next shot |

**Why NC3 failed.** A scored record covers only 3.6 pulse-tube cycles. A clock that is 10 % off slips by about a third of a cycle in that time, so each "wrong" phase still points to a
narrow range of true phases (coherence 0.82 out of 1). With offsets permuted between sequences, skill falls to zero at all nine periods we tried, so we found no
leak elsewhere. NC3 as coded also gave the wrong period to the qubit-only tracker, which weakened the baseline and inflated the apparent gain. This does not
change a verdict: Hypothesis A already failed on effect size, and the protocol would have refused support with a failed control anyway.

### Secondary results

- **Shared cause (S3).** Phase explains 97 % of the mutual information between the qubits. A small remainder is significant (p = 0.005). In exploratory checks it survives 1 ms phase bins, and joint
  excitations are 1.20 times more common in the same shot than 2-5 ms apart. Burst strength varying from cycle to cycle would explain the broad part; the data cannot identify the mechanism.
- **Transfer (S4).** One qubit's phase profile works on the other (skill 0.241 and 0.245). The run-751 profile also works on another recording using only 1 s of its vibration: skill 0.192, better than all 72
  alternative phases. That is one 8 s trace, so it is descriptive. With the tube off, it has no skill.
- **Raw waveform (S1).** No gain beyond phase (−0.09 % of baseline, p = 0.91). With 10 sequences the smallest detectable effect was about 0.26 %, so this is weak evidence of absence.
- **Drift (exploratory).** The excitation rate varies by 13-16 % between blocks of 100 sequences ([figure](results/figures/fig7_exploratory.png)).

After Benjamini-Hochberg correction over all 40 secondary tests, four reject at 0.05: history beyond telemetry for the next shot, the qubit-qubit remainder (S3, adjusted p = 0.0498, so only just), and the two IBM groups below.

### Bits from IBM machines (S7)

These have no telemetry and **cannot test Hypothesis A**. Two of 36 device-circuit groups let past bits predict the next one. We tried to break both:

- **Belem, basic circuit:** an artefact. A set of files consists of long runs of zeros and ones. Without them the gain vanishes.
- **Perth, Type 3 circuit:** the correlation is real, up to -0.17, but sits only inside groups of four consecutive bits. Between neighbouring groups it is at most 0.006.
  That pattern fits correlated errors between qubits read out together, and says nothing about the outcome of a *later* measurement.

![IBM bits](results/figures/fig8_qrng.png)

## 5. Experiment B (simulated)

**B1, predicting errors.** With independent errors, learners gained nothing (under 0.00002 bit). With memory they gained up to 0.53 bit per bit. In 80 combinations of noise
type and strength, none beat the exact Bayes filter.

![Prediction of errors](results/figures/fig9_b1_prediction.png)

**B2, classical recovery.** Mean corruption alone does not determine what survives; code and correlation matter too.

![Classical recovery](results/figures/fig10_b2_classical.png)

At 50 % corruption, a repetition code keeps nothing under any of the four processes. A code that stores the bit in *differences* between neighbours keeps 0.92 bit when errors are streaky,
0.61 under Gilbert-Elliott noise, 0.39 with a shared cause and 0 when errors are independent. The reverse also happens: at 20 %, streaky noise cuts the repetition code from 0.76 to 0.36 bit.
Known-answer checks pass: 99 % flips are recovered to 99 % by inversion, and 50 % independent flips give 0 bits.

**B3, quantum recovery.** Aer density matrices match explicit channel algebra to 4e-16. Classical information often outlives quantum information: a phase-flip channel at 50 % keeps a full classical bit in Z and has zero coherent information.
A zero here means zero for this one-shot quantity, not proof that no code could work.

![Quantum channels](results/figures/fig11_b3_quantum.png)

**B2c and bridge, error-correcting codes.** Slow noise fluctuations at the same mean raise the logical error of a distance-5 surface code by up to 1.65 times, replicating known results. In the *hybrid* study, the EPFL transition rates
vary 2.3-fold over the pulse-tube cycle, and the simulated logical error roughly doubles between the best and worst phase. Telling the decoder the phase changes the logical error by only −0.22 % (99 % CI −0.77 % to 0.32 %), far from the 5 % we had set as meaningful.
Knowing *when* errors rise did not help the decoder much, probably because a uniform rise in idle errors barely changes which errors are most likely relative to each other (not tested separately). Avoiding the bad phases could help more: running only in the quieter half of the cycle lowers the error by 7.7 %. That last comparison is exploratory.

![Codes](results/figures/fig12_codes.png)

## 6. Which claims the evidence supports

| Claim | Status |
|---|---|
| Pulse-tube phase predicts transmon excitation out of sample, on this device | Supported; known effect, new evaluation |
| Qubit history alone recovers nearly all of that predictive information after about 1 s | Supported on this device |
| Telemetry adds a *meaningful* amount to history for the next shot | Contradicted: CI is below the 1 % threshold |
| Telemetry adds to history for joint events | Not shown. Below 1.3 % in the preregistered test, below 0.3 % with matched learners (post hoc) |
| Vibration phase explains most of the two-qubit correlation | Supported (about 97 %) |
| Vibration *causes* the errors | Not tested by us. The authors' tube-off and shock experiments support it |
| Correlated noise can preserve much more information than independent noise | Supported in simulation; known theory |
| Phase-aware decoding helps this simulated surface code | Not supported |
| Information survives beyond channel theory | Not supported |
| Quantum randomness is predictable, or certified | No evidence, not tested |

**Novelty.** Our non-exhaustive search did not find earlier versions of three analyses: the out-of-sample comparison of vibration against qubit history, the share of correlation explained by phase, and the decoder study with measured pulse-tube rates.
We do not claim that they are unprecedented. See [RESEARCH_REVIEW.md](RESEARCH_REVIEW.md).

Next steps for a lab are in [FUTURE_EXPERIMENTS.md](FUTURE_EXPERIMENTS.md); constraints are in [LIMITATIONS.md](LIMITATIONS.md).
