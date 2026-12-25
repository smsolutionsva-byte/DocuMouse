# Independent audit of Phases 1–3

**How independent is this?** Not fully. The same AI system that did the work wrote this audit, in the role of an outside reviewer. It used new code where that mattered, a clean copy of the repository, and the original papers. It can find errors; it cannot replace a human expert who has no stake in the project. We recommend asking one.

The reports of Phases 1–3 are unchanged. Corrections stand here. New numbers come from `butterfly phase4 all` and are saved in [results/phase4](results/phase4). All new tests are **post hoc**.

## Verdict

**Accept as a careful reanalysis of public data, after two corrections. It is not evidence for the original hypothesis and not a discovery.**

| | Finding | Severity |
|---|---|---|
| **A1** | "At least 0.84 bit per outcome remained" states an upper estimate as if it were a lower limit | **Major, claim withdrawn** |
| **A2** | The best physics-free baseline in Phase 3 was too weak. Against a stronger one the advantage falls from 2.6 % to 1.4 %, below our own 2 % threshold | **Major, verdict downgraded** |
| **A3** | The decoder gain (D1) is measured against the weaker of two priors in the archive | Moderate, wording |
| **A4** | One piece of evidence for the interferometer correction is circular | Moderate, evidence reduced |
| **A5** | Preregistration was not verifiable by outsiders | Moderate, process |
| **A6** | The main test covers two qubits of one device in one night | Moderate, scope |
| **A7** | No data leak found; every number we re-ran was reproduced exactly | – |

## A1. The claim of 0.84 unpredictable bits

Phase 3 says: *"At least 0.84 of 1 bit per outcome remained under our best model."* **"At least" is wrong.**

A model's average log loss is never lower than the true remaining uncertainty, apart from sampling error. So 0.84 bit is an **upper estimate** of what is unpredictable from the past record we used. A better model, a longer history or a good sensor could lower it. Nothing in the data gives a lower limit.

The average also hides large differences (ten test sessions):

| | Qubit 2 | Qubit 4 |
|---|---|---|
| Log loss of our best model | 0.844 bit | 0.965 bit |
| Best and worst of 99 circuits | 0.22 and 1.00 bit | 0.55 and 0.99 bit |
| Most confident 1 % of shots | guessed right 96 % of the time | guessed right 88 % |
| All shots | guessed right 69 % | guessed right 58 % |
| The same expressed as min-entropy, against this model only | 0.53 bit | 0.79 bit |
| Largest gap between forecast and observed frequency | 0.025 | 0.049 |

For cryptography the last kind of figure matters, and it is lower than 0.84 even against our simple model.

**Three quantities that must not be mixed:**

| | Meaning | Direction | Needs | Do we have it? |
|---|---|---|---|---|
| **Empirical prediction limit** | the best *we* could do | upper estimate of uncertainty | data and a model | Yes: 0.84 / 0.96 bit |
| **Statistical entropy estimate** (e.g. NIST SP 800-90B) | what standard tests find | also not a lower limit | assumptions about the source | No |
| **Certified bound** | the best *anyone* could do | true lower limit on uncertainty | a Bell violation with separated stations and free settings, or a verified device model; finite-sample proof | **No, and this data cannot give one** |

For contrast we recomputed the public [Munich Bell-test events](https://doi.org/10.5281/zenodo.22936123): S = 2.25 ± 0.05 and 2.20 ± 0.05 for the two entangled states in April 2016. With average S = 2.22, nobody could guess one party's outcome more than 94 % of the time, *whatever* they had measured beforehand, given the assumptions of that test.
That is a statement of a different kind, even though the number looks weaker. (It holds at the point estimate; it is not a finite-sample certificate.)

**Corrected sentence:** *Our best model left an average log loss of 0.84 bit per outcome on qubit 2 and 0.96 on qubit 4. This shows what we could not predict, not what is unpredictable.*

The same applies to Phase 2's "at least 0.95 of 1 bit per atom". It limits only what information **shared by all atoms in a shot** could reveal. Phase 3's table should not have called it a floor.

## A2. Was the baseline fair?

Phase 3 compared a Bayesian filter that knows the fringe equation with "model-free" predictors: a running average and change-point detection. Neither can remember that the qubit jumps between a few recurring states. A hidden Markov model can, and needs no physics.

We trained one with 64 states on the previous session and tested it on all 95 test sessions. The number of states was chosen on qubit 0.

| Bits per outcome | Best earlier baseline | **Hidden Markov model** | Physics filter |
|---|---|---|---|
| Qubit 2 | 0.874 | **0.865** | 0.843 |
| Qubit 4 | 0.977 | **0.967** | 0.963 |

![Advantage of the physics model](results/phase4/figures/p4_fig1_baseline.png)

- The advantage of the physics model is **1.36 % (99 % CI 0.74 to 1.99)** instead of 2.57 %.
- The two qubits differ: 2.3 % for qubit 2 (better in 66 of 95 sessions), only **0.4 %** for qubit 4 (71 of 95).
- Another random start chose 32 states and gave 1.42 % (0.79 to 2.04), so the upper limit lies at about 2 % either way.
- The direction holds. The preregistered statement "at least 2 %" does not survive.
- Limits of this check: two random starts, 25 training rounds, and training on one session, while the physics model was calibrated on the first five. An even better physics-free model may exist.

**Revised verdict for R1:** *a physics-informed filter was better than every baseline we tried, but the margin depends on baseline and qubit: 0.4 % to 3 % in log loss.* As a preregistered test against the baselines named in advance, R1 stays recorded as passed.

## A3. Decoder comparison

The archive holds two sets of priors. Phase 3 used only the circuit-based one as reference.

| Belief matching with… | Mean logical error |
|---|---|
| Circuit-based prior (our reference) | 12.90 % |
| **Our adaptive prior** | **12.67 %** |
| Correlation-based (p_ij) prior from the archive | 12.63 % |
| Published decoder | 12.50 % |

So adaptation does no better than a standard correlation-based calibration (it was slightly worse). It is not an improvement on existing practice. D2 (not shown to match the published decoder) and the explanation of D3 (outdated baseline) stand.

## A4. Mathematics

| Item | Check | Result |
|---|---|---|
| Rotation phase of the interferometer | New derivation: numerical trajectories in a rotating frame, both axes | 30.1499 against 30.1500: **confirmed**, factor 2 included |
| Why one factor is 2 and not 3 | The accelerometer on the mirror sees the rotation and its signal is subtracted | Explained; without the subtraction the factor is 3 |
| "Fit with both axes gives 1.003" | The two rotation axes are nearly proportional, so this follows almost by algebra from the one-axis fit (2.041 ÷ 2.041) | **Circular. Not independent evidence** |
| Independent support that remains | The separately logged second axis gives 0.987. A gyroscope wrong by 2 would also change two other effects by 4; they change by 2.05 (1.73 to 2.35) and 2.01 | The correction holds with less support than stated |
| Opposite sign in March 2023 | – | **Still unexplained** |
| 2022 session (I1, I2) | – | Both failed, as published. The 1.9 mm/s drift is a guess that fits, not a finding |
| Bayesian filter | Written again from the report's text | 0.8468107 bit in both versions |
| Bell and guessing formulas | Checked against published values | Agree. The 50 % limit at the maximum violation needs quantum theory; without it the limit is 79 % |

## A5. Statistics and process

| Question | Answer |
|---|---|
| **Leakage** | None found. Forecasts for a block use earlier blocks only; changing future outcomes leaves them unchanged. Hyperparameters came from qubit 0, recorded in the same sessions, but its outcomes are almost unrelated to those of qubits 2 and 4 (correlation below 0.008) |
| Were circuits really interleaved? | The archive does not say. The correlation between circuits falls smoothly from 0.095 at the same shot index to 0.012 at 1,000 shots, so yes. Otherwise "past block" would mean something else |
| Blocks as units | Gains are correlated from one session to the next (0.23 and 0.60). Groups of five sessions, as used, are adequate |
| Preregistration | A git commit, made by the party that already held the data. No outsider can verify that nothing was looked at. **Use OSF or a similar registry in future** |
| Failed or repaired controls | NC3 in Phase 1 and the at-rest control in Phase 2 failed and were repaired afterwards. H1 and H2 therefore rest partly on post hoc work. Reported openly |
| Invalid or weak tests | H5's p-value is invalid; H6 had 3 % power; T1 had nine calibration times. None of them shows that an effect is absent |
| Number of choices | Many datasets, models and checks. Only results marked "preregistered" had their error rate controlled, and only within a phase |

## A6. Provenance and literature

- Sources are public archives with DOIs. All 34 arXiv numbers cited exist and match their titles and authors. All DOIs resolve to the cited works.
- The Figshare archive examined in Phase 4 shows no licence in its record. Ask before redistributing it.
- We did not read every cited paper in full. Some publisher sites refused our requests, and there the text of preprints was used.
- **Novelty:** none of the methods is new. Anyone who quotes this project should cite the original experiments first.

## A7. Reproducibility

We cloned the published version into an empty directory, linked the raw data, installed from the lock file and ran it.

| Check | Result |
|---|---|
| Test suites (core, noise, quantum, Phase 2, Phase 3) | all pass |
| Phase 3 analyses rerun | 7 runs: 2,236 stored numbers compared, **no difference** |
| Headline values in REPORT_PHASE3 compared with stored results | 39 of 39 match |

Not rerun from the clean copy: Phase 1 and Phase 2 analyses, the Google decoding (13 min) and the Phase 3 post hoc checks. This was one machine type (Linux); Windows remains untested.

## What each claim is worth now

| Claim | Status after audit |
|---|---|
| Pulse-tube phase predicts transmon excitation (P1) | **Reproduced**, known effect |
| Vibration adds only 0.13 % beyond history | **Stands**, one device |
| Motion sensors predict interferometer fringes (H1, H2) | **Stands** with post hoc control; known physics |
| The same model works three months later (H3) | **Failed** |
| Sudden impacts: 0.15 % (H4) | **Stands**, too small to matter |
| Gravimeter calibration (H5), two-qubit excess (H6) | **No conclusion** |
| Corrected interferometer rotation law | **Derivation confirmed**; support in data weaker than stated |
| Physics filter beats model-free baselines by at least 2 % (R1) | **Downgraded**: 1.4 % against the stronger baseline; 0.4 % on one of the two qubits |
| Filter beats fixed calibration by 6.2 % (R2); memory helps by 0.26 % (R3) | **Stands**, two qubits |
| Adaptive decoding prior (D1) | **Reworded**: better than the supplied circuit prior, no better than standard correlation-based calibration |
| "At least 0.84 bit remains" | **Withdrawn**, replaced by the sentence in A1 |
| Environmental telemetry predicts single superposition outcomes beyond history | **Never tested.** No public data allow it |
