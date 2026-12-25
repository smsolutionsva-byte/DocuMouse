# Experimental proposal

**Does synchronised environmental telemetry carry information about single qubit outcomes that the qubit's own history and an established hardware model do not?**

This is a design, not a result. It replaces the outline in [LAB_SPECIFICATION.md](LAB_SPECIFICATION.md). Numbers marked † come from
`butterfly phase4 design` and are saved in [results/phase4/design](results/phase4/design/metrics.json). Settings marked ‡ are our estimates; the host laboratory should replace them after the pilot.

## 1. What is tested

Three statements are easily confused. They need different evidence.

| Level | Statement | Prior expectation |
|---|---|---|
| **A** | Telemetry improves the forecast of the outcome **probability** | True for strong sources, and published: radiation events shift single-shot T1 and Ramsey results ([Castelli et al. 2026](https://arxiv.org/abs/2512.18171)) |
| **B** | It still improves the forecast after the best history model and a physical hardware model | Open for ordinary laboratory conditions. **This is the main test** |
| **C** | It predicts an individual outcome beyond a correct Born probability | Not expected. Quantum mechanics says no, and Bell tests limit it (section 9) |

**Main quantity.** Δ = (log loss of the history + hardware model) − (log loss of the same model with real sensors added), in bits per shot, on unseen data.

**Smallest effect of interest: 0.001 bit per shot.** At 90 % visibility this equals about 0.04 rad (RMS) of phase noise that only the sensors reveal.†

## 2. When a sensor can help at all

If the phase noise is slow, earlier shots already reveal it and a sensor adds little. For phase noise of size σ, visibility V and correlation time τc (in shots), the best possible history
filter leaves a phase variance P, and a perfect sensor then adds

> Δ ≈ V² P / (2 ln 2) bits per shot

![Gain against correlation time](results/phase4/figures/p4_fig2_design.png)

*The formula agrees with simulated (synthetic) qubits to within 5 %. It assumes small phases.*

| Phase noise σ (RMS) | Correlation time | Gain of a perfect sensor† | Independent shots, perfect sensor† | … sensor explains 30 % of the rest† |
|---|---|---|---|---|
| 0.03 rad | up to 10 shots | 0.0005 bit | 98,000 | 330,000 |
| 0.1 rad | up to 10 shots | 0.006 bit | 9,000 | 30,000 |
| 0.1 rad | 1,000 shots | 0.002 bit | 23,000 | 75,000 |
| 0.3 rad | 100 shots | 0.02 bit | 2,400 | 7,900 |
| 0.3 rad | 10,000 shots | 0.003 bit | 19,000 | 64,000 |

(90 % power, one-sided α = 0.01/6.)

This gives two design rules. **Look for fast or sudden disturbances**, because history handles slow ones. And **shots are cheap; independent conditions are not**: the number of time blocks, cooldowns and devices limits the conclusion, not the number of shots.
It also explains our Phase 1 null result: the pulse tube is periodic, so the qubits soon revealed its phase themselves.

## 3. Apparatus

- **Two devices** of different design. Transmons are the default. One device should be sensitive to flux or charge, so that magnetic and electric channels have something to act on. Trapped ions with a magnetically sensitive qubit are a good second platform.
- At least **four qubits read out in the same shot**, two of them far apart on the chip.
- Active reset, about 50 µs per cycle‡ (20,000 shots per second).
- One 10 MHz reference and one start trigger for qubit control, digitisers and particle detectors.

## 4. Shot sequence

Every shot draws its type at random from a stored seed. The seed stays with the data custodian and is not given to the analysts until the end.

| Type | Share‡ | Purpose |
|---|---|---|
| Ramsey, rising side of the fringe | 30 % | Most sensitive to phase |
| Ramsey, falling side of the fringe | 30 % | A phase shift must act with the **opposite sign** |
| Hahn echo | 15 % | Removes slow phase noise |
| Ramsey without waiting time | 5 % | Pulse and readout errors only |
| Prepare \|0⟩ / prepare \|1⟩ | 10 % / 10 % | Readout errors and decay |

Set the waiting time so that slow phase noise is about 0.1–0.3 rad. Recentre the fringe between blocks only, and log every change.

**The sign test separates explanations:**

| What moves with the sensor | Rising / falling side | Grows with waiting time | Visible in \|0⟩, \|1⟩ | Reading |
|---|---|---|---|---|
| Qubit frequency | opposite signs | yes | no | ordinary dephasing |
| Decay | same sign | yes | \|1⟩ only | ordinary relaxation |
| Readout | same sign | no | yes | detector drift or crosstalk |
| None of these patterns | – | – | – | unexplained; go to section 8 |

## 5. Sensors

**Timing rule.** A disturbance at frequency *f*, timed with error *δ*, loses about (2π*f*δ)² of its explained variance. For a loss below 1 %: **δ < 16 ms ÷ f (in Hz)**. That is 11 ms at 1.4 Hz, 0.3 ms at 50 Hz and 16 µs at 1 kHz.

### Conventional variables (primary families)

| Family | Sensor and place | Rate‡ | Timing | How it could act |
|---|---|---|---|---|
| 1 Vibration | 3-axis cryogenic accelerometer on the mixing-chamber plate, second on the top plate | 50 kHz | ≤ 10 µs | heating, quasiparticles, moving magnets and cables |
| 2 Magnetic field | 3-axis fluxgate at the cryostat, SQUID or spare flux-sensitive qubit inside the shield | 10 kHz | ≤ 10 µs | flux noise |
| 3 Mains and ground | mains voltage phase; current in ground straps | 10 kHz | ≤ 10 µs | 50/60 Hz pickup |
| 4 Control electronics | flux-bias voltage, drive power, local-oscillator phase against a second reference | 10 kHz | ≤ 10 µs | phase and amplitude errors |
| 5 Temperature and cryogenics | mixing chamber, 4 K stage, amplifier, rack, room; helium pressure; compressor state | 1–10 Hz | ≤ 0.1 s | gain drift, two-level defects |
| 6 Ionising radiation | two scintillators in coincidence near the chip, or detector chips above and below it | event times, energy | **≤ 1 µs** | quasiparticle bursts, charge jumps |

### Unconventional but physically plausible variables (secondary)

| Variable | Sensor | Possible path |
|---|---|---|
| Air pressure and infrasound | microbarometer | bends the cryostat, shifts helium boiling point, slightly changes the muon rate |
| Seismic motion, building tilt | broadband seismometer, tiltmeter | suspension modes, helium surface |
| Slow magnetic events (lifts, trams, MRI) | second fluxgate 5–10 m away | gradients that pass a shield |
| Natural magnetic noise below 50 Hz (Schumann band) | induction coil | expected far below shield attenuation |
| Radio spectrum: Wi-Fi, mobile, radar | software radio outside the shield | rectification in electronics |
| Stray infrared and visible light | bolometer at the 4 K stage, photodiode | broken Cooper pairs |
| Radon and gamma background | gamma spectrometer | slow change of family 6 |
| Neutrons | ³He or scintillator counter | rare, large energy deposits |
| Acoustic noise, footsteps, doors | microphone, door switch | vibration not seen at the plate |
| Offset charge and charge parity of a spare qubit | the device itself | direct in-situ probe, reported separately because it is a quantum sensor, not telemetry |

### Channels expected to show nothing

Record these to measure the false-alarm rate: a **terminated digitiser input**, a **sensor in another building**, a **recorded trace from another day**, moon phase, and the public Kp geomagnetic index. If any of them "works", the analysis is broken.

## 6. Schedule

| Stage | Content | Duration‡ | Go / no-go |
|---|---|---|---|
| **0** Existing data | Ask groups that already own such data and run the frozen analysis | weeks | – |
| **1** Pilot | 24 h quiet plus one driven source. Measure σ, τc and the variation between blocks. **Never used for the final test** | 1 week | known shaker signal is recovered; dummy channel is null |
| **2** Main run | 2 devices × 3 cooldowns each. Per cooldown: 96 quiet blocks of 10 min, then 96 driven blocks | 6 × 2 weeks | – |
| **3** Replication | Another laboratory, its own device and its own code | – | section 10 |

**Driven blocks** turn on one source at a time, in random order and with random on/off times: shaker, coil, mains injection, heater, gamma source or shutter, acoustic source. Random switching is what allows a causal conclusion. Quiet blocks measure how much matters in daily operation.

**Blind injections.** A third person adds small known phase signals (0.04 rad and 0.1 rad) to randomly chosen quiet blocks, and hides a matching sensor trace in one channel. The analysts must find them before the real results are opened. This proves that a null result means something.

## 7. Sample size and power

**Ordinary noise.** The smallest effect needs 51,000 independent shots.† One 10-minute block gives about 7 million Ramsey shots‡, so the number of blocks decides. Blocks needed for 90 % power, if the gain varies between blocks:†

| Mean gain ÷ spread between blocks | 0.5 | 0.75 | 1 | 1.5 | 2 |
|---|---|---|---|---|---|
| Blocks | 76 | 36 | 23 | 13 | 9 |

96 quiet blocks per cooldown therefore cover ratios down to about 0.5. Neighbouring blocks are correlated; estimate that in the pilot and add blocks if needed. **Six cooldowns allow a statement about these two devices, not about qubits in general.**

**Radiation.** The effect per event is large, but events are rare. With shots 12.5 µs apart and a 25 µs recovery (the values reported by Castelli et al.):†

| Jump in outcome probability | Bits per event | Events needed | Time at one tagged event per minute |
|---|---|---|---|
| 0.20 | 0.19 | 280 | 5 h |
| 0.10 | 0.046 | 1,100 | 19 h |
| 0.05 | 0.011 | 4,500 | 75 h |
| 0.02 | 0.002 | 28,000 | 20 days |

Averaged over **all** shots, a 0.10 jump is worth only about 10⁻⁸ bit. So radiation must be tested on shots shortly after tagged events. It can matter greatly for error correction and still be irrelevant to the average predictability of outcomes.

## 8. Analysis, frozen before unblinding

1. **Models.** *History:* physics-informed Bayesian tracker, a hidden Markov model with free outcome probabilities, online average, change-point detection. The best one on pilot data becomes the reference. *Hardware model:* readout matrix, T1, T2, fringe parameters, commanded settings. *Telemetry:* the same learner with sensor inputs added; sham inputs have the same number and shape.
2. **Data split.** Fit on earlier blocks, test on later ones. Hold out whole cooldowns. Never shuffle shots.
3. **Primary tests.** Six sensor families, quiet blocks, one-sided at α = 0.01 with Holm correction. Blocks are the unit of inference; report each cooldown.
4. **Negative controls that must be null.** Raw sensor record moved in time by a random amount beyond its correlation time; dummy input; another day's trace; sensor readings taken **after** the shot (a causality check, valid only for lags beyond the sensor's correlation time).
5. **Also report:** previous shot's sensor instead of the current one, one-sided "sensor only" models, calibration curves, and results per sequence type.
6. **Secondary variables** are corrected for false discoveries, then need a new, separately registered run.
7. **Register** protocol, code hash and thresholds at OSF or a similar service. Publish all blocks, including failed ones.

| Result, per device | Condition |
|---|---|
| **Supported** (level B) | lower 99 % limit of Δ ≥ 0.001 bit, sham and dummy null, injections found, same sign in all cooldowns, driven blocks confirm the source |
| **Refuted at this sensitivity** | upper 99 % limit of Δ < 0.001 bit for every family **and** injections found |
| **Inconclusive** | anything else |

**If something fits none of the patterns in section 4:** first suspect crosstalk between sensor and readout, a leak of the shot type, clock errors, and leakage to higher states. Swap cables, digitisers and channel order. Then repeat with outcomes read by a second, independent readout chain. Only a result that survives this and a replication deserves the word anomaly.

## 9. What no outcome of this experiment would show

- **Support for level B would not mean that quantum randomness is broken.** It would mean that the device had a disturbance its model missed.
- **A null result would not certify randomness.** It would show only that these sensors and models did not help.
- Limits on level C need a **Bell test**. If settings are free and signals cannot travel between the stations, a CHSH value S caps how often *anyone* could guess one party's outcome, whatever they had measured beforehand:†

| Average S | Cap from no signalling alone | Cap if quantum theory holds |
|---|---|---|
| 2.00 | 100 % | 100 % |
| 2.07 ([ETH superconducting circuits](https://doi.org/10.1038/s41586-023-05885-0)) | 98.1 % | 98.1 % |
| 2.22 ([Munich atoms](https://doi.org/10.1103/PhysRevLett.119.010402)) | 94.5 % | 93.8 % |
| 2.42 ([Delft, first run](https://doi.org/10.1038/nature15759)) | 89.5 % | 86.6 % |
| 2.83 (quantum maximum) | 79.3 % | 50 % |

The caps are for point values of S ([Pironio et al. 2010](https://doi.org/10.1038/nature09008)). A certified figure also needs finite-sample analysis. An ambitious extension would add the sensors of section 5 to a Bell experiment.

## 10. Independent replication

A result counts as replicated if **another group**, with another device type or cryostat, its own sensors and its own analysis code:

1. registers the same primary family and threshold in advance;
2. has at least 90 % power for **half** of the effect first reported;
3. finds the same sign with p < 0.01, a size between 0.5 and 2 times the original after scaling to its own sensitivity, and null controls;
4. confirms cause by switching the source on and off at random.

Raw outcomes, raw sensor traces, clock logs and code should be public. If only one group can see the effect, treat it as a property of that apparatus.

## 11. Data to store

Per shot: trigger time (UTC and clock count), sequence type, commanded phase and waiting time, raw I/Q for each qubit, reset result. Per channel: raw samples, calibration, range, serial number, position. Per block: temperatures, calibration values, operator log. Expect about 14 GB per day for one qubit's I/Q and 40 GB per day for one 3-axis accelerometer at 50 kHz‡.

## 12. Safety

Gamma sources, neutron sources and linacs need the host's radiation-safety approval and licensed staff. Test shakers and coils at low power first: a cryostat can be damaged by vibration or quenching magnets.
