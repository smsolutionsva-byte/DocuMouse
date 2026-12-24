# Preregistration — Project Butterfly, Phase 3

Frozen by the git commit that first adds this file, together with `configs/phase3.yaml` and `src/butterfly/phase3/`. Later changes go
in the **Deviations log** at the end. Phase 1 and Phase 2 documents, code and results are not changed. Everything those phases
evaluated is development or exploratory data here.

## 0. What had been seen when this was frozen

| Data | Seen | Untouched |
|---|---|---|
| Atom interferometer 2023 (Zenodo 11543715) | everything; all 2023 runs were evaluated in Phase 2 | nothing |
| Same archive, session 2022-09-02 | the settings of all 23 runs (T, mirror rate, scanned phase). We know from the paper's Fig. 3 that fringe contrast falls with mirror rate and is described by about 4 µK | the measured ratio of every shot |
| NPL superconducting qubits (Zenodo 24310750) | qubit 0 | **qubits 2 and 4** (file structure only) |
| Google surface code (Zenodo 6804040) | distance 3, centre (3,5), both bases | **the three other distance-3 patches and distance 5.** The paper's overall error rates are known to us |
| IBM repetition codes (Zenodo 20768087) | all of `ibm_fez`; `ibm_kingston` August–September 2025 | **`ibm_kingston` from October 2025; all of `ibm_pittsburgh`** (dates, sizes and calibration files listed; no bit string read) |

Development changed the plan in these ways: a poorly tuned fixed prior had made online decoding look 5 % better on IBM data, and the gain vanished
after tuning, so all fixed baselines are tuned; shuffled calibration readings gained almost as much as real ones, so beating
the shuffled control is required; the second gyroscope axis is logged at a slightly different time than the shot, so its streamed equivalent is used.

## 1. The factor 1.99 (development data, no confirmatory claim)

Phase 2 measured 1.99 times the expected rotation–tilt phase in the fixed-mirror runs. The derivation in `phase3/interferometer.py` was written
from geometry (exact finite angles, light retro-reflected from the mirror, three pulses) without using that number. It says that the phase is
`2 k T² (T + TOF) (Ω_x a_y + Ω_y a_x)` in magnitude. Phase 2 used only the first product. The analysis reports the kinematic prediction of the ratio and the fit
with one and with both axes. All of it uses runs already evaluated, so it is an explanation of old data, tested only by I1 and I2 below.

## 2. Confirmatory hypotheses

**Equivalence tests on the 2022 session** (device at rest, mirror turned at 0–160 mrad/s). No parameter that is tested is fitted beforehand.

| ID | Question | Prediction | Rule |
|---|---|---|---|
| **I1** | Does contrast fall with rate as derived? | width ratio 1, from the temperature found in the 2023 runs | 99 % interval inside 0.90–1.10 |
| **I2** | Does the phase curve with rate² as derived? | ratio 1 with the published lever arms; 1.16 if the cloud is 20 mm further from the mirror; 1.09 if the mirror pivot is 21 mm deeper | same |

Synthetic runs give I2 a 99 % half-width of about 0.12 with 99 % coverage, so it **cannot** pass the ±0.10 rule if the scatter is as assumed (0.05 rad). It can
separate 1 from 1.16. It is reported as an estimate. Phase 2's pointing runs suggested a lever arm about 2 cm longer than published.

**Superiority tests** (one Holm family of seven, α = 0.01, one-sided; cluster bootstrap-t with 4,000 resamples; when two cluster
definitions are listed the wider interval and the larger p count).

| ID | H1 (the null is "no gain") | Untouched data | Clusters | Smallest meaningful effect |
|---|---|---|---|---|
| **R1** | A physics-informed grid filter beats the best **model-free** adaptive predictor (online average or change-point detection, whichever is better) in log loss | qubits 2 and 4, sessions 5–99 | session (both qubits together); five sessions | 2 % |
| **R2** | The same filter beats the best **calibration** scheme (fixed or periodic) | same | same | 5 % |
| **R3** | Remembering earlier frequencies helps beyond the plain filter | same | same | 0.1 % |
| **T1** | Device calibration read **before** a circuit (T1, T2, gate and readout errors) predicts its individual detection events beyond the experimenter's settings, **and** beats the same readings reassigned to other qubits | kingston from October, pittsburgh | ancilla; snapshot; calibration | 0.5 % |
| **D1** | Belief matching with a prior re-estimated from earlier syndromes makes fewer logical errors than with the supplied prior | 3 patches × 2 bases at distance 3, 2 bases at distance 5, 5 rounds, 50,000 shots each | 1,000 shots; 5,000 shots | 1 % |
| **D2** | The same decoder is at most 2 % (relative) worse than the **published** belief-matching predictions | same | same | margin 2 % |
| **D3** | On IBM repetition codes, a matching decoder with online weights beats a tuned fixed graph | as T1 | chain; snapshot | 2 % |

"Supported" needs a Holm-adjusted p ≤ 0.01 and a lower 99 % limit at or above the smallest meaningful effect. A detected effect whose interval includes it is
"detected, size inconclusive". Development data suggest that D3 will fail and that T1 is weak.

### Rules against leakage

- Every predictor receives outcomes of earlier blocks only; tests alter future outcomes and require identical earlier predictions.
- The Ramsey model constants (fringe period, contrast, offsets) are fitted on sessions 0–4 of each qubit; hyperparameters come from qubit 0.
- Decoder priors come from **syndromes** of earlier shots, never from logical outcomes. On IBM data the two logical states are interleaved before
  pooling, because estimating them separately would reveal the state.
- The Google sets have two groups of shots by initial state; the published decoders used priors fitted on other shots of the same experiment. Ours uses only the past.

## 3. Secondary and exploratory

First second of each session (cold start); per-session regressions against fixed calibration; "guarded" mixture of experts; latency; correlated matching with an
adaptive prior; adaptation after the first block only (does tracking matter, or only calibration?); published tensor-network decoder; IBM weights from calibration; atom-interferometer
sessions of March and June 2023 replayed without look-ahead (**exploratory: Phase 2 had scored them**).

## 4. Audit

`phase3/audit.py` recomputes earlier conclusions with separate code: whole runs as clusters for H1–H3; longer blocks and sign flips for P1 and P2; two-qubit information
with a null that keeps each qubit's own bursts; H5 with every recording counted once; exact Poisson power for H6; the entropy floor; one Holm family over all eight tests.
It was developed on the published results, so it is a check, not a blind re-test.

## 5. What cannot be concluded

No data set found holds individual superposition outcomes with synchronous **environmental** telemetry. IBM calibration describes the device, not its surroundings, and repetition-code
detections are error events, not superposition outcomes. Better forecasts of a *probability* say nothing about whether an individual quantum outcome is determined. Nothing here can disprove, or certify, quantum randomness.

## Deviations log

- **E1 (after the results).** `src/butterfly/phase3/posthoc.py` was added: alternatives for I2, a time-shuffle control and per-qubit comparators for R1, and attempts to break D3, whose success we had not expected. All of it is labelled
  post hoc in the report. The last of these (`posthoc_rebased`) shows that D3 passes only because the frozen baseline had gone out of date; its formal verdict stays as computed. No frozen analysis, threshold or verdict was changed.
