# Experiment ledger, Phase 5

One entry per experiment, in the order they were run, failures included. "Dev" means qubit 0 or the calibration sessions, where every choice was made.
Confirmatory runs are marked **C**.

## E1. Is there information in the qubit that our best filter missed?

- **Hypothesis.** If two back-to-back shots of one circuit share a hidden influence, they agree more often than the forecast says.
- **Method.** Residual products of the two sweeps in one 18.8 ms block, Phase 3 filter, five dev sessions of qubit 0.
- **Result.** Yes: excess chi-square 0.028 to 0.038, 14 to 24 standard errors. Up to 0.05 bit per shot was still on the table.
- **Failure mechanism.** The circuits with the largest excess are those most sensitive to frequency. The qubit jumps between frequencies every few sweeps, and the filter, updated once per block, lags behind.
- **Lesson.** The missing information was in our own data. No sensor was needed to find it, and "history" in Phases 1 to 4 was weaker than we claimed.
- **Next.** Update after every shot.

## E2. A tracker that updates after every shot

- **Method.** The same hidden-frequency model, one update per outcome (95 µs), jumps allowed every three idle times.
- **Result (dev).** Log loss 0.8351 to 0.8172 bit. Using the true order of the circuits beats a reversed (0.8188) or random order (0.8187), which supports the interleaving that Phase 4 only inferred.
- **Lesson.** Time resolution mattered more than model detail.

## E3. A first smoother and its calibration: two mistakes

- **Method.** Forecast held-out circuits from all others, before and after. Amplitudes fitted by linear regression on the posterior phase.
- **Result.** The regression gave absurd values (offset 32,000 at idle time 0).
- **Failure mechanism.** At short idle times all frequencies give the same phase, so the regressors are collinear.
- **Next.** Expectation maximisation with one fringe model for all circuits. It converged in three rounds. Dev loss fell again, to 0.8129.

## E4. Tuning the tracker

- **Method.** Jump rate, drift, memory and grid step, each varied two- to tenfold.
- **Result.** All within 0.0008 bit. **Lesson.** Nothing left here; tuning stopped.

## E5. A cross-qubit test that could not work

- **Hypothesis.** A disturbance of the whole chip shifts all qubits at once.
- **Method.** Covariance of the average frequency error per sweep between qubit pairs.
- **Result.** Zero, with an error of 0.02 to 0.08 kHz².
- **Failure mechanism.** The average over 66 circuits removes anything faster than a sweep (6 to 9 ms), which is where the open question is.
- **Next.** E8: compare the *same shot* on both qubits and express the result as a share of the dephasing.

## E6. The two-shot bound on qubit 0

- **Hypothesis.** After E2 and E3 a slow hidden influence still leaves a trace in repeated shots.
- **Method.** Forecast each shot from *other* circuits only (six-fold), then multiply its residual with that of the same circuit one sweep later. The mean limits what any unchanged hidden variable could add, whatever it is (`phase5/bounds.py`).
- **Result (dev, 95 sessions).** Excess 0.0032 (0.0027 to 0.0036), a tenth of E1, fading to zero within about ten sweeps. A perfect sensor of any slow influence could remove at most 0.94 % (0.85 to 1.03 %) of the tracker's log loss.
- **Lesson.** The small excess has the size expected from a tracker that is itself uncertain. In a synthetic world with nothing else hidden the excess was 0.001.

## E6b. Frequency noise within a sweep: a badly posed estimate

- **Method.** Covariance of the frequency error between shots 95 µs and 285 µs apart, assuming small errors.
- **Result.** 0.11 and 0.46 kHz², although both should measure the same thing.
- **Failure mechanism.** The tracker's doubt is not a small error around one frequency. It hesitates between two or three separate frequencies. Shifts of equal size in opposite directions move X outcomes and leave Y outcomes unchanged, so products of X with Y miss them.
- **Next.** Not used for any conclusion.

## E7. Worlds built to break the bound (synthetic)

| World | Two-shot lower bound (bits) | Truth (bits) | |
|---|---|---|---|
| Frequency jumps only | 0.823 | 0.824 | holds |
| Extra slow disturbance unknown to the tracker | 0.775 | 0.798 | holds, not tight |
| New hidden value for every shot | 0.824 | 0.577 | **blind** |
| Predetermined by a pseudorandom generator | 0.823 | 0 | **blind** |
| Predetermined by a chaotic map | 0.823 | 0 | **blind**; products of neighbouring shots reveal it (0.29) |
| Detector that avoids repeating itself | excess −0.098 | | assumption broken, and the negative sign shows it |

- **Lesson.** The first and fourth worlds contain the *same bits*. No analysis of outcomes, however clever, can separate them. The bound needs the word "slow".
- **Next.** Something that also covers fast influences: E8.

## E8. A shared cause must hit two qubits in the same shot

- **Hypothesis.** Vibration, field or supply noise, however fast, moves neighbouring qubits together.
- **Method.** Regress the product of two qubits' residuals in the same shot on what shared phase noise would produce (`phase5/common.py`). The slope is the shared share of the dephasing.
- **Synthetic check.** Planted shares of 0, 2, 10, −10, 50 and 100 % came back as 0.5, 2.4, 10.3, −9.2, 50.5 and 101.8 % (±0.8 %).
- **Next.** Frozen with E6 in `PREREGISTRATION_PHASE5.md` and run on qubits 2 and 4.

## E9. Confirmatory run T1 to T5 on qubits 2 and 4 (**C**)

- **Result.** T2 to T5 confirmed. **T1 failed on qubit 4**: gain 0.37 %, below the 0.5 % we had required.
- **Failure mechanism.** Qubit 4 keeps its phase for 23 µs. At most waiting times its outcome no longer depends on the frequency, so better tracking has little to improve. We could have foreseen this from the calibration sessions.
- **Oddity 1.** On qubit 2 the two-shot excess *grows* with distance, from 0.005 to 0.013 at 50 sweeps. The smoother is slightly overconfident there (slope 0.94; 1.03 on qubit 0, where the excess falls below zero). The value at one sweep, which T2 uses, already includes this error.
- **Oddity 2.** Qubits 0 and 2 share 1.75 % of their dephasing. Not predicted.
- **Next.** Try to kill oddity 2.

## E10. F1: does the link between qubits 0 and 2 replicate? (**C**)

- **Method.** Same statistic, sweeps 10,000 to 15,000, rule frozen first.
- **Result.** Yes: 2.30 % (1.63 to 2.99). Nothing one sweep or 285 µs later.
- **Lesson.** Replication shows that an effect is real. It does not show that our name for it is right (see E14).

## E11. Is it a direct coupling between the two qubits?

- **Method.** Add a "signal times signal" pattern to the regression, then an exact two-qubit model with energy loss.
- **Result.** The crude pattern stood out by about 30 standard errors. The exact model wanted no coupling at all (about 0.1 kHz).
- **Failure mechanism.** The crude pattern was a stand-in for something else: the link levels off with waiting time, while a coupling makes it grow with the square.
- **Lesson.** A huge significance for a wrong model is still a wrong model.

## E12. A hidden neighbour, first attempt

- **Hypothesis.** An unmeasured qubit is excited in some shots and shifts both.
- **Method.** Excitation at the start of a shot only. Fitted on window 1, scored on window 2.
- **Result.** Rejected: 1,158 units of chi-square, against 1,700 for "both lose their phase within 18 µs" plus shared phase noise.
- **Failure mechanism.** Found in E14: the neighbour is mostly excited *during* the shot. Its fitted shifts, 42 and 38 kHz, were already close to the truth.

## E13. F2: joint loss of phase on the last window (**C**)

- **Result.** Passed: strength 0.96 ± 0.03 of the frozen curve, nothing one shot earlier or later, nothing for 0-4 and 2-4.
- **Lesson.** A good formula without a cause. The Z outcomes show that no energy is lost jointly, so it is about phase.

## E14. The device's wiring, and the right model

- **What changed.** Reading the dataset's paper gave the device name. In its wiring, 0 and 2 are the only measured pair with a common neighbour.
- **Method.** Allow excitation during the shot. Predict the two shifts from IBM's published couplings. Compare with a map of 10,000 pairs of shifts that needs no starting guess.
- **Result.** Published 42.7 and 48.9 kHz. Map: (40, 48) in window 1 and (44, 48) in window 2; refined 42.1 and 48.2, 43.1 and 48.8.
- **Next.** Freeze it before window 3 is scored.

## E15. F3: the hidden qubit on untouched data (**C**)

- **Result.** Rule met: sizes 42.5 ± 2.0 and 49.3 ± 1.9 kHz. The direction was not tested (E17). The frozen prediction beats the formula of E13 by 173 units.
- **Slip.** The first call crashed on a coding error before any result appeared; logged in the preregistration.

## E16. Attempts to break E15

| Attack | Outcome |
|---|---|
| Exchange the two shifts | 659 units worse |
| Is there still shared phase noise? | 0.1 ± 0.2 %, down from 2.0 ± 0.2 %. The effect replicated in E10 was this third party |
| Does the method invent neighbours? (synthetic) | No: 14 units without a neighbour, about 850 to 1,050 with one |
| Is it biased? One planted 43/49 came back as 48/56 | Eight more runs: mean 43.2/49.7, scatter 2 kHz. No clear bias, but the bootstrap error is too small, so we quote the larger one |
| Other shifts | Pairs along a ridge of similar ratio are only 69 units worse. The published values are needed for the identification |
| A part it does not explain | A constant link of 0.4 % from the shortest waits on. **Open** |


## E17. The direction of the shifts (**open contradiction**)

- **Hypothesis.** The excited neighbour raises both frequencies, as the published couplings predict.
- **Method.** Derive the direction from the paper's Eq. (3) and, independently, from the textbook circuit. Then let the lifetime vary from 3 µs to 1 ms.
- **Result.** Against us. The data say *lowers*; the predicted direction is at least 290 units worse at every lifetime.
- **Failure mechanism.** We had set a minus sign after seeing windows 1 and 2 and called it a convention without deriving it, so F3 could not fail on it.
- **Lesson.** Any sign or unit chosen after seeing data is a fitted parameter and belongs in the preregistration as one.
- **Next modification.** A run with a known detuning fixes the direction. Then another chip with a recorded or deliberately excited neighbour.

# Experiment ledger, Phase 6

Data are named in REPORT_PHASE6.md. **C** marks confirmatory runs.

## E18. The direction from theory alone

- **Method.** Four coupled transmons with IBM's parameters; three ways to read X and Y with IBM's gates.
- **Result.** Both shifts positive, 42.68 and 48.94 kHz. Only `rz(-90) sx` before the X measurement would reverse what the data show.
- **Next.** Ask the authors which gate they used.

## E19. A simple hidden chain on Phoenix batch 0 (**failed**)

- **Hypothesis.** One hidden two-state chain behind four neighbours finds qubit 86.
- **Result.** No: shifts of 3.6, 5.1, 43.9 and 3.8 kHz, AUC 0.70, log loss worse than the base rate.
- **Failure mechanism.** Neighbour 87 has a slow private flicker (milliseconds). It is the strongest pattern in the data, and the model took it for the hidden qubit.
- **Lesson.** A link must be *shared* to count. **Next.** A private flicker for every neighbour: 10.6, 14.9, 19.8 and 10.4 kHz, AUC 0.88.

## E20. The hidden bit, sizes, direction and rates on batches 1 to 3 (**C**: P1 to P5)

- **Result.** All five met. The third size is 27 to 38 % too large and passed only because its reference is imprecise.

## E21. A second hidden qubit on the grid (**C**: P6, **test failed**)

- **Result.** Pairs without another common neighbour deviate as much as pairs with one, and the sign changes between batches.
- **Failure mechanism.** The model holds drifting neighbour means constant within all batches. **Lesson.** Test controls on more than one batch before relying on them.

## E22. Couplings to never-read qubits, random starts, ibm_phoenix (dev, **failed**)

- **Result.** Sizes about right, direction right in only 58 to 65 % of cases.
- **Failure mechanism.** Local minima, not missing information: polished from the true signs the fit is 1,560 units better than from random ones.
- **Next.** Start from a common shift of either sign and let the correlations choose. All directions right.

## E23. The same on ibm_fez (**C**: C1 to C3)

- **Result.** All met: 97 % of directions, 14 % size error, 2.35 ± 0.30 % spontaneous excitation of unread qubits, scrambled partners at zero.

## E24. Against measurements in other jobs (exploratory)

- **Result.** Couplings agree, including the one with the opposite sign. Excitation of *single* qubits does not (rank correlation 0.11 and 0.34).
- **Lesson.** A correct chip average says little about single qubits.

## E25. Rivals on the test chips (exploratory)

- **Result.** Crosstalk or shared noise with free amplitudes for every pair lose by more than 4,400 units. Phoenix has a small additional shared noise.

## E26. Lima: free, never reset, always reset (windows 1 to 3, seen before)

- **Result.** Never reset is 75 units worse, always reset 64. A surprise: the best never-reset object is short-lived (12 µs) and almost good enough.

## E27. Lima window 4 (**C**: L1 to L3)

- **Result.** L2 met. L1 missed its threshold (123 of 150). L3 went **against** qubit 1: 0.005 units of difference.
- **Failure mechanism.** For lifetimes much shorter than the shot, "excited at the start" and "excited during the shot" look alike, so the reset leaves no mark.
- **Lesson.** Phase 5 compared the qubit with other *mechanisms* but never with another *object* of free lifetime and no reset.
- **Next.** Only new data can decide: prepare or reset the middle qubit on purpose.

## E28. All four windows together (exploratory)

- **Result.** Qubit 1 ahead by 76 units (17 to 126), all of it from windows 1 to 3.

## E29. What does passive detection cost? (partly semi-synthetic)

- **Result.** 2 % excitation needs about 10,000 shots with four neighbours. On whole chips direct readout is 3,000 to 5,000 times cheaper.
- **Verdict.** Not a general-purpose diagnostic.

---

# Experiment ledger, Phase 7

**C** = preregistered ([PREREGISTRATION_PHASE7.md](PREREGISTRATION_PHASE7.md)). Report: [REPORT_PHASE7.md](REPORT_PHASE7.md).

## E30. Where did the shots go? (development, ibm_phoenix)

- **Hypothesis.** Most waits carry little information.
- **Method.** Information per shot of every circuit, from the readers' clocks and the shifts.
- **Result.** 4 of 76 circuits hold 43 % of it, 16 hold 93 %.
- **Lesson.** The schedule was made to map shifts, not to find excitations.

## E31. Early stopping, first version (development)

- **Result.** Saving 1.1. **Failure:** rare spectacular shots pushed the evidence below zero and were clipped, so the test was not strictly valid.
- **Next.** Limit the bet by the lowest possible score. Saving 1.36.

## E32. Fewer shots on ibm_fez (**C**: D1)

- **Result.** Met: 19 times fewer. 5.2 from weights, 3.7 from the choice of circuits.
- **Lesson.** A good part repairs our own Phase 6 estimator.

## E33. Predicted against measured readers (**C**: D2)

- **Result.** Met: 1.01 and 0.99. The loader failed first because of another file layout; one line changed, logged.

## E34. Four readers at one wait (**C**: D3, semi-synthetic)

- **Result.** Met: 10 times. Against correct weights only about 3.7.

## E35. Early stopping on ibm_fez (**C**: D4)

- **Result.** **Failed**: 1.21, rule 1.3.
- **Failure mechanism.** The unknown rate must be learned while testing, and the bet must stay small to be safe.

## E36. Real joint shots of four neighbours (semi-synthetic)

- **Hypothesis.** The full likelihood beats pair covariances clearly.
- **Result.** **No**: 1.1 times at 1 %, worse at 10 %. A saturating likelihood ratio removes the loss and gains nothing more.
- **Lesson.** The wait matters, not the statistic.

## E37. Attempts to break D1

- **Result.** Wrong neighbours: zero. Wrong shifts: signal stays. Copies on ibm_phoenix differ by 2.3 SE, unexplained.

## E38. Single qubits

- **Result.** 178 and 13 times fewer shots; most detections repeat in other circuits. Values still **do not follow** direct readout (0.07 and 0.12).
- **Lesson.** Phase 6 blamed noise. That is not enough. One common schedule on ibm_fez saves only 3.5 times, because its shifts differ too much.

## E39. Bayesian scheduling (synthetic)

- **Result.** Same median as one good wait, better mean. A first run stopped at 30,000 shots, which hid the long tail; repeated with 400,000.

## E40. Entangled readers, repeated rounds, phase errors (theory)

- **Result.** Entangled readers lose. Rounds should gain 4 to 8 times per round. A phase error of 0.6 rad destroys the advantage.

## E41. Best possible circuits (projected)

- **Result.** 320 and 25 times fewer than Phase 6, still 6 and 130 times more than direct readout.
- **Next.** Only a new experiment can check this. Settings and a refuting outcome are in the report.

# Experiment ledger, Phase 8

Details and numbers: [REPORT_PHASE8.md](REPORT_PHASE8.md). E42 to E48 use development data, E49 to E51 are preregistered, E52 is exploratory.

## E42. What does the estimator compute? (theory)

- **Result.** A projection onto the shape of an excited qubit. At its best wait, joint loss, reader-reader ZZ and excitation are identical.
- **Lesson.** More shots cannot separate identical signals. A single best wait can hide a wrong model.

## E43. Counterexamples (synthetic)

- **Result.** Three processes without excitation are reported as 0.35 to 1.35 %.
- **Failure.** The repaired fit overcorrects ZZ and shared noise to -0.28 % at large shifts.

## E44. Which process fits ibm_phoenix and ibm_fez?

- **Hypothesis.** An excited hidden qubit.
- **Result.** **Wrong for ibm_phoenix**: joint loss wins, 278 against 142. ibm_fez needs both.

## E45. Attempts to break joint loss

- **Result.** Not hidden qubits, not ZZ, not energy loss, not drift, not memory. Falls to zero with distance.
- **Failures on the way.** Covariances pooled over two copies had mixed in drift; now taken inside 100 shots. A first argument that "ZZ vanishes in arm 1" used the wrong amplitudes and was dropped.

## E46. The hum

- **Hypothesis.** The slow shared noise of ibm_phoenix is broadband.
- **Result.** **Wrong**: one line at 60 Hz, seen at different places because shots of different circuits alternate. Our first assumption about the order of the shots was wrong too.

## E47. Co-witness

- **Result.** Most readings of 1 are wrong readings: 4 to 11 % genuine on ibm_phoenix, 29 to 43 % on ibm_fez. Wrong partner: zero.
- **Failure.** Pooling edges with very large errors gave nonsense; only edges below 0.4 % error are used.

## E48. Does the disagreement go away?

- **Result.** On ibm_phoenix yes (0.48 to 0.04 %, co-witness 0.05 %). On ibm_fez **only partly** (2.05 to 1.57 %, co-witness 0.77 %). Ranking of single qubits stays weak on both.
- **Next.** Both methods in one run, because qubits change within hours.

## E49. C1 and C2 (preregistered)

- **Result.** Both confirmed.

## E50. C3 (preregistered)

- **Result.** Confirmed on ibm_kingston and ibm_marrakesh.

## E51. C4 (preregistered)

- **Result.** **Failed.** ibm_marrakesh still shows joint loss at distance 5, 4 standard errors. The range differs between chips of the same design.
- **Lesson.** The rule came from one chip.

## E52. Does joint loss build up steadily? (exploratory)

- **Result.** Not entirely. Part of it is there within about 2 µs on all three chips, as if something else were already excited at the start.
- **Next.** Waits of 0.1 to 3 µs. A straight line through zero would refute it.
