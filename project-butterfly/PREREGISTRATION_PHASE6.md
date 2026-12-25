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

## Added after part P was run, before the ibm_fez file was opened: part C, whole-chip control with never-read qubits

Data: run "revival" of [Zenodo 25009164](https://doi.org/10.5281/zenodo.25009164). Half of the chip is prepared in 0, 1 or + and never read; the other half runs Ramsey clocks in X or Y. Everything was developed on ibm_phoenix (square grid). ibm_fez (heavy hexagon, another coupler
design, shifts about three times smaller) has not been opened beyond its file size; the published summary of another run on that chip was read.
Code: `src/butterfly/phase6/chip.py` in this commit. The method gets the clocks' own calibration (arm 0 means) and the *covariances between read qubits* in arm +. It never gets the mean values of arm + or anything from arm 1. Eight common starting shifts (±3, ±6, ±12, ±18 kHz); the lowest chi-square wins.

- **C1, direction of never-read qubits.** The summed signed shift predicted for a read qubit is compared with the one measured in arm 1, where all unread qubits were prepared in 1. *Confirmed* if the winning start gives the right sign for at least 85 % of the read qubits whose measured total exceeds 2 kHz, and beats the best start of
  opposite sign by at least 100 units.
- **C2, size.** *Confirmed* if the median absolute error of the total is below 30 % of the median measured total.
- **C3, spontaneous excitation.** In arm 0 nobody excited the unread qubits. With the shifts from arm +, the excess covariance gives their average excitation. *Confirmed* if it is positive by more than three bootstrap standard errors and scrambled partners (five seeds) average within three standard errors of zero.
  On ibm_phoenix it was 0.64 ± 0.06 % against 0.0 ± 0.05 %.

## Deviations and corrections (written after the runs)

1. Part C says only a *published summary* of another ibm_fez run had been read. That was incomplete: we had also analysed the raw outcomes of that run ("zz", neighbour prepared in 0 or 1) and knew that 30 of 32 couplings raise the frequency. It did not enter the method, but we expected mostly positive shifts.
2. The score of C1 and C2 leaves out read qubits that share no unread qubit with another one, because covariances say nothing about them. The rule had not said so. 89 of 92 were scored on ibm_fez.
3. P6 turned out to be a bad test: the two control pairs deviate from the model by more than the effect sought, with a sign that changes from batch to batch. No conclusion is drawn, although the interval formally excludes zero.
4. L1 missed its threshold and L3 went against the hypothesis. Both are reported as such. The four-window comparison (`lima_duel`) was added afterwards and is exploratory.
5. The Hamiltonian and pulse directions (`signs`) were worked out before this file was written; they use no outcomes.
