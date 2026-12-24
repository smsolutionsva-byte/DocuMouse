# Project Butterfly — Phase 3 report

**Questions:** what was the unexplained factor 1.99? Can a predictor keep working when an apparatus drifts? Do the earlier conclusions survive an independent audit?

The [Phase 1](REPORT.md) and [Phase 2](REPORT_PHASE2.md) reports, code and results are unchanged. Hypotheses, code and thresholds were frozen in
[PREREGISTRATION_PHASE3.md](PREREGISTRATION_PHASE3.md) (commit `70d0094`) before any untouched outcome was read.

## Answer

1. **The factor 1.99 was our mistake, not new physics.** Phase 2 used one of the apparatus's two gyroscope axes. In those runs both axes turned equally, so half of the effect was missing. With
   both axes the factor is 1.003 (99 % CI 0.993 to 1.011).
2. **A predictor that contains the physics of a qubit and tracks it live beats recalibration, online averaging and change-point detection** on 190 unseen sessions of real superposition measurements. The gain is real but modest: 2.6 % over
   the best model-free method, and one of the two qubits alone does not reach our threshold.
3. **Adaptive decoding gave small gains, and one of them did not survive scrutiny.** It improved Google surface-code decoding by 1.8 % but stays behind the best published decoders. On IBM data it passed our test (3.7 %), yet it adds nothing to
   a fixed decoder that is tuned well. The method is already known.
4. **Environmental telemetry:** we still found no public data with individual superposition outcomes and synchronised environmental sensors. The nearest substitute, device calibration readings, did not pass its control.
5. **No individual quantum outcome became predictable.** At least 0.84 of 1 bit per outcome remained under our best model. Nothing here argues that quantum randomness is broken.

## Preregistered results

| Test | Gain (99 % CI) | Smallest meaningful effect | Verdict |
|---|---|---|---|
| **R1** Physics-informed tracking vs. best model-free method | 2.57 % (2.46 to 2.68) | 2 % | **Supported** |
| **R2** Same, vs. best calibration scheme | 6.22 % (5.85 to 6.46) | 5 % | **Supported** |
| **R3** Remembering earlier frequencies | 0.26 % (0.24 to 0.28) | 0.1 % | **Supported**, small |
| **T1** Device calibration predicts error events | 0.26 % (0.02 to 0.62) | 0.5 % | **Not supported:** not clearly better than shuffled calibration |
| **D1** Belief matching with adaptive prior vs. supplied prior | 1.78 % (1.10 to 2.45) | 1 % | **Supported** |
| **D2** At most 2 % worse than published belief matching | margin left 0.57 % (−0.09 to 1.15) | 0 | **Not supported**, narrowly (p = 0.014) |
| **D3** Online weights vs. tuned fixed graph, IBM | 3.66 % (2.54 to 5.11) | 2 % | **Passed, but explained by an outdated baseline** (section 3) |

These seven share one Holm family (α = 0.01). R tests measure log loss as a share of fixed calibration's loss; D tests measure logical errors.

| Equivalence test, 2022 session | Measured / derived (99 % CI) | Allowed | Verdict |
|---|---|---|---|
| **I1** Contrast loss | 0.900 (0.864 to 0.940) | 0.90–1.10 | **Failed:** the atoms were colder than in 2023 |
| **I2** Phase curvature | 1.124 (1.078 to 1.171) | 0.90–1.10 | **Failed:** differs from the derivation with published lever arms |

## 1. The factor 1.99

**Derivation.** We computed the phase from geometry alone: three light pulses, reflected from a mirror, act on a falling cloud while the apparatus turns. Exact finite angles were used and the published formula was not. For a
mirror fixed to the apparatus the rotation–tilt term is

> φ = 2 k T² (T + t₀) (Ω_x a_y + Ω_y a_x) (magnitudes)

with k = 4π/780 nm, T the time between pulses and t₀ = 20 ms the fall before the first pulse. For T = 6 ms this gives 30.15 rad per (rad/s · m/s²), equal to the published value. The formula was never wrong. Phase 2 used only its first product.

**Why half was missing.** Phase 2 read the synchronous sensor stream, which holds only the first gyroscope axis. The second axis is in a separate log file. In the four fixed-mirror runs the two rates agree within 1.4 % and the
two tilts within 3 %. These readings alone, without any outcome, predict that a one-axis analysis finds **2.041** times the true value.

| Quantity / derived value | One axis (99 % CI) | Both axes (99 % CI) |
|---|---|---|
| Rotation × tilt | 2.041 (2.024 to 2.057) | **1.003 (0.993 to 1.011)** |
| Rotation² (0.2327 m arm) | 2.05 (1.73 to 2.35) | 1.01 (0.85 to 1.15) |
| Temperature from contrast loss | 9.08 µK (8.58 to 9.59) | 4.53 µK (4.25 to 4.78); the paper gives about 4 µK |

A missing equal axis must double all three at once, and it does. With every coefficient fixed at its derived value, the two-axis model explains 92 % of the variance in the fitting runs and 90 % and 80 % in the two held-out runs.

![Coefficients](results/phase3/figures/p3_fig1_coefficient.png)

**Units and conventions checked.** The controller logs the laser phase it applied for vibration. That phase equals k times the recorded acceleration, weighted over the pulse sequence, with slope 1.001–1.002. This confirms k, T, the accelerometer scale and the timing together.

**A trap we fell into.** The logged second axis is sampled at a slightly different moment from the shot (its first axis differs from the stream by 1.6–4.5 mrad/s). Used directly, it gave the right factor (0.99) but a poor fit. We therefore scaled the streamed axis by the measured
ratio of the two. All of this uses data already seen in Phase 2.

**New test on the untouched 2022 session.** The apparatus stood still and only the mirror turned, at up to 160 mrad/s.

- The derived law fits very well: 99.4 % of the variance.
- **I1** fails because the cloud was colder: 3.7 µK. The temperature is the same at all three pulse spacings (3.44, 3.43 and 3.45 µK, post hoc), so the *law* holds. Our assumption that temperature carries over from 2023 does not.
- **I2** excludes the published lever arms if curvature is the only effect. The excess corresponds to 15 mm (10 to 21) of extra distance.
- **But another explanation fits better (post hoc).** If the cloud also drifted sideways at 1.9 mm/s (1.1 to 2.7), the ratio becomes 1.006 (0.951 to 1.060). The mirror only turned one way in this session, so these data cannot
  separate the two. We do not claim an error in the paper.

**Still unexplained:** in the March 2023 pointing runs the rotation–tilt term has the opposite sign to June and to theory, and the rotation² term there is 1.5–2 times larger than derived. The logged mirror commands show no difference that would cause this. A test with the mirror turned both ways would help.

## 2. Tracking a drifting qubit

**Data.** [Zenodo 24310750](https://doi.org/10.5281/zenodo.24310750), from [Agarwal et al. 2025](https://arxiv.org/abs/2505.23622): Ramsey experiments on superconducting qubits, 100 sessions over 13.8 hours. Each outcome is one measurement of one qubit in superposition.
The qubit's frequency jumps between recurring values many times per second. We developed on qubit 0, then tested once on qubits 2 and 4. There is **no environmental telemetry**, so this tests adaptation, not the environmental hypothesis.

![Predictors](results/phase3/figures/p3_fig2_adaptive_qubits.png)

| Predictor | Qubit 2, bits | Qubit 4, bits | First second, qubits 2 / 4 | Sessions worse than fixed (of 190) | Cost per 18.8 ms block |
|---|---|---|---|---|---|
| Fixed calibration | 0.945 | 0.981 | 0.945 / 0.982 | – | 0.1 µs |
| Recalibration every 9.4 s | 0.966 | 0.982 | 0.992 / 0.986 | 145 | 1.3 µs |
| Online average | 0.892 | 0.977 | 0.902 / 0.989 | 21 | 2.2 µs |
| Change-point detection | 0.874 | 0.982 | 0.883 / 0.993 | 52 | 570 µs |
| Physics-informed Bayes | 0.846 | 0.966 | 0.850 / 0.966 | 0 | 94 µs |
| **… with memory** | **0.843** | **0.963** | **0.848 / 0.965** | **0** | about 100 µs |
| … guarded by a mixture of experts | 0.848 | 0.964 | 0.853 / 0.966 | 0 | + 7 µs |

Bits are the log loss per outcome (1 = coin toss). Sessions run about 188 s. Constants came from the first five sessions of each qubit.

- **Recalibration can be worse than doing nothing.** The frequency has already jumped when the new value is used.
- **It works from the first second**, because the physics is known and only the current frequency must be found.
- **The two qubits differ.** Against the best model-free method for each qubit (post hoc), the gain is 3.3 % (3.1 to 3.5) for qubit 2 and 1.4 % (1.2 to 1.5) for qubit 4. Qubit 4 alone misses the thresholds of R1 and R2.
- **Control (post hoc):** shuffling time within sessions removes the advantage completely (qubit 2: 0.995 bits, worse than the fixed 0.943). The gain comes from order in time.
- **Synthetic check:** on a simulated stable qubit, tracking costs less than 0.0001 bit.

### Can a sensor model recover in a new session? (exploratory)

Phase 2's atom-interferometer model did harm three months later. We replayed those sessions shot by shot, using only the past. They had been scored before, so this is **not** a confirmation.

| Method, June session | Error removed, all 2,000 shots | First 50 shots | Shots 51–200 |
|---|---|---|---|
| Fixed March model | −61 % | −83 % | −60 % |
| Refit every 240 shots | 54 % | −83 % | −60 % |
| Online learning without physics | −9 % | −2 % | −1 % |
| **Bank of physical models, restarted for the session** | **71 %** | **59 %** | **82 %** |
| Same bank, not told of the change | 14 % | −76 % | −54 % |
| Same bank with automatic restart | 49 % | −17 % | 6 % |

Knowing the *form* of the law restores the forecast within about 50 shots, but only if the bank is told that a new session began. Left to notice by itself, it recovers slowly, and plain refitting overtakes it.

![Replay](results/phase3/figures/p3_fig3_atoms_stream.png)

## 3. Adaptive decoding against published baselines

**Google surface code** ([Zenodo 6804040](https://doi.org/10.5281/zenodo.6804040), [Google Quantum AI 2023](https://doi.org/10.1038/s41586-022-05434-1)): eight unseen sets, 50,000 shots each, distance 3 and 5, 5 rounds. We re-estimate error rates from the syndromes of earlier shots only.

| Decoder | Logical errors | Time per shot, distance 3 / 5 |
|---|---|---|
| Matching (published) | 15.30 % | – |
| Correlated matching (published) | 13.73 % | – |
| Correlated matching, adaptive prior | 13.51 % | 5 / 23 µs |
| Belief matching, supplied prior | 12.90 % | 760 / 5,570 µs |
| **Belief matching, adaptive prior (ours)** | **12.67 %** | same, plus 5 / 75 ms per 5,000 shots |
| Belief matching (published) | 12.50 % | – |
| Tensor network (published) | 11.98 % | – |

![Decoders](results/phase3/figures/p3_fig4_decoding.png)

- The published decoders remain better: belief matching by 1.4 % (0.8 to 2.0) and tensor networks by 5.3 % (4.5 to 6.3). Their priors were fitted on other shots of the same experiment, ours only on the past.
- Most of our gain comes from the first 5,000 shots. Continuing to adapt adds 0.5 % (0.2 to 0.9). That may be more data rather than drift.
- For correlated matching the gain is not established (0.8 %, −0.1 to 1.6).
- We did not run neural decoders. Google reports that [AlphaQubit](https://blog.google/technology/google-deepmind/alphaqubit-quantum-error-correction/) makes 6 % fewer errors than tensor networks on this processor, so our decoder is **not** state of the art.
- Belief matching here is far too slow for live use, which needs roughly 1 µs per round.

**IBM repetition codes** ([Zenodo 20768087](https://doi.org/10.5281/zenodo.20768087)): 280 unseen jobs, 16.8 million shots. Logical errors fell from 1.794 % (fixed graph) to 1.728 % (online weights).

Development data had suggested no gain, so we tried to break this result (post hoc):

| Check | Result |
|---|---|
| Learned weights given to the wrong edges | Gain disappears (−0.1 %, −0.8 to 0.3). The learned differences between edges are real |
| Gain by time | Zero in the first eighth, where nothing has been learned; about 4 % in every later eighth |
| Fixed graph with three numbers tuned **with hindsight on the test data** | 1.681 %: better than online weights by 2.8 % (1.1 to 4.3) |
| Online weights on top of that better graph | **No gain** (−0.2 %, −1.0 to 0.9) |

So online learning made up for tuning that no longer fitted: the best graph for the test period assumes more measurement errors and fewer data errors than the one chosen on development data. That is useful, because hindsight is not available in practice. It is
**not** evidence that adaptive decoding beats a well-calibrated fixed decoder, and re-tuning three numbers on recent data might do as well. We did not test that.

- Setting weights from the vendor's calibration made decoding **worse** by 7.0 % (3.5 to 11.3).
- Using the learned weights at full strength was also worse (3.4 %). Only the damped version helps; the damping was chosen on development data.

## 4. Searching for synchronised environmental data

| Dataset | Individual outcomes | Readings before the measurement | Use |
|---|---|---|---|
| IBM repetition codes, above | yes, error events | device calibration (T1, T2, gate and readout errors), **not environment** | T1 |
| NPL Ramsey, above | yes, superposition | none | R1–R3 |
| Google 2022, above | yes, error events | none | D1, D2 |
| [16568030](https://doi.org/10.5281/zenodo.16568030) gamma-ray events in qubits | processed only | – | rejected |
| [19605690](https://doi.org/10.5281/zenodo.19605690) atom interferometer | yes | laser noise, no environment | rejected |
| [25009164](https://doi.org/10.5281/zenodo.25009164), [25009173](https://doi.org/10.5281/zenodo.25009173) IBM readout | yes | none | rejected |
| [7735976](https://doi.org/10.5281/zenodo.7735976) diamond defect, [22719098](https://doi.org/10.5281/zenodo.22719098) reset thresholds | no / partly | none | rejected |
| [24142014](https://doi.org/10.5281/zenodo.24142014), [18896801](https://doi.org/10.5281/zenodo.18896801), [13273331](https://doi.org/10.5281/zenodo.13273331) | yes | none found | not downloaded (8–112 GB) |

The right kind of experiment exists: [Harrington et al.](https://arxiv.org/abs/2402.03208) and [Li et al.](https://arxiv.org/abs/2402.04245) recorded particle detectors together with qubits. Our Zenodo searches found no shot-level files from either, and we could not open the journals' data statements (the site refused the request). Asking the authors is a sensible next step.

**T1 in detail.** Calibration readings improved forecasts of 674 million error-detection outcomes by 0.26 %. Its advantage over the same readings given to the wrong qubits is 0.29 % (−0.42 to 1.09), so it is not established. There were only nine calibration times. For scale, syndromes from earlier
shots of the *same* job improved forecasts by 10.7 % (but with nine calibration times the interval, −37 to 31, is too wide to conclude anything formal).

## 5. Audit of Phases 1 and 2

Recomputed with separate code from saved forecasts and raw tables. This is a check on seen data, not a new test. **No published verdict changes; several explanations and numbers do.**

| Earlier conclusion | Audit | Outcome |
|---|---|---|
| P1: vibration telemetry adds nothing meaningful to qubit history, 0.13 % | 0.13 % (0.04 to 0.20) with only 10 long blocks; sign-flip p = 0.0015 | Holds: real and tiny |
| P2: joint events, 0.57 %, not significant | Compared a tracker with a logistic model. With the *same* learner in both arms the gain is **0.000 %** (−0.29 to 0.23) | Holds, more firmly. The 0.57 % came from the learner, not the sensor |
| H1, H2: motion sensors help, 28 % and 27 % | Whole runs as units: 28 % (20 to 50) and 27 % (20 to 40); positive in 16 of 16 runs | Holds. **Published intervals were too narrow** |
| H3: harm three months later, −41 % | Negative in 4 of 4 runs, but with four runs the interval is −88 to +6 % | The direction holds; the significance was overstated |
| H4: 0.15 % detected, too small | p stays below 0.01 with all eight tests in one family | Holds |
| H5: p = 0.0002 beside an interval that includes zero | One recording held 99.96 % of the loss, so that p-value was **invalid**. Counting recordings equally: 8 of 23 improve, p = 0.95 | "Not supported" holds; ignore the published p |
| H6: two-qubit excess not replicated | Power was **3 %** for the 8 % effect and 13 % for 21 %. About 1,400 joint events are needed; there were 31. The interval's false-alarm rate was 2 %, not 1 % | It could not have worked. It is not evidence of absence |
| Two-qubit information, 0.0028 bit | 0.00280 (0.00270 to 0.00289); estimator bias is 6 × 10⁻⁸ bit | Holds |
| Remainder after vibration phase, 6 × 10⁻⁵ bit | 6.4 × 10⁻⁵ against a stricter null that keeps each qubit's own bursts; none of 40 null values comes near | Real, not an estimation artefact. The cause is still not identified |
| "At least 0.95 bit remains per atom" | Measurement noise makes this estimate too *low*. The true value lies between 0.956 and about 0.99 in the pointing runs | Holds as a floor |

**Failed controls.** Phase 1's NC3 and Phase 2's resting-apparatus control both failed as designed. In each case a flaw in the control was found, but found *after* the failure. H1 and H2 thus rest on a post hoc repair, supported by the re-test of the same law in section 1.

**Correction to Phase 2.** Its physics section calls the factor 1.99 unresolved, and its lever arms (0.204 m) come from the paper's main text, while the paper's Methods imply about 0.222–0.226 m. Read those passages together with section 1 here.

## 6. Computation

Four CPU cores, no GPU. All parts of this report take about 35 minutes, one after another.

| Part | Time | Peak memory (main process) |
|---|---|---|
| Ramsey test, 190 sessions × 7 predictors | 7.0 min | 1.8 GB |
| Google decoding, 8 × 50,000 shots | 12.8 min | 0.2 GB |
| IBM decoding, 352 jobs | 2.3 min | 0.3 GB |
| IBM telemetry | 0.6 min | 0.4 GB |
| Audit | 0.3 min | 1.1 GB |
| Post hoc checks | 8.9 min | – |

Per-block and per-shot costs were measured in Python on a shared machine, partly with other jobs running. Treat them as rough.

## 7. Is anything here new?

**Probably not in method.** Each ingredient is published:

| Ingredient | Earlier work |
|---|---|
| Physics-informed Bayesian tracking of qubit frequency | [Berritta et al. 2024](https://arxiv.org/abs/2404.09212), [binary-search tracking 2025](https://arxiv.org/abs/2501.05386) |
| This device's fluctuations and their origin | [Agarwal et al. 2025](https://arxiv.org/abs/2505.23622) |
| Decoder priors from syndromes on real hardware | [Spitz et al. 2018](https://arxiv.org/abs/1712.02360), [Remm et al. 2025](https://arxiv.org/abs/2502.17722), [Takou et al. 2026](https://arxiv.org/abs/2606.11496) (Google and IBM devices), [reinforcement learning, Sivak et al. 2024](https://arxiv.org/abs/2406.02700) |
| Decoding under drift | [DGR](https://arxiv.org/abs/2311.16214), [Bhardwaj et al. 2025](https://arxiv.org/abs/2511.09491) |
| Rotation phase in this interferometer | [d'Armagnac de Castanet et al. 2024](https://doi.org/10.1038/s41467-024-50804-0) |
| Correcting atom interferometers with classical sensors | [Cheiney et al. 2018](https://arxiv.org/abs/1805.06198), [hybrid algorithms 2025](https://arxiv.org/abs/2510.11201) |

What we did not find elsewhere, after a limited search, is narrower: a preregistered comparison of fixed, periodic, online, change-point and Bayesian predictors on the same unseen qubit sessions; the finding that shuffled calibration performs
nearly as well as real calibration on this IBM set; and the 15 mm / 1.9 mm/s ambiguity in the 2022 interferometer session. These are evaluation results on public data. Not finding an earlier example does not prove there is none, and we make no claim of priority.

## Limitations

- R1–R3 rest on two qubits of one device in one 14-hour period.
- Block times in the Ramsey data are inferred from session length. Single shots have no time stamps.
- IBM and Google data are error-correction events, not direct superposition outcomes. IBM jobs are not individually timed.
- The IBM test holds nine calibration times, so T1 could miss effects below about 0.6 %.
- I1, I2 and the audit rely on one apparatus and one laboratory.
- Everything marked post hoc or exploratory was designed after seeing results. One addition is logged in the preregistration.

## Reproduce

The Phase 1 and 2 data are needed for the audit. Phase 3 adds 0.6 GB of downloads, which unpack to about 12 GB.

```bash
uv sync --extra decoders
```

```bash
uv run --extra decoders butterfly phase3 fetch
```

```bash
uv run --extra decoders butterfly phase3 verify
```

```bash
uv run --extra decoders butterfly phase3 all
```

```bash
uv run --extra decoders butterfly phase3 report
```

Each folder in `results/phase3/` holds the numbers with commit, versions, hardware, run time and warnings.
