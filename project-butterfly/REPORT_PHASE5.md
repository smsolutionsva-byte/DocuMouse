# Phase 5: a qubit nobody measured

## Summary

1. **We found strong signs of an unmeasured qubit in a public dataset.** The record holds outcomes of qubits 0, 2 and 4 of IBM's `ibmq_lima`. Outcomes of qubits 0 and 2 are linked within the same shot, and the link is gone one shot (95 µs) later.
   Its shape shows a third party that is occasionally excited and then shifts both qubits, by **42.5 and 48.7 kHz** (±1.2). IBM's published chip data say that qubit 1, which touches both and was not recorded, should shift them by **42.7 and 48.9 kHz**. The sizes were frozen as a
   prediction and held on data we had not analysed. **One thing does not fit: the direction.** Read literally, the data say that both frequencies go *down*; the published couplings say *up*. Until this is explained, qubit 1 is the leading candidate and not a proven cause (section 3).
2. **For this chip, slow environmental sensors are nearly worthless.** From outcomes alone we can bound what *any* sensor of *any* slow influence could add: at most 0.9 %, 1.5 % and 0.5 % of the remaining surprise on qubits 0, 2 and 4. This contradicts the hope behind Phases 1 to 4.
3. **We were wrong several times on the way**, and the record shows it: a preregistered prediction failed on qubit 4, a replicated effect had a different cause than we first thought, and the hidden-qubit idea was rejected before it was formulated correctly.
4. **Quantum randomness is untouched.** The hidden cause is ordinary hardware. Knowing it changes single outcomes very little.

Phase 4 said that more computation would not help. That was wrong: the public data still held answers, but to a different question.

## 1. The question we had asked wrongly

Phases 1 to 4 looked for a sensor whose readings predict quantum outcomes. No public dataset has such a sensor next to individual outcomes, so the search stalled. Phase 5 turns the question round: **if any sensor could help, what trace would that leave in the outcomes themselves?**

- **A slow influence** is the same for two shots in a row, so the two outcomes agree more often than forecast. The size of this excess limits what knowing the influence could add, without naming it.
- **A fast influence shared by two qubits** links their outcomes in the same shot.
- **A fast influence on one qubit alone** leaves no trace in outcomes. Neither does an influence that follows a pseudorandom rule.

## 2. Preregistered results

Rules: [PREREGISTRATION_PHASE5.md](PREREGISTRATION_PHASE5.md). Data: 95 sessions of [Zenodo 24310750](https://zenodo.org/records/24310750), recorded in August 2023; development on qubit 0, tests on qubits 2 and 4. Older filters had already been scored on these data; the new quantities had not. Intervals are 95 %.

| Test | Qubit 2 | Qubit 4 | Verdict |
|---|---|---|---|
| **T1** Tracking every shot lowers log loss by more than 0.5 % against Phase 3 | 2.84 % (2.54 to 3.14) | 0.37 % (0.33 to 0.40) | **Refuted on qubit 4**, so not confirmed. Its coherence is too short for the frequency to matter much |
| **T2** A perfect sensor of any slow influence adds less than 2 % | 1.49 % (1.39 to 1.59) | 0.50 % (0.43 to 0.57) | **Confirmed** |
| **T3** Two-shot excess below 0.01 | 0.0051 (0.0045 to 0.0057) | 0.0019 (0.0016 to 0.0023) | **Confirmed** |
| **T4** Two qubits share less than 3 % of their dephasing | 0-2: 1.75 % (1.05 to 2.50); 2-4: −0.14 % (−0.75 to 0.49) | 0-4: 0.22 % (−0.77 to 1.20) | **Confirmed**, but 0-2 is not zero |
| **T5** A free-form learner gains less than 0.1 % over the tracker | 0.019 % | 0.002 % | **Confirmed.** In a synthetic check it found only a quarter of a planted effect worth 0.05 %, so smaller effects can escape it |

![What better information could still remove](results/phase5/figures/p5_fig1_budget.png)

*The fourth row is a model estimate for a sensor that sees every phase kick inside a shot. The last row assumes quantum mechanics and a trusted measurement ([Yuan et al. 2015](https://arxiv.org/pdf/1505.04032)).*

Tracking each shot also changes the picture of the device: the fitted coherence time of qubit 2 rises from 66 to 114 µs. The older filter had counted unresolved frequency jumps as randomness.

## 3. The hidden qubit

T4 had left one number that we did not predict: qubits 0 and 2 share something.

| Step | What we did | Outcome |
|---|---|---|
| F1 | Repeated T4 on unused sweeps, rule frozen | Replicated: 2.30 % (1.63 to 2.99); control −0.30 % |
| Mechanism | Split the link into four patterns by waiting time | Mostly **not** shared phase noise |
| Direct coupling of 0 and 2 | Exact two-qubit model | Rejected: about 0.1 kHz, no improvement |
| Energy lost together | Z outcomes of the same shots | Rejected: correlation −0.0003 ± 0.0001; joint energy loss in 2.5 % of shots would give at least 0.01 |
| Hidden neighbour, excited only at the start of a shot | Fitted on window 1, scored on window 2 | Rejected at first: worse than a formula without a cause |
| F2 | That formula, "both lose phase within 18 µs", on the last window | Passed its frozen rule. It describes the effect and does not explain it |
| Hidden neighbour that can also be excited *during* a shot | Map of all pairs of shifts within ±200 kHz, no starting guess | Highest point at (40, 48) and (44, 48) kHz in windows 1 and 2 |
| **F3** | Published shifts and strengths from window 1, frozen, on window 3 | **Rule met for the sizes**: (42.5 ± 2.0, 49.3 ± 1.9) kHz. The direction was not tested, see below. Explains 1,597 units of chi-square, against 1,423 for the F2 formula |

![Where the data put the hidden qubit](results/phase5/figures/p5_fig2_map.png)

![Data and model by waiting time](results/phase5/figures/p5_fig3_curve.png)

*Orange: sizes of the shifts from the published chip data, direction from the data; three overall strengths are fitted. The steps arise because two shifts of similar size drift in and out of step.*

**Where the prediction comes from.** The authors name the device in [their paper](https://arxiv.org/html/2505.23622v1). IBM's snapshot of it in `qiskit-ibm-runtime` (March 2021) lists the wiring 0-1, 1-2, 1-3, 3-4, all frequencies and the coupling strengths. Its frequencies of qubits 0, 2 and 4 agree with the
dataset's own metadata within 0.3 MHz, which supports both the identification of the chip and the use of an older snapshot. We used the dataset's frequencies for qubits 0 and 2, and the snapshot for qubit 1 and the couplings. Diagonalising each coupled pair gives the shifts, with nothing fitted.

**What supports it**

- Only the pair with a common neighbour is linked. For 0-4 and 2-4 the best point of the map explains 23 and 29 units, against 5,081 for 0-2 (all windows pooled).
- Exchanging the two published shifts costs 659 units.
- With the neighbour in the model, shared phase noise falls from 2.0 ± 0.2 % to **0.1 ± 0.2 %**. The effect that F1 replicated was this third party.
- The strengths are plausible: if it is qubit 1, it is excited in 0.14 % of shots at the start and about once every 3 ms after that. In equilibrium this means 2.7 %, or about 70 mK.
- Synthetic tests with planted shifts recover them without visible bias (mean 43.2 and 49.7 for 42.7 and 48.9; scatter 2 kHz per window). With no neighbour the map stays flat (14 units).

**What does not fit: the direction of the shifts**

- In the data, an excited neighbour *lowers* both frequencies. This follows from the authors' equation for the outcome probabilities (their Eq. 3), and we get the same from the textbook circuit.
- The published couplings predict that it *raises* them. No lifetime from 3 µs to 1 ms repairs this: the predicted direction always explains at least 290 units less, and at the predicted sizes about 940 less.
- **Our mistake.** We set the direction in the code after seeing windows 1 and 2 and described it there as a mere convention. The F3 rule therefore could not fail on the direction. We noticed this only in a final check.
- Two explanations are open. The sense of rotation in the device's software may be mirrored against the textbook; every gate would still work, and the dataset's authors would see no difference, because the frequency jumps they study are symmetric. Or the third party is not qubit 1, and the agreement of both
  sizes within 1 kHz is a coincidence. We consider the first more likely and cannot show it. A single run with a known detuning would decide.

**What remains open besides**

- The map has a ridge: larger shifts of similar ratio fit almost as well (69 units less, all windows pooled). The agreement with the published sizes, not the map alone, points to qubit 1.
- A constant link of 0.4 %, already present at the shortest waits, is not explained by the neighbour. Errors during the pulses are a possible cause; we did not test it.
- Windows 1 to 3 come from the same sessions on one night and one chip. A second chip would be a stronger test.
- Nobody measured qubit 1, so the identification is indirect.
- Our errors are statistical. The bootstrap gives ±0.7 kHz pooled; we quote ±1.2 from the synthetic scatter because it is larger.

## 4. Is it new?

**Known before.** Spectator qubits dephase a neighbour when they relax; this was shown with one measured qubit and spectators prepared on purpose, in a model that excludes heating ([Jurcevic and Govia](https://arxiv.org/html/2204.03104v1)). Correlated noise can be read from single-qubit measurements ([Gulácsi et al.](https://arxiv.org/html/2502.09706v1), simulations).
The closest work is a December 2026 preprint. It infers a *deliberately* excited qubit from the correlated phases of four neighbours, with couplings calibrated separately ([arXiv:2612.34673](https://arxiv.org/html/2612.34673)). We read both papers in part only. Repeated trials have long been used to bound predictability in neuroscience, and the
nearest-neighbour argument goes back to Cover and Hart (1967).

**Apparently new, as far as our searches go.** (a) Inferring an unrecorded, accidentally excited neighbour from existing data of two other qubits, with the sizes of its two couplings and its heating rate, and comparing the sizes with published values. (b) A limit, in bits, on what any slow sensor could add to a qubit's own
history. The authors of the dataset report that cross-talk between these qubits is negligible compared with other noise. For most uses that holds: the link is weak. An expert may know earlier work that we missed.

**Why it could be useful.** Errors that strike two qubits together are harder for error correction than independent ones. The method needs no extra hardware and no control of the neighbour, so it could be run on routine calibration data to find excited idle qubits. We have shown it on one chip only.

## 5. What this says about randomness

| Explanation of the remaining surprise | Status after Phase 5 |
|---|---|
| Slow influence a sensor could read | At most 0.5 to 1.5 % of it |
| Fast influence shared by the chip | None seen beyond the link between qubits 0 and 2. A source could still dominate *one* qubit, because the test sees only products of two |
| Fast influence on one qubit | Possible. A sensor that saw every phase kick might remove roughly 3 to 11 % (model estimate, sensitive to the relaxation times) |
| Randomness of the measurement itself | Consistent with everything seen |
| Outcome fixed in advance by an invisible rule | **Cannot be excluded by outcomes of any kind** |

The last line is not a figure of speech. In our synthetic worlds, a truly random record and a predetermined one contained the *same bits*, with 0.82 and 0 bits of real uncertainty.

![Where the two-shot bound works](results/phase5/figures/p5_fig4_worlds.png)

**Superdeterminism.** T3 limits hidden variables that persist from one sweep to the next. It is not the experiment [Hossenfelder proposed](https://arxiv.org/abs/1401.0286), which measures the same state repeatedly; here the state is prepared anew each time. General superdeterminism is untouched.

## 6. Consequences

1. **For a laboratory.** On a device like this, thermometers and other slow sensors would add little. Read out the idle neighbours instead. The Phase 4 protocol should be changed accordingly before anyone builds it.
2. **Cheapest decisive check.** Prepare qubit 1 in its excited state on purpose, or measure it in every shot, and add one run with a known detuning to settle the direction. `ibmq_lima` was one of IBM's early devices, so another chip with a shared idle neighbour would serve.
3. **For our own claims.** "History" in Phases 1 to 4 was a weaker baseline than we said. On qubits 0 and 2 a better tracker removes more surprise than any slow sensor still could.

## Reproduce

```bash
uv run butterfly phase3 fetch
uv run butterfly phase5 calibrate,synthetic,develop,test,common,leftover,replicate,posthoc,pairs_explore,pairs_frozen
uv run butterfly phase5 neighbour_synthetic,neighbour_explore,neighbour_frozen,neighbour_pooled,neighbour_checks,neighbour_sign,report
```

About one hour on four cores. Every step, including the failures, is in the [experiment ledger](EXPERIMENT_LEDGER.md).

## Appendix A. What earlier attempts teach

Only what changed this phase's design. Items marked † rest on abstracts or search summaries, not on the full paper.

| Attempt | Where it got stuck | What we took from it |
|---|---|---|
| **Local hidden variables, Bell tests** | Ruled out if settings are chosen independently of the hidden variable. Superconducting circuits closed the locality, detection and memory loopholes together ([Storz et al. 2023](https://doi.org/10.1038/s41586-023-05885-0))†. Independence of settings can be supported, never proven | Bell says nothing about how *noisy* a device is. Even a perfect Bell violation leaves open how much of the surprise in an ordinary qubit is plain noise |
| **"No theory can predict better"** ([Colbeck and Renner](https://arxiv.org/abs/1005.05173)) | Rests on free choice, and critics dispute that premise ([Ghirardi and Romano](https://arxiv.org/pdf/1301.5040))†. It concerns ideal states, not a device whose state is uncertain | Bound the real device directly, with assumptions we can list |
| **Superdeterminism** | Explains everything unless something limits it. The one near-general test proposed re-measures the *same* state quickly and looks for correlations; its author says it cannot test superdeterminism in general ([Hossenfelder 2014](https://arxiv.org/abs/1401.0286)). We found no report that it was carried out | Persistence is the assumption that makes a hidden variable testable. **Our data re-prepare the state each time, so this is not that test** |
| **Contextuality** | The three main loopholes were closed together only recently ([Wang et al. 2022](https://www.arxiv.org/pdf/2112.13612))†. A classical system can imitate the results if it has enough memory ([memory cost](https://arxiv.org/pdf/1611.07515))† | Memory is the resource to look for: E7 includes a detector that remembers |
| **Retrocausal models** | Need fine-tuning to hide signals ([Wood and Spekkens](https://arxiv.org/abs/1208.4119)); defenders answer with a symmetry ([Almada et al.](https://arxiv.org/pdf/1510.03706))†. We found no experiment that separates them from quantum mechanics | No test possible here, so no claim |
| **Stochastic mechanics** | Same single-time predictions as quantum mechanics; the dispute is about correlations at several times ([Derakhshani and Bacciagaluppi](https://arxiv.org/abs/2208.14189))† | Theories that agree on averages can differ in *sequences*. Look at sequences |
| **Non-Markovian dynamics** | Correlations between successive Ramsey shots reveal noise statistics ([Jin et al. 2026](https://arxiv.org/html/2604.25705), simulations only). That work estimates noise spectra; it does not ask what a sensor could still add | We turn the same correlations into a limit in bits, relative to the best forecast from history |
| **Quantum chaos** | Unitary evolution does not amplify small differences between states as classical chaos does ([review](https://pmc.ncbi.nlm.nih.gov/articles/PMC4855404))† | A chaotic *hidden* cause is still conceivable, and E7 shows it can pass the two-shot test |
| **Noise-assisted computation** | Noise that pushes towards a fixed state can help; purely randomising noise does not ([survey](https://arxiv.org/pdf/2410.06348))† | No new experiment; it does not bear on prediction |
| **Randomness amplification** | Works with Bell tests on separated devices ([Kulikov et al.](https://arxiv.org/pdf/2412.17931))†, not with one qubit read alone | Nothing here certifies randomness |

Tools considered and not used: topological data analysis, symbolic regression and compression-based complexity. Outcomes are single bits with a known, smooth dependence on one hidden
frequency. The likelihood of that model uses all the information, and T5 tests for whatever it misses.
