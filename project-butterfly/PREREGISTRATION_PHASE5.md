# Preregistration, Phase 5

Frozen by the git commit that first adds this file, together with `configs/phase5.yaml` and `src/butterfly/phase5/`. Later changes go in the deviations log at the end.

## What had been seen

| Data (NPL Ramsey record, Zenodo 24310750) | Seen before freezing |
|---|---|
| Qubit 0, all sessions | everything; all choices were made here |
| Qubits 2 and 4, sessions 0-4 | used for calibration; E5 and a first version of T4 were tried on sessions 1-4 |
| Qubits 2 and 4, sessions 5-99 | **Scored in Phases 3 and 4 with the older filters**, so their losses are known (0.843 and 0.963 bit over whole sessions). The new tracker, the two-shot statistic, the common share and the learner have never been run on them |

So this is new analysis of data that are not virgin. It protects against tuning of the new quantities, not against everything.
All three qubits sit on one chip, and the result holds for that chip.

## Rules

First 5,000 sweeps of each session (330,000 outcomes), minus 200 at each end; mean over 95 sessions; 95 % bootstrap interval over blocks of five consecutive sessions.
Every test is run on qubits 2 and 4 separately and must hold on **both**. "Slow" means unchanged for at least one sweep (6 to 9 ms).

| ID | Question | Prediction | Counts as confirmed if | Counts as refuted if |
|---|---|---|---|---|
| **T1** | Does tracking every shot beat the Phase 3 tracker? | log loss falls by about 1 to 5 % (qubit 0: 2.4 %) | lower limit above 0.5 % | upper limit below 0.5 % |
| **T2** | How much could a perfect sensor of *any slow influence* still add to the tracker? Statistic: (loss of tracker − loss of cross-fitted smoother + log2(1 + pair excess)) / loss of tracker | at most 2 % (qubit 0: 0.94 %) | upper limit below 2 % | lower limit above 2 % |
| **T3** | Is the two-shot excess zero? | small and positive, 0.001 to 0.006, because the tracker is not perfect | upper limit below 0.01 | lower limit above 0.01, or upper limit below 0 (this would break the assumption behind T2) |
| **T4** | Which share of the dephasing do two qubits feel together in the same shot? Pairs 0-2, 0-4, 2-4 | below 3 % in size | interval inside ±3 % for all pairs, and the next-sweep control includes 0 | any interval entirely outside ±3 % |
| **T5** | Can a free-form learner find anything the tracker missed? Trained on sessions 0-4, scored on every tenth later session | gain below 0.1 % of log loss | upper limit below 0.1 % | lower limit above 0.1 % |

No verdict is given when neither rule is met.

## Competing explanations and what each predicts

| Explanation of the remaining surprise | T2 and T3 | T4 | T5 |
|---|---|---|---|
| **A. A slow influence that a sensor could read** (temperature, slow fields, a persistent hidden state of the apparatus) | pair excess large | any | gain likely |
| **B. A fast influence shared by the chip** (vibration, field noise, supply noise) | pair excess near 0 | share clearly above 0 | near 0 |
| **C. Fast influences local to each qubit** (defects, charge, energy loss) | near 0 | near 0 | near 0 |
| **D. Randomness of the measurement itself** | near 0 | near 0 | near 0 |
| **E. Predetermined by a generator with no visible pattern** | near 0 | near 0 | near 0 |

C, D and E cannot be told apart with these data. E cannot be excluded by outcomes of any kind.

## Not claimed

No result here can show that quantum mechanics is right or wrong, certify randomness, or test superdeterminism in general. T3 tests only hidden variables that persist from one sweep to the next.

## Deviations log

(empty at freezing)

**1. Follow-up F1, added after T1-T5 were run and before F1 was run.** T4 bounded the shared dephasing of qubits 0 and 2 below 3 % but also found it different from zero: 1.75 % (1.05 to 2.50 %).
We did not predict that. It had the same size at short, medium and long idle times and in X and Y. To test it, the same statistic is computed on sweeps 10,000 to 15,000 of sessions 5-99, which
no Phase 5 analysis has used for any qubit. Phase 3 scored those sweeps with its own filter.

- **Replicated** if the lower 95 % limit for qubits 0 and 2 is above 0 and the next-sweep control includes 0.
- **Not replicated** otherwise. The first finding is then reported as a probable fluctuation.
- Pairs 0-4 and 2-4 are run for comparison. The share between shots 285 µs apart is reported as a measure of how fast the shared noise is; it has no pass rule.
