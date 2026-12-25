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
