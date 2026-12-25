# Project Butterfly: research summary, Phases 1–3

*Status 24 December 2026, including the corrections of the [audit](INDEPENDENT_AUDIT.md).*

## In brief

**Question.** Do sensors around a quantum device tell us anything about the next measurement outcome that the device's own past outcomes do not?

**Answer so far. Not known for the case that matters**, a single superposition measurement with sensors recorded at the same time. No public data contain both. In the nearest cases we could test:

- For idle qubits shaken by a cryocooler, sensors added almost nothing (0.13 %) once about a second of qubit history was available.
- For an atom interferometer, motion sensors predicted the *share* of atoms in each output well (27–28 % of the forecast loss removed beyond sham sensors), as known physics says. The same model failed on data taken three months later.
- For superconducting qubits measured in superposition, a physics-based tracker beat physics-free ones by 1.4 % on average against the strongest of them, and by only 0.4 % on one of the two qubits. No sensor data existed there.

Nothing here suggests that quantum randomness is predictable, and nothing certifies that it is not.

## Findings by strength of evidence

### Reproduced from published work

| Finding | Source | Our result |
|---|---|---|
| Pulse-tube vibration causes excitation errors in transmons | [Kono et al. 2024](https://doi.org/10.1038/s41467-024-48230-3) | Published figures matched; vibration phase removes about 24 % of the log loss |
| Rotation and tilt shift an atom interferometer | [d'Armagnac de Castanet et al. 2024](https://doi.org/10.1038/s41467-024-50804-0) | Phase law derived twice independently. An error in our own Phase 2 version was found and corrected |
| Qubit frequency jumps between a few values | [Agarwal et al. 2025](https://arxiv.org/abs/2505.23622) | Same frequencies found |
| Error-correction priors can be learned from past syndromes | [Spitz et al. 2018](https://arxiv.org/abs/1712.02360) and others | Confirmed on Google and IBM data |

### Original experiments (known methods, new comparisons), preregistered in our repository

| Test | Result | Status |
|---|---|---|
| Vibration added to qubit history, next shot | 0.13 % (99 % CI 0.07 to 0.18); threshold 1 % | **Detectable, too small to matter** |
| Motion sensors, atom interferometer, 100 ms ahead | 26.7 % (23.4 to 30.3); 20 to 40 with whole runs as units | Supported; needed a repaired control |
| Same model, three months later | −34 % (−43 to −25) | **Failed** |
| Physics filter against averaging and change-point detection | 2.57 % (2.46 to 2.68) | Passed, **then weakened**: 1.36 % (0.74 to 1.99) against a stronger baseline, 0.4 % on one qubit |
| Physics filter against calibration schemes | 6.2 % | Supported, two qubits |
| Remembering earlier frequencies | 0.26 % | Supported, small |
| Decoder prior learned from earlier syndromes | 1.8 % fewer logical errors than the supplied prior | Supported, but no better than a standard calibration method |

### Exploratory (found after looking at data)

- Before a tracker has locked on, vibration readings do help: 25 % against 15 % of the loss in the first 50 shots.
- The advantage of online decoder weights on IBM data came from an outdated fixed graph, not from adaptation.
- Reassigning IBM calibration values to the wrong qubits predicted nearly as well as the real values.
- A sideways drift of 1.9 mm/s would explain one interferometer session that disagrees with theory.
- A small dependence between two qubits remains after vibration is accounted for (6 × 10⁻⁵ bit). Cause unknown.

### Negative and failed

- Two controls failed as designed (Phase 1 NC3, Phase 2 at-rest test). Both had design flaws that we found only afterwards.
- Telling a simulated decoder the vibration phase did not help.
- Vendor calibration data made IBM decoding 7 % worse.
- Both equivalence tests on the 2022 interferometer session failed.
- Simulations of noisy channels broke no known limit, as expected.
- Withdrawn: "at least 0.84 bit per outcome is unpredictable". A model's loss is an upper estimate of uncertainty, not a lower limit.

### Unresolved

1. **The original hypothesis**, for want of data.
2. How much results vary between devices: every qubit result rests on one device.
3. The reversed sign in the March 2023 interferometer runs.
4. Whether joint errors in two qubits exceed what shared vibration explains: the test had 3 % power.

## What was learned about method

1. **Compare with history, not with zero.** Vibration removes 24 % of the loss alone and 0.13 % beyond history.
2. **A sensor pays off only for noise faster than the qubit can reveal itself**, for sudden events, or at start-up. A formula in the [experimental proposal](EXPERIMENTAL_PROPOSAL.md) gives the size.
3. **Test on another day.** The strongest result in the project failed after three months.
4. **Strengthen the baseline before trusting a gain.** Three of our gains shrank or vanished when we did.
5. **A sham sensor must keep everything the baseline is allowed to know.** The at-rest control in Phase 2 failed on this point.
6. **Entropy left by a model is not certified randomness.**

## Data and methods

Public data only: EPFL (transmons with accelerometer), LP2N/Exail (atom interferometer), NPL (single-shot Ramsey), Google and IBM (error correction). Log loss as score; strictly chronological splits; block or run bootstrap; Holm correction; sham sensors. Code, configurations, stored results and tests are in the repository. A clean copy reproduced the stored Phase 3 numbers.

**Use of AI.** An AI assistant wrote most of the code, analysis and text under the direction of the project owner. The audit was done by the same system. No outside expert has reviewed the work.

## Where to read more

[Phase 1](REPORT.md) · [Phase 2](REPORT_PHASE2.md) · [Phase 3](REPORT_PHASE3.md) · [Phase 4](REPORT_PHASE4.md) · [Audit](INDEPENDENT_AUDIT.md) · [Proposed experiment](EXPERIMENTAL_PROPOSAL.md) · [Limitations](LIMITATIONS.md)
