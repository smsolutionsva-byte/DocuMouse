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
