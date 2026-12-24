# Recommendations for physical experiments

Ordered by how much uncertainty each one removes per unit of effort.

| # | Experiment | Question it settles | Why the present data cannot |
|---|---|---|---|
| 1 | **Release or record raw vibration for every sequence**, with absolute timestamps | Does the waveform add to phase (S1)? | Only 10 raw traces are public |
| 2 | **Accelerometer at the mixing chamber**, triggered with readout | Does vibration *at the chip* predict individual bursts, beyond average phase? | The public sensor gives mostly phase |
| 3 | **Randomised tube on/off blocks** and electromagnet shocks at random times | Causation, and prediction when the event time is *not* periodic, where qubit history cannot anticipate it | A periodic source lets history substitute for the sensor |
| 4 | **Short, sparse circuits** (under 1 s, few shots) | Value of telemetry at cold start | Records here are 4 s and fully sampled |
| 5 | **Superposition measurements** (prepare \|+>, measure Z) interleaved with idle readouts | Whether the outcome itself, not just state errors, carries environmental information | Only idle qubits were read |
| 6 | **Gap-engineered next to conventional transmons** in one package | Whether the effect follows the quasiparticle mechanism | Two similar devices |
| 7 | **Coincident muon/gamma tagger, magnetometer, thermometers** on the same clock | Whether non-periodic sources carry information that history lacks | No such channels |
| 8 | **Repeated surface-code memory with phase-tagged shots** | A real test of the bridge result | We simulated the code |

## Minimum standard for the data

- One hardware trigger for sensors and readout. Phase skill here is almost unchanged at 1 ms of timing error, down by about 7 % at 5 ms and by about 30 % at 20 ms, so aim for **1 ms or better**.
- Raw I/Q, raw sensor traces, UTC timestamps, calibration times, and preparation files for every session.
- At least three cooldowns and two devices, so that whole sessions can be held out.
- Blinded, randomised blocks. Freeze the analysis before unblinding.

## Choosing controls

Use a sham sensor whose phase is *independent* of the source, such as an unconnected accelerometer channel or traces swapped between sequences. Do not use a slightly
wrong period: if a record covers only a few cycles, the wrong clock still tracks the true one. That is how our own NC3 failed.

## Sample size

For a paired log-loss test at one-sided α = 0.005 (Holm, two tests) and 90 % power, the detectable effect is about 3.9 standard errors. In run 751 the
standard error for next-shot prediction was about 0.02 % of the baseline, and about 0.24 % for the 50 ms joint-event task. Resolving a 0.5 % effect on the joint-event task
therefore needs roughly (3.9 x 0.24 / 0.5)² ≈ 3.5 times the test data used here (about 2,200 test sequences), if errors stay independent across blocks.
