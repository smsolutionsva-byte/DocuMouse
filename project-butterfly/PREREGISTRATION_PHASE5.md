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

**2. Result of F1 and follow-up F2, added after F1 and before F2 was run.** F1 passed: 2.30 % (1.63 to 2.99 %), control −0.30 % (−0.84 to 0.26 %). A check of the mechanism then showed that shared phase
noise is only a small part of the link between qubits 0 and 2. Most of it is a different pattern: the product of the two *signals*, rising within about 20 µs and levelling off. Five explanations were
fitted to window 1 and scored on window 2 (`results/phase5/pairs_explore`). The list of explanations was made after looking at both windows, so this is exploratory. F2 tests it on window 3,
sweeps 15,000 to 20,000 of sessions 5-99, with the window 1 parameters written in `configs/phase5.yaml` (`frozen_link_0_2`) and no refitting. No Phase 5 analysis of X or Y outcomes has used window 3.

- **Confirmed** if all hold for pair 0-2: (a) "joint scrambling" explains at least 1,000 units of chi-square; (b) at least 200 more than constant coupling, shared phase noise and the hidden neighbour, each with its own frozen
  parameters; (c) the strength relative to the frozen curve lies between 0.8 and 1.2; (d) one shot earlier or later the strength is below 0.003 in size.
- **Specific to the pair** if for 0-4 and 2-4 the frozen scrambling curve explains less than 0 units, that is, predicts worse than no link.
- **Refuted** if (a) or (b) fails.

**3. Follow-up F3, added while F2 was still computing its forecasts and before any window 3 result existed** (`results/phase5/pairs_frozen/metrics.json` was not yet written). After F2 was frozen we read the
paper behind the dataset. The device is `ibmq_lima`. On it, qubit 1 touches both 0 and 2, was not measured, and qubits 4 and 0, or 4 and 2, share no neighbour. The hidden-neighbour explanation in F2 allowed the
neighbour to be excited only when a shot starts. If it can also be excited *during* the shot, the explanation fits better than joint scrambling. More important, IBM's published Hamiltonian then fixes both frequency
shifts: an excited qubit 1 should shift qubit 0 by 42.7 kHz and qubit 2 by 48.9 kHz. A map over all pairs of shifts within ±200 kHz peaks at (42, 48) in window 1 and (44, 50) in window 2.
This was found after looking at both windows. F3 tests it on window 3 with the published lifetime (83 µs), `frozen_neighbour` from window 1, and the code in `phase5/neighbour.py`.

- **Confirmed** if all hold for pair 0-2: (a) the highest point of the full map (4 kHz grid) lies within 6 kHz of the published values in both directions; (b) the prediction with frozen strengths and published shifts explains at least
  50 units of chi-square more than the frozen "joint scrambling + shared phase noise"; (c) for pairs 0-4 and 2-4 the best point of the map explains less than 60 units (0-2: about 1,700).
- **Refuted** if (a) fails.
- F2 is reported as frozen. If F3 is confirmed, "joint scrambling" is a description of the effect and the neighbour is its cause.

**4. Code fix.** The first call of F3 stopped with an `UnboundLocalError` before any result was computed or printed. One line was split in two (`analyse` in `phase5/neighbour.py`); nothing else changed.

**5. F3 result and a flaw in its rule.** Window 3 gives a highest point at (44, 52) kHz; the published values are (42.7, 48.9). The frozen prediction explains 1,597 units against 1,423. Pairs 0-4 and 2-4 reach 11 and 28. The rule is met.
The rule has a flaw that we found afterwards. The *direction* of the shifts had been set in the code after windows 1 and 2 were seen, and F3 did not say so. Read with the paper's Eq. (3), the data show the opposite direction from the published couplings. F3 therefore supports only the sizes.
Item 3 says that a confirmed F3 makes the neighbour the cause; that sentence is withdrawn until the direction is explained.
