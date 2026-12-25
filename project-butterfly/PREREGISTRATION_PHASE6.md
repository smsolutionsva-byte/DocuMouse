# Preregistration, Phase 6: trying to break the hidden-qubit explanation

Written before any result on the held-back data. Commit time is the evidence. Later changes are listed at the end, never made silently.

**What was seen before.** Positive control (IBM Phoenix, [Zenodo 24527678](https://doi.org/10.5281/zenodo.24527678)): the authors' published shifts, their calibration shots, and measurement batch 0 including the last bit of qubit 86. Batches 1 to 3 were not opened.
Lima ([Zenodo 24310750](https://doi.org/10.5281/zenodo.24310750)): all Phase 5 windows. Sweeps 5,000 to 10,000 ("window 4") were never used for a two-qubit analysis. Single-qubit forecasts for them were started while this text was written; no pair statistic was computed.

## Part P: positive control on known hardware states (batches 1 to 3)

The method receives only the outcomes of the four neighbours 76, 85, 87, 96. It never receives the preparation, the charging probability, the published shifts or the last bit of qubit 86. It uses the neighbours' own readout axes and their contrast from an ordinary Ramsey calibration five days earlier.

- **P1, the hidden bit.** The model learned blind on batch 0 (`configs/phase6_blind_model.json`) predicts the last bit of qubit 86 in the circuits without extraction pulse. *Confirmed* if AUC > 0.85, log loss at least 0.25 bit below the base rate, and calibration slope between 0.85 and 1.15.
- **P2, size.** Learned again, blind, on batches 1 to 3, each shift lies within 25 % or within two combined standard errors of the authors' separate Ramsey sweep (11.25, 14.66, 15.96, 10.26 kHz).
- **P3, direction.** All four shifts are positive (excited qubit 86 raises its neighbours), as in the authors' measurement with 86 prepared in known states. *This test can fail:* the method has to work out by itself which hidden state is the excited one.
- **P4, rates.** Blind flip probability per cycle between 0.08 and 0.13 (set by the experimenters: 0.10, plus decay); start in the excited state below 0.06.
- **P5, nothing invented.** After the shots of three neighbours are permuted independently within every circuit, no shared hidden state remains: |loading product| of every pair below 5 % of the unpermuted value.
- **P6, a second hidden qubit?** On the square grid, four pairs share another unmeasured qubit (75, 77, 95, 97), and pairs 76-96 and 85-87 do not. If those qubits are thermally excited, the excess covariance of the four exceeds that of the two. On batch 0 it did not
  (2.8 against 1.7, in units of 1e-4, standard error about 1.5). *We expect no effect*; the result is a limit unless the 95 % interval of the difference excludes zero.

## Part L: attacks on the Lima result (window 4)

- **L1, direction.** The contradiction of Phase 5 is real if the direction seen there explains at least 150 units of chi-square more than the direction predicted from the Hamiltonian, sizes free within ±200 kHz.
- **L2, size.** The map of sizes peaks within 6 kHz of 42.7 and 48.9, and the Phase 5 strengths (`frozen_neighbour`) beat "joint scrambling + shared phase noise" (`frozen_link_0_2`) by at least 50 units. Refuted if the map peaks elsewhere.
- **L3, is the hidden object reset?** The chip resets its qubits before every shot. A defect or any other object that nobody resets would start each shot with its average excitation, `u T / (1 + u T)`. Compare the best model with free starting excitation with the best model that obeys this relation, for all
  lifetimes from 1 to 1,000 µs and all sizes. *Against the qubit:* the never-reset object explains the data equally well (within 10 units). *For it:* it is worse by at least 50 units. The rule will be worked out on windows 1 to 3 and applied unchanged to window 4; it is published here before either was run.

If L1 confirms the contradiction, no combination of the other results may be reported as "qubit 1 identified".
