# What does a sensor add to a qubit's own history? A reanalysis of public data and a protocol for a direct test

**[Author name], [affiliation]** · Draft of 24 December 2026, not peer reviewed, not submitted

> *Notes for the author, delete before posting.* A person must check every reference and number and accept responsibility; an AI system cannot be an author. An expert should read it first. Suitable venue in our judgement: preprint or workshop. No claim of priority is made anywhere, and none should be added.

## Abstract

Environmental disturbances change the error rates and frequencies of quantum devices. Whether a sensor improves the forecast of the *next* measurement outcome is a different question, because the device's own past outcomes may already reveal the disturbance. We examine this in public data. For two idle transmons with a synchronised accelerometer, the phase of the cryocooler removes about 24 % of the log loss when used alone, but only 0.13 % (99 % CI 0.07 to 0.18) beyond outcome history. In an atom interferometer, motion sensors remove a further 27–28 % of the forecast loss for the
output fractions compared with sham sensors, as the known phase law implies, yet the same fitted model fails three months later. For single-shot Ramsey data from two superconducting qubits without sensors, a filter based on the fringe equation outperforms model-free trackers; the margin is 2.6 % against preregistered baselines and 1.4 % (0.7 to 2.0) against a hidden Markov model added afterwards. We found no public dataset that combines single superposition outcomes with synchronised environmental readings, so the question remains open in its
most direct form. We give a formula for the information a sensor can add beyond history, and a protocol for measuring it. We also discuss why the entropy left by a predictive model must not be read as a bound on unpredictability.

## 1. Introduction

Superconducting qubits respond to their surroundings. Pulse-tube vibration causes correlated excitation errors [1, 2]; cosmic rays and gamma radiation cause bursts of relaxation and charge-parity switching [3–7]; and qubit frequencies jump between metastable values [8, 9]. Recent work has synchronised radiation detectors with single-shot Ramsey measurements and found shifts in average outcome right after detected events [10].

Such results establish that an environmental variable *correlates* with outcomes. Prediction asks for more. Let *y* be the next outcome, *H* the record of earlier outcomes and settings, and *E* the sensor record up to that moment. The useful quantity is the conditional mutual information *I(y; E | H)*. It can be close to zero even if *I(y; E)* is large.

We estimate it as a difference of out-of-sample log losses, in the cases where public data allow, and ask what would be needed elsewhere. We do not test whether quantum mechanics is complete. A better forecast of an outcome *probability* is compatible with ordinary quantum theory.

## 2. Data

| Set | Outcomes | Sensors | Role |
|---|---|---|---|
| Two transmons [1] | 3,100 sequences of 4,096 readouts, idle qubits | accelerometer, as vibration phase; raw traces for 10 sequences | sensor vs. history |
| Rubidium interferometer [11] | atom **fractions** per shot | gyroscope, accelerometers | known coupling; transfer in time |
| Three superconducting qubits [8] | 100 sessions of single-shot Ramsey over 13.8 h | none | history models |

We searched Zenodo, Figshare, DataCite, GitHub and the data statements of recent papers for sets with single superposition outcomes *and* sensor readings on a common clock. We found none in public (Phase 4 report, section 2). Bell-test archives hold time-stamped single outcomes without environmental records.

## 3. Methods

**Score.** Log loss in bits per outcome. "Gain" is the reduction in loss as a share of the loss of a constant forecast.

**Splits.** Chronological. Models see the past only. Time blocks, runs or sessions are the units of resampling.

**Sham sensors.** The sensor model is compared with one of equal size whose sensor record is scrambled in time.

**Physics-informed filter.** For the Ramsey data, the outcome probability follows from a fringe with fixed contrast, offsets and basis and one unknown, the current frequency. A grid filter updates the distribution of that frequency after every block of 18.8 ms, with a small probability of a jump. A variant remembers which frequencies occurred before.

**Model-free references.** Running average; Bayesian change-point detection; and, *post hoc*, a hidden Markov model with 64 states and free outcome probabilities for all 99 circuits, trained on the preceding session.

**Preregistration.** Hypotheses, thresholds and code were frozen as commits in our own repository before the test data were scored. This is weaker than a public registry. Tests within a phase share a Holm family at α = 0.01.

## 4. Results

### 4.1 A strong correlate adds little beyond history

Vibration phase alone removes 24–26 % of the loss in the transmon data. Outcome history alone removes 26–27 % with the same type of learner. Adding the first to the second gains 0.13 % (0.07 to 0.18), below the threshold of 1 % set in advance. The cryocooler is periodic, so the qubits themselves reveal its phase within about one second. In the first 50 readouts, before that happens, the sensor does better than the qubit-only tracker (25 % against 15 %; exploratory).

One preregistered negative control failed: a clock with a 10 % wrong period kept much of its skill, because records span under four periods. Controls added later behaved as required.

### 4.2 Known physics predicts well, a fitted model transfers badly

Compared with sham sensors, motion sensors read 100 ms before release remove a further 26.7 % of the forecast loss for the atom fraction (23.4 to 30.3; 20 to 40 with whole runs as units). The phase follows φ = 2kT²(T + t₀)(Ω_x a_y + Ω_y a_x), which we confirmed with a separate calculation in the rotating frame (30.150 against the published 30.150 rad per rad/s · m/s²).

Applied to a session three months later, the fitted model was worse than a constant forecast (−34 %, −43 to −25). The control with a resting apparatus first failed, because our sham also scrambled the commanded laser phase. With a corrected sham the gain persisted; that correction is post hoc.

### 4.3 The size of a gain depends on the baseline

| Bits per outcome | Qubit 2 | Qubit 4 |
|---|---|---|
| Fixed calibration | 0.945 | 0.981 |
| Best preregistered model-free tracker | 0.874 | 0.977 |
| Hidden Markov model (post hoc) | 0.865 | 0.967 |
| Physics-informed filter with memory | 0.843 | 0.963 |

![Figure 1](results/phase4/figures/p4_fig1_baseline.png)

*Figure 1. Advantage of the physics-informed filter over the best method without physics, pooled over two qubits and 95 sessions. Bars: 99 % confidence intervals, clustered in groups of five sessions.*

The filter was better than every reference. But the advantage falls from 2.57 % (2.46 to 2.68) to 1.36 % (0.74 to 1.99) once a reference is allowed to remember recurring states. By qubit it is then 2.3 % and 0.4 %. A second random start gave 1.42 % (0.79 to 2.04). A margin over simple averaging mostly measures how poor averaging is for a qubit that jumps.

### 4.4 Model loss is not a randomness bound

The mean loss of 0.84 bit on qubit 2 hides a range from 0.22 to 1.00 bit between circuits, and the most confident 1 % of outcomes were guessed correctly 96 % of the time. Since the expected log loss of any model is at least the conditional entropy, such values bound the entropy given the same history from *above*. Lower bounds valid against any side information, including any environmental sensor, need other assumptions, for example a Bell violation [12]. We state this because the opposite
reading appeared in an earlier version of our own report.

## 5. When can a sensor help?

Take a Ramsey measurement at the steepest point of a fringe with visibility *V* and small phase noise of variance *σ²* that forgets its value with correlation time *τ* (in shots). The best linear filter on past outcomes leaves a phase variance *P*, the positive root of

V²P² + (1 − a² − V²q)P − q = 0,  a = e^(−1/τ),  q = (1 − a²)σ².

A sensor that explains a share *r²* of what remains adds approximately

**Δ = V² r² P / (2 ln 2) bits per shot.**

![Figure 2](results/phase4/figures/p4_fig2_design.png)

*Figure 2. Information a perfect sensor adds beyond history. Lines: formula. Points: simulated qubits (synthetic data). V = 0.9.*

Simulations agree within 5 %. For σ = 0.1 rad, a perfect sensor adds 0.006 bit per shot if the noise is fast, but 0.0009 bit if it lasts 10,000 shots. For rare events, such as muon impacts, the gain is large just after an event and negligible on average: a jump of 0.1 in probability is worth 0.046 bit per event and about 10⁻⁸ bit per shot overall. The expression follows from standard Kalman filtering; we give it as a planning tool and not as a new result.

## 6. A direct test

We propose interleaved Ramsey sequences on opposite sides of the fringe, echo and state-preparation shots, on at least two devices and three cooldowns each, with six preregistered sensor families (vibration, magnetic field, mains, control electronics, temperature and cryogenics, ionising radiation) on a common clock. A phase shift must act with opposite sign on the two sides of the fringe; relaxation and readout drifts do not. Sources are switched on and off at random, and hidden test signals show what the analysis can detect. The smallest effect of interest, 0.001 bit per shot,
needs about 51,000 independent shots; the number of independent time blocks is the real limit. Details are in the accompanying protocol.

Radiation data of the required kind have been recorded [10] but are not public. They could answer the question for that source without a new experiment.

## 7. Limitations

- Each qubit result rests on one device in one laboratory; the Ramsey test covers two qubits in one night.
- The transmons in 4.1 were idle. That experiment concerns excitation errors, not superposition outcomes.
- The hidden Markov comparison is post hoc, uses two random starts and a shorter training set than the physics model. A better reference may reduce the margin further.
- Several datasets were examined. Error rates are controlled within families of preregistered tests only.
- We may have missed datasets that are not indexed, and some archives could be searched only through their catalogues.
- Unexplained: a reversed sign of the rotation–tilt term in one group of interferometer runs.

## 8. Conclusion

In the public data we examined, a sensor that correlates strongly with qubit errors added almost nothing once the qubit's history was used. This need not hold for fast or sudden disturbances. Deciding that requires shot-level superposition outcomes and sensor traces on one clock, and we encourage groups that have them to release them.

## Statements

**Data and code.** All data are public; sources are listed below. Code, stored results, preregistrations and failed controls: [repository link].
**Use of AI.** An AI assistant wrote most of the code and drafted this text under the direction of [author]. [Author] checked [state exactly what was checked].
**Funding, interests.** [to be completed]
**Acknowledgements.** We thank the authors of [1], [8] and [11] for publishing their data. They have not reviewed this work.

## References

1. S. Kono *et al.*, Mechanically induced correlated errors on superconducting qubits with relaxation times exceeding 0.4 ms, *Nat. Commun.* **15**, 3950 (2024). [doi](https://doi.org/10.1038/s41467-024-48230-3); data [10.5281/zenodo.11034817](https://doi.org/10.5281/zenodo.11034817)
2. H. P. Binney *et al.*, Distinguishing types of correlated errors in superconducting qubits (2026). [arXiv:2603.16494](https://arxiv.org/abs/2603.16494)
3. A. P. Vepsäläinen *et al.*, Impact of ionizing radiation on superconducting qubit coherence, *Nature* **584**, 551 (2020). [arXiv:2001.09190](https://arxiv.org/abs/2001.09190)
4. C. D. Wilen *et al.*, Correlated charge noise and relaxation errors in superconducting qubits, *Nature* **594**, 369 (2021). [arXiv:2012.06029](https://arxiv.org/abs/2012.06029)
5. M. McEwen *et al.*, Resolving catastrophic error bursts from cosmic rays in large arrays of superconducting qubits, *Nat. Phys.* **18**, 107 (2022). [arXiv:2104.05219](https://arxiv.org/abs/2104.05219)
6. P. M. Harrington *et al.*, Synchronous detection of cosmic rays and correlated errors in superconducting qubit arrays, *Nat. Commun.* **16**, 6428 (2025). [arXiv:2402.03208](https://arxiv.org/abs/2402.03208)
7. X. Li *et al.*, Cosmic-ray-induced correlated errors in superconducting qubit array, *Nat. Commun.* **16**, 4677 (2025). [arXiv:2402.04245](https://arxiv.org/abs/2402.04245)
8. A. Agarwal *et al.*, Fast-tracking and disentangling of qubit noise fluctuations using minimal-data averaging and hierarchical discrete fluctuation auto-segmentation (2025). [arXiv:2505.23622](https://arxiv.org/abs/2505.23622); data [10.5281/zenodo.24310750](https://doi.org/10.5281/zenodo.24310750)
9. P. V. Klimov *et al.*, Fluctuations of energy-relaxation times in superconducting qubits, *Phys. Rev. Lett.* **121**, 090502 (2018). [arXiv:1809.01043](https://arxiv.org/abs/1809.01043)
10. A. R. Castelli *et al.*, Superconducting-qubit decoherence correlated with detected radiation events, *Phys. Rev. Applied* **26**, 044052 (2026). [doi](https://doi.org/10.1103/ddyy-t37l)
11. Q. d'Armagnac de Castanet *et al.*, Atom interferometry at arbitrary orientations and rotation rates, *Nat. Commun.* **15**, 6406 (2024). [doi](https://doi.org/10.1038/s41467-024-50804-0); data [10.5281/zenodo.11543715](https://doi.org/10.5281/zenodo.11543715)
12. S. Pironio *et al.*, Random numbers certified by Bell's theorem, *Nature* **464**, 1021 (2010). [doi](https://doi.org/10.1038/nature09008)
