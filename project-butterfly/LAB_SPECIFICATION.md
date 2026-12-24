# What a laboratory would need to measure

The atom data in [REPORT_PHASE2.md](REPORT_PHASE2.md) cover strong, deliberate motion. No public data let us test **ordinary laboratory noise** against **single
projective outcomes of a qubit in superposition**. This page states what would.

## The measurement

1. Prepare |+⟩, wait a time τ, rotate, and measure once (Ramsey). Bias at **mid-fringe**, where a small phase shift changes the outcome probability most.
2. Interleave at random, 1 shot in 10 each: prepare |0⟩, prepare |1⟩, an echo sequence (cancels slow phase noise), and a zero-wait sequence.
3. Store **every shot**: raw I/Q, commanded phase, τ, sequence type, and trigger time. No averages.
4. Read at least two qubits in the same shot. In some blocks read only one, to measure crosstalk directly.

## Sensors

All on one clock with the qubit trigger, recorded without gaps and **while the shots are taken**, not in a separate session.

| Quantity | Where | Rate | Timing error |
|---|---|---|---|
| Vibration, 3 axes | Mixing-chamber plate and outer frame | ≥ 10 kHz | ≤ 0.1 ms |
| Magnetic field, 3 axes | Next to the package | ≥ 1 kHz | ≤ 0.1 ms |
| Mains voltage phase | Rack | ≥ 5 kHz | ≤ 0.1 ms |
| Flux-bias and control-line voltage | Room-temperature end | ≥ 10 kHz | ≤ 0.1 ms |
| Local-oscillator and clock phase | Reference comparison | ≥ 1 kHz | ≤ 0.1 ms |
| Temperature | Mixing chamber, amplifiers, electronics rack, room | ≥ 1 Hz | ≤ 1 s |
| Pressure, humidity | Room, helium lines | ≥ 1 Hz | ≤ 1 s |
| Ionising radiation | Beside the cryostat | Event times | ≤ 0.01 ms |
| **Dummy channel** | Terminated input, same digitiser | Same as vibration | Same |

## How many shots

The gain depends on how much phase noise the sensor can explain. These numbers assume mid-fringe, 90 % visibility, a perfect sensor, 90 % power and α = 0.01 over six tests. They were checked by simulation (`phase2/power.py`).

| Phase noise explained (rad, RMS) | Information per shot (bits) | Independent shots |
|---|---|---|
| 0.01 | 0.00006 | 880,000 |
| 0.03 | 0.0005 | 98,000 |
| 0.1 | 0.006 | 8,800 |
| 0.3 | 0.05 | 1,000 |

Neighbouring shots are not independent when the noise is slow. **Plan for at least ten times these numbers,** and set the final count from a pilot run. Compute the largest possible gain before choosing a threshold; we failed to do this for H4.

## Conditions to schedule

Randomise the order in blocks of 5–15 minutes, and hide the labels from the analysts until the analysis is frozen.

| Question | Condition |
|---|---|
| Sudden disturbance | Strikes at **random** times (exponential spacing), with an air-shot control whose vibration is really recorded |
| Change of noise frequency | Shaker or coil driven at f₁, then f₂, without notice |
| Change of amplitude | Three drive levels; keep the largest out of training |
| Irregular interference | Random on/off bursts |
| Calibration drift | At least 48 h without recalibration, logging every calibration value |
| Cold start | At least 30 restarts, analysed from the first shot |
| New conditions | At least 3 cooldowns and 2 devices; hold out whole cooldowns |
| Cause | Turn **one** source on and off (pulse tube, coil, shaker) |
| Undisturbed baseline | At least 24 h with nothing driven |

## Rules for the analysis

1. Compare *history + real sensor* with *history + sham sensor*, using the same model and the same number of inputs.
2. Build the sham by moving the **raw sensor record** in time, never the finished features. Ours hid a control setting (deviation D1).
3. Also compare with the previous shot's sensor reading, the dummy channel and another run's sensor.
4. Report the entropy left if the probability were known exactly. Predicting a probability is not predicting a quantum outcome.
5. Re-check the sensor relation at the start of every session. In our data the fitted tilt term changed completely within three months.

## For atom interferometers

Publish the atom numbers in both ports for every shot, not only their ratio. Without them, atom-counting noise cannot be separated from other noise. Record all three gyroscope axes, magnetic field, laser power
and temperature, and repeat an **identical reference run in every session**.
