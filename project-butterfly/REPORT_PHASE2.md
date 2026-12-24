# Project Butterfly — Phase 2 report

**Question:** can physical sensors predict the outcome of a measurement on a quantum superposition, better than past outcomes can?

Phase 1 did not test this, because its qubits were idle. The [Phase 1 report](REPORT.md) and its negative results are unchanged. Hypotheses,
data splits and thresholds were frozen in [PREREGISTRATION_PHASE2.md](PREREGISTRATION_PHASE2.md) (commit `d60da37`) before any held-out
outcome was scored. Four deviations are logged there.

## Answer

**Yes for the probability, no for the individual outcome.** In an atom interferometer that was being rotated by hand, motion sensors
predicted the *fraction* of atoms found in one state far better than history did, even 100 ms before the atoms were released. This is
known physics: rotation shifts the interferometer phase. The result of each single atom stayed almost completely
unpredictable: at least 0.95 of 1 bit would remain even if the fraction were known exactly.

**The relation did not survive three months.** Applied to a later session of the same apparatus, the same model was worse than a
constant guess.

## Preregistered results

Gain = extra loss removed by real sensors compared with sham sensors, as a share of the loss of a constant forecast. All models have equal
size and see the same history.

| Test | Gain (99 % CI) | Smallest meaningful effect | Verdict |
|---|---|---|---|
| **H1** Sensors during the interferometer | 28.0 % (24.4 to 31.9) | 5 % | **Supported** (re-test of a published relation) |
| **H2** Sensors 100 ms before release | 26.7 % (23.4 to 30.3) | 5 % | **Supported** |
| **H3** Unseen conditions | −34.1 % (−43.0 to −25.2) | 5 % | **Not supported**; sensors did harm |
| **H4** Sudden hammer strikes, transmon | 0.15 % (0.09 to 0.22) | 1 % | Detected, **too small to matter** |
| **H5** Calibration drift, gravimeter, 1 h ahead | 0.35 % (−0.85 to 0.35) | 5 % | **Not supported** |
| **H6** Two-qubit same-shot excess, new run | −8.8 % (−49.9 to 40.0) | 10 % | **Not replicated, but underpowered** |
| **H7** Adaptive decoding after a noise change (*simulation*) | 14.5 % (14.1 to 14.8) | 5 % | **Supported in simulation** |

H1–H6 share one Holm family (α = 0.01). H7 stands apart because it is simulated.

## 1. Superposition measurements

**Data.** [Zenodo 11543715](https://doi.org/10.5281/zenodo.11543715), from
[d'Armagnac de Castanet et al. 2024](https://doi.org/10.1038/s41467-024-50804-0). A laser pulse puts each rubidium atom in a superposition of two states, a second
swaps them and a third recombines them. A gyroscope and accelerometers on the apparatus were recorded in the same data stream. We tested
on 4,339 shots from 16 later runs, plus 2,000 shots from June.

![Gains and controls](results/phase2/figures/1_atoms.png)

**How early is the warning?** With the mirror fixed to the apparatus, sensors and history together removed 87 % of the error at release, 74 % at 100 ms before, 39 % at 400 ms
and 27 % at 800 ms. History alone removed about 16 %.

![Lead time](results/phase2/figures/2_lead.png)

**What is left for a single atom?**

| Bits of uncertainty per atom | Mirror fixed | Mirror counter-rotated |
|---|---|---|
| Constant forecast | 0.9998 | 0.9995 |
| History only | 0.9971 | 0.9971 |
| Sensors + history | 0.9849 | 0.9872 |
| Fraction known exactly | 0.9825 | 0.9559 |

### Trying to break H1 and H2

- **A control failed first.** With the apparatus at rest, sensors still "gained" 3.7 % (2.4 to 5.7). By our own rule this blocked the claim
  until explained. Cause: our sham also scrambled the commanded laser phase, which every model should know.
- **Stricter sham (post hoc).** Moving only the raw sensor record leaves H1 at 28.1 % and H2 at 26.6 %. At rest the gain falls to 1.5 %.
- **Previous shot's sensor (post hoc).** This keeps all slow information about the apparatus. H1 stays at 27.2 %, H2 at 26.6 %. At rest the gain is 0.4 % (−0.0 to 1.2),
  or 0.6 % (0.1 to 1.3) at 100 ms lead. The remainder at rest is therefore mostly knowledge *that* the apparatus is at rest.
- **Another run's sensor** makes forecasts worse (−16.4 %).
- **Simulated outcomes on real sensor data:** true effects were found and null worlds gave no gain.
- **Learner:** boosted trees agree (30.7 %). Linear regression finds almost nothing (2.6 %, −1.3 to 6.3), because the relation is a fringe, not a line.

### Why H3 failed

H3 pooled two conditions that behaved in opposite ways.

| Condition | Gain |
|---|---|
| Rotation twice as large as in training | +82.8 % (72.0 to 89.8) |
| Same apparatus three months later | −41.3 % (−48.9 to −34.5) |

June was not unpredictable. A model trained on two June runs predicted the other two well (post hoc). When the published phase formula was fitted to
each session, the term in rotation squared kept its size (69.6 and 69.2 rad per (rad/s)²), but the term that multiplies rotation by tilt went from
−6.3 to +14.8. (June used one fixed laser phase, so its overall sign is undetermined; we chose the sign that matches the first term.) Refitting only the offsets on up to 120 new shots did not rescue the old model. **A
sensor model needs its own calibration checks; the sensor alone does not reveal that its meaning has changed.**

![Transfer between sessions](results/phase2/figures/3_transfer.png)

### Unresolved

With the published constants, our version of the phase formula fitted poorly. With free coefficients the same formula explains 93 % of
the training variance in the fixed-mirror runs, but the rotation–tilt term comes out **1.99 times** the expected value (60.0 ± 0.4 against 30.2). In those runs the
gyroscope scale is right to about 2 % by an independent check. We do not know the cause. An error in our reading of the file conventions is more likely than
an error in the paper.

## 2. Early warning under changing conditions

| Condition | Data | Do sensors beat history? |
|---|---|---|
| Sudden disturbance | Real, transmon | Slightly: 0.15 % |
| Cold start | Real, transmon | Between the first and second strike, yes: 0.63 % (0.19 to 1.09), while history was worse than a constant |
| Cold start | Real, atoms | An existing calibration works at once in the same season (65 % of error removed after 10 shots; history 26 %; post hoc). It does harm three months later. Models trained only on the first 10–120 shots of a run did not beat a constant guess, with or without sensors |
| Calibration drift | Real, gravimeter | No |
| Unseen amplitude | Real, atoms | Yes, at twice the rotation |
| Unseen session | Real, atoms | **No, harmful** |
| Noise frequency × 4 | **Simulated only** | Yes: history drops below a constant, the sensor keeps working |
| Noise amplitude × 2.5, irregular bursts | **Simulated only** | Yes |
| Hidden phase drift, reversed coupling | **Simulated only** | **No, harmful** |

![Simulated regimes](results/phase2/figures/7_regimes.png)

We found no authentic data with both outcomes and telemetry for noise-frequency changes or irregular interference.

### Hammer strikes (H4)

Data: [Zenodo 11034817](https://doi.org/10.5281/zenodo.11034817), run 321, from [Kono et al. 2024](https://doi.org/10.1038/s41467-024-48230-3).

![Strike response](results/phase2/figures/4_shock.png)

- **The 1 % threshold could not have been reached.** Errors are so rare that even perfect knowledge of the schedule removes only about 0.8 % beyond a recalibrated constant. We should have
  computed this before choosing the threshold.
- The held-out error rate was higher than in training (0.91 % against 0.59 %). All models therefore predict too low.
- The qubit reached half its peak response about 72 ms (55 to 74) after the accelerometer, so an alarm with 20 ms delay would come before nearly all of the excess errors.
  A qubit-only alarm caught 66 % of strikes, typically after 311 ms, and would come before 35 % of the excess. It gave 0.22 false alarms per second against a planned 0.1.
- **Limits:** the accelerometer trace is one separate recording that shares a trigger, so the 72 ms may contain a timing offset. The published air-shot vibration file is a
  byte-for-byte copy of the strike file, so that sensor control does not exist. The qubit showed no response to the air shot (z = −2.1, wrong direction).

### Drift (H5)

Data: [Zenodo 4279110](https://doi.org/10.5281/zenodo.4279110), from [Cooke et al. 2021](https://doi.org/10.5194/gi-10-65-2021). One disturbed 70-row recording carried 99.96 % of the pooled loss, so the
preregistered number says little. Without it (post hoc) the gain is −0.3 % (−0.9 to 0.3), and sensors helped in 8 of 23 recordings. The test could have detected about 60 nm/s² per kelvin, but not 20. The
instrument already corrects for pressure and tilt, so this concerns *leftover* drift only.

## 3. The unexplained two-qubit correlation

**Best explanation: both qubits feel the same burst, which lasts several milliseconds. We found no sign of measurement crosstalk.** This rests mostly on Phase 1 data, so it is exploratory.

![Two-qubit timing](results/phase2/figures/5_pairs.png)

| Explanation | Prediction | Observed |
|---|---|---|
| Chance | No excess on new data | Run 833: −8.8 %, but ±45 % from only 31 joint events, so an effect of the Phase 1 size can be neither confirmed nor excluded |
| Steep shared profile | Raw ratio inflated | **Partly.** In run 751 the correction reduces the excess from 21 % to 8.4 % (6.7 to 10.2) |
| Direct coupling or crosstalk | Spike at zero offset only | **No spike.** Zero offset lies 7 % *below* the shared-rate prediction (−8.7 to −5.3) |
| Shared burst rate | Cross-correlation follows each qubit's own autocorrelation | **Yes,** ratio 0.95–0.98 at offsets of 1–8 ms |
| Correlated readout noise | IQ noise correlated | No: 0.007 ± 0.006 |
| Readout shift from the other qubit | Ground-state cloud moves | At most 0.03 of its width |
| Ambiguous labels | Excess vanishes with strict labels | No: 7.1 % against 7.4 % |

When both qubits are prepared in the ground state, joint "errors" occur 6.5 times too often. At first sight that is crosstalk. But one shot apart they are just as frequent (7.6 times), and the excess
fades within about 50 shots. That is a burst, not crosstalk.

Phase 1 left a residual of 6 × 10⁻⁵ bits. Bursts that vary in strength and timing from cycle to cycle, which an average phase profile cannot capture, are sufficient to explain it. We have not shown that they are the *only* contribution, and the small deficit at zero offset
is unexplained. Showing a cause would need an experiment that changes one factor.

## 4. Recovery when the noise is unknown or changes (simulation)

A distance-5 surface code (Stim, PyMatching) starts with one noise mechanism, which then changes without notice. There were six mechanisms with 20 repeats each.

![Decoders](results/phase2/figures/6_decoders.png)

| After the change | Loss from keeping old weights, vs. knowing the new noise | Re-learning from syndromes, after 4,000 shots |
|---|---|---|
| Idle errors dominate | 43 % of failures avoidable | Avoids 27 % |
| Two bad qubits | 36 % | Avoids 30 % |
| Measurement errors dominate | 35 % | Avoids 14 % |
| Bit flips dominate | 18 % | Avoids 11 % |
| Same mix, twice as strong | None | 1 % worse |
| Random bad shots | None | **5 % worse** |

- **Decoding is fairly robust.** The wrong weights still beat no correction by a wide margin. What matters is *which* errors become common, not how common all of them are.
- **Being told that a change happened helps:** 7–10 % fewer failures from 500 to 4,000 shots after it. A random false alarm gives 1–2 %. This is the realistic value of a sensor here, and it assumes a perfect one.
- **It can also hurt.** When the change does not alter the error mix, discarding old data causes up to about 22 % more failures at 500 shots.
- **There is a hard limit.** If a channel's flip probability silently jumps from 5 % to 95 %, a five-fold repetition code without known test bits is right 0.1 % of the time. With five test bits it is right 99.8 %. No
  method can tell p from 1 − p from the data alone. No theoretical bound was beaten.

## What the evidence supports

| Claim | Status |
|---|---|
| Motion sensors predict superposition measurement *probabilities* beyond history | Supported: one apparatus, deliberate motion |
| They do so before the superposition exists | Supported, up to 800 ms, fading |
| Ambient conditions at rest matter | Little or nothing detected (0.4–1.5 %, one run) |
| Individual quantum outcomes are predictable | **No evidence.** The data hold ensemble fractions, so this was not directly tested |
| A sensor model keeps working in a new session | **Contradicted** here |
| Housekeeping sensors predict leftover gravimeter drift | Not supported; effects below about 60 nm/s² per kelvin could be missed |
| The two-qubit residual is readout crosstalk | Evidence against |
| Re-learning decoders cope with unknown noise | In simulation, when the error mix changes |

## Limitations

- "Environment" in H1–H3 means **strong rotation by hand**, not everyday laboratory noise.
- One atom interferometer, one gravimeter and one transmon laboratory. We found **no public superconducting-qubit superposition data with synchronised sensors**.
- H1 was known from the paper. The new parts are the matched history comparison, the lead times and the transfer failure. We make no claim of priority.
- The stream lacks a few per cent of its samples, so lead times are uncertain by a few ms per 100 ms.
- Everything marked post hoc was designed after seeing results.

What a laboratory would need to measure to settle the open questions is in [LAB_SPECIFICATION.md](LAB_SPECIFICATION.md).

## Datasets examined and not used

| Dataset | Reason |
|---|---|
| [4785127](https://doi.org/10.5281/zenodo.4785127) AGE-110 gravimeter | Appears to be a classical optical instrument, not atoms (our inference) |
| [7043392](https://doi.org/10.5281/zenodo.7043392), [7245500](https://doi.org/10.5281/zenodo.7245500) | Processed summaries, no shots |
| [19592552](https://doi.org/10.5281/zenodo.19592552), [25085587](https://doi.org/10.5281/zenodo.25085587) | No environmental sensor data |
| Public random bitstreams | No synchronised telemetry, so they cannot test the hypothesis |

## Reproduce

About 1.6 GB of downloads beyond the Phase 1 data, which are also needed (see the [README](README.md)). The analyses take about 15 minutes on four CPU cores.

```bash
uv run butterfly phase2 fetch
```

```bash
uv run butterfly phase2 verify
```

```bash
uv run butterfly phase2 all
```

```bash
uv run butterfly phase2 report
```

Each folder in `results/phase2/` holds the numbers with their commit, versions, hardware, run time and warnings. `pairs_main` was run twice (deviation D4) with identical results.
