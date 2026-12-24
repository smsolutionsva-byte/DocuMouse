# Limitations

What this project cannot tell you, most important first.

## Data (Experiment A)

1. **One device, one laboratory, one run.** The primary tests use two transmons in one cryostat (EPFL run 751). The only second recording with the
   tube on is a single 8 s trace. Nothing here generalises to other devices without new data.
2. **"Telemetry" is almost only pulse-tube phase.** Raw acceleration was released for 10 of 3,100 sequences. For the rest we have an alignment
   offset derived from it. Whether the *waveform* carries more than phase is untested at useful power (S1, n = 10).
3. **No other sensors.** No temperature, pressure, magnetic, radiation, line-voltage or calibration telemetry exists in the archive. We make no claim about them.
4. **The offset was computed by the authors from whole traces.** We checked on the ten raw traces that the first 1.0 s of vibration gives the same
   offset within 5.4 ms. We assume that this holds for the other 3,090.
5. **No timestamps.** Sequence order is assumed chronological. The drift plot and the split gaps rest on that assumption.
6. **"Outcome" means "found outside the ground state".** The qubits were left idle and read repeatedly. No superposition was measured, so
   Experiment A concerns *thermal and mechanical excitation errors*, not the randomness of a quantum measurement on a superposition.
7. **Readout error is inside the labels.** Published values are up to about 0.08 % for G and 2-5 % for E. Repeated readout can itself cause transitions.

## Statistics

8. **NC3, a preregistered control, failed.** The cause was the control's design (see the deviations log). The replacements NC3b and NC3c are post hoc.
9. **"Preregistered" is weaker than usual here.** We had read the paper and the authors' printed outputs first, and the freeze is a git commit in this
   repository, not a third-party registry.
10. **P2 compared different learners.** Its 99 % interval includes both zero and the 1 % threshold. The matched-learner check that narrows it is post hoc. A future protocol should fix one learner for both sides.
11. **The 1 % threshold is our choice.** It was fixed before the analysis, but a different application could justify another value.
12. **Learned models give lower bounds.** A better model could extract more from either side.

## Experiment B

13. **Everything is simulated** except the transition rates in the bridge study. Agreement between simulator and theory validates the code. It is not a discovery.
14. **The bridge uses a Pauli-twirl approximation** and rates measured under continuous readout. It assumes that all data qubits share Q0's rate and
    that errors are independent given the phase. Correlated bursts, leakage and gate errors tied to vibration are not modelled.
15. **Fixed-block codes only** for classical recovery. The bounds are exact for those block lengths, not for asymptotic codes.

## IBM random bits (S7)

16. No telemetry, no hardware metadata and no qubit map are included. The four-bit grouping of the Type 3 files is inferred from the data.
17. Past-bit models up to 16 lags were tested. Passing says nothing about certified randomness.

## Not done

18. No quantum hardware was run by us: it needs an account and credentials.
19. The `extended` profile (random forest, MLP, larger simulations) is implemented but was not run.
20. Tested on Linux with Python 3.13. The code avoids Linux-only calls, but **no Windows machine was available to test on**.
