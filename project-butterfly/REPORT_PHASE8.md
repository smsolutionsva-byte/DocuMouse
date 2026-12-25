# Phase 8: the missing variable

**Question.** Phase 7 made the estimate of a hidden qubit's excitation more precise, but it did not agree better with direct readings. Why?

**Answer.** The estimator does not measure excitation. It measures *any* process that makes neighbouring readers lose their phase together. On ibm_phoenix nearly all of
its signal is such a process and not an excited qubit. The direct reading it was compared with was also mostly wrong: only about 4 to 11 % of its readings of 1 there were real excitations.
We compared one misread quantity with another, so more shots could not help.

![Same qubits, three ways](results/phase8/figures/agreement.png)

| same unread qubits, excited at the start | ibm_phoenix (36) | ibm_fez (28) |
|---|---|---|
| Phase 6/7 model: excitation is the only allowed cause | 0.48 ± 0.08 % | 2.05 ± 0.21 % |
| joint phase loss of the readers allowed too | **0.04 ± 0.08 %** | 1.57 ± 0.21 % |
| qubit read and watched in the same shot ("co-witness") | 0.05 % | 0.77 % |

On ibm_phoenix the disagreement is gone. **On ibm_fez it is only reduced**, and on neither chip do single qubits rank the same way in both methods (rank correlation 0.28, p = 0.10, and 0.21, p = 0.28).

Preregistered tests ([rules](PREREGISTRATION_PHASE8.md), pushed before the data were opened): **three confirmed, one failed.**

| test, on data never opened before | outcome |
|---|---|
| C1. A shared 60 Hz line appears at five places computed from the circuit list alone | **confirmed**, 5 of 5, all within 0.0002 cycles per shot (p = 4e-7) |
| C2. Most readings of 1 of a qubit left in 0 are wrong readings | **confirmed**: 3.7 % genuine [1.0, 5.9] on ibm_phoenix |
| C3. Coupled readers lose phase together beyond their known coupling | **confirmed** on ibm_kingston (2.3 per ms [2.0, 2.6]) and ibm_marrakesh (2.1 [1.2, 2.5]) |
| C4. The effect reaches distance 2 but is gone at distances 5 and 6 | **failed**: true on ibm_kingston, but ibm_marrakesh still shows 0.19 ± 0.05 per ms at distance 5 (4.0 standard errors, limit was 3) |

All hardware data are public recordings by Indahl ([doi 10.5281/zenodo.25009164](https://doi.org/10.5281/zenodo.25009164), CC BY 4.0). We ran nothing on hardware. Results marked "synthetic" come from formulas or simulation.

## 1. What the estimator estimates

Reader i is a qubit in superposition. With s_i = ±1 ± i built from its two measured axes and u_i = E[s_i], anything computed from two readers depends on the process only through u and

    q-(t) = E[s_i s_j*] / (u_i u_j*) - 1        (phase difference)
    q+(t) = E[s_i s_j ] / (u_i u_j ) - 1        (phase sum)

(three or more readers add higher moments of the same kind). An excited hidden qubit that shifts the readers by f_i and f_j gives, for small probability p, q = p T(t) with a known shape T. Phases 6 and 7 computed

    p_reported = sum w T* q / sum w |T|^2

This is a **projection**. It returns the excitation only if nothing else has a component along T. For another process q it returns the size of that component. Where the two readers are most sensitive, at t = 1/(2f) with equal shifts and no decay,

    q- = q+ = 4p(1-p)/(1-2p)^2,      so      p_reported = lambda/(8f)      for a joint loss at rate lambda,
                                     and     p_reported = pi^2 J^2/(16 f^2)  for a ZZ coupling J between the readers.

With f = 16 kHz, a joint loss of 0.71 per ms, a ZZ coupling of 1.5 kHz between the readers and 0.55 % excitation give *identical* numbers (test `test_at_the_dark_fringe...`).

## 2. What can and cannot be told apart

| process | from readers alone | needed to separate it |
|---|---|---|
| hidden qubit in a superposition instead of a mixture | **never**: tracing it out leaves only its populations | nothing passive helps; it must be rotated |
| joint phase loss, or ZZ between the readers | not at the single best wait with equal shifts | several waits, unequal shifts, or reading the qubit too |
| spectator relaxation (T1 wrong) | partly; changes the value by 20 to 35 % when T1 is 4 times shorter | long waits |
| excitation during the wait | partly; different time course | short against long waits |
| leakage to state 2 | partly; shift about 2f | several waits |
| two hidden qubits sharing the readers | **no** for two readers with similar shifts: the sum is reported | more readers with different shifts |
| wrong shifts (10 %) | hardly; 2 to 13 % bias | calibration |
| common frequency noise | yes: opposite signs in q- and q+ | use both channels |
| linked readout errors of two readers | yes: constant in time, only in q+ | a wait of zero |

## 3. Counterexamples that fool it (synthetic)

![Counterexamples](results/phase8/figures/counterexamples.png)

Three processes with **no excitation at all** are reported as 0.35 to 1.35 % excitation. In the other direction, 1 % leakage is reported as only 0.4 to 0.7 %. Allowing joint loss and shared noise repairs the joint-loss case (reported: 0.00 %).
It does **not** repair everything: with large shifts, ZZ and shared noise are then overcorrected to -0.28 %.

**A warning about Phase 7.** Using one best wait saves shots but can remove the evidence that the model is wrong. In the ideal case above, the wrong model leaves 0.2 % of the signal unexplained at that wait, against 64 % over all waits.

A real counterexample is also in the recordings: coupled readers on ibm_fez show the ZZ effect tan²(πJt) computed from the maker's coupling. Medians, computed and measured: 0.17 and 0.20, 0.38 and 0.44, 2.1 and 1.5 (68, 24 and 26 points).

## 4. What it measured on real chips

![Time course](results/phase8/figures/course.png)

On ibm_phoenix (196 reader pairs, development data) excitation has to swing back at long waits. The signal keeps growing. One joint-loss rate for all pairs, 0.78 ± 0.05 per ms, improves chi-squared by 278 and excitation by 142. With both allowed, excitation falls to 0.12 ± 0.06 %.
On ibm_fez both are needed: 1.63 ± 0.17 % and 0.36 ± 0.06 per ms.

We tried to remove the effect:

| attack | result |
|---|---|
| Is it a hidden *qubit* after all? | Reader pairs at graph distance 4 share none and still show 0.18 ± 0.04 per ms. The rate falls with distance to zero. |
| Unknown ZZ between the readers? | Measured directly at distance 2: none (43 pairs per chip, about 0.1 kHz error each). The same test finds 8 and 16 kHz at distance 1. |
| Do both lose energy together? | No: 0.01 ± 0.02 and -0.02 ± 0.01 per ms. Only phase is lost. |
| Slow drift or mains hum? | Averages are removed every 100 shots and the hum is subtracted; the result stays. |
| Memory of the circuit before? | None found. Reset works for qubits that are never read. |
| Independent pair noise? | On ibm_phoenix three readers around one hidden qubit are hit together (-0.22 ± 0.02 per ms), three in a chain are not (-0.01 ± 0.01). Noise acting on separate pairs gives zero here. |

![Distance](results/phase8/figures/distance.png)

### An unexpected detail (exploratory, found after the tests)

![Growth](results/phase8/figures/growth.png)

The joint loss is zero at wait zero but does not start in proportion to time. Within about 2 µs a part of it is already there: 0.86 % [0.38, 1.40], 0.72 % [0.37, 1.09] and 1.38 % [0.63, 2.23] for coupled pairs on ibm_fez, ibm_kingston and ibm_marrakesh, and
0.23, 0.14 and 0.52 % two steps apart (all six intervals above zero). After that it grows steadily.

This is what a **second hidden object** would do if it is sometimes already excited when the shot starts and shifts its neighbours by roughly 100 kHz or more, far beyond the few kHz between qubits. Candidates are an excited tunable coupler, a leaked qubit, or photons left in a resonator.
These data cannot choose between them. The lines above use the maker's ZZ values for coupled pairs; pairs two steps apart do not need them. A few strong pairs carry part of it (without the strongest 5 % the values fall by a third to nearly all, depending on chip and distance), so it may be local defects rather than a property of the whole chip.

**A test that could refute this:** idle runs with waits of 0.1 to 3 µs. A second hidden object predicts a fast rise and then a plateau. Pure random events predict a straight line through zero.

## 5. Measuring it properly

**Co-witness.** Read the qubit *and* watch one neighbour in the same shot. A true 1 turns the neighbour's phase by a known angle, a wrong reading does not. A joint loss of the readers cannot fake this. With a wrong partner the result is zero (-0.1 % [-1.3, 1.4] of the readings of 1).

| | readings of 1 | genuine share | really excited at the start |
|---|---|---|---|
| ibm_phoenix, three runs | 0.35 to 0.63 % | 4 to 11 % | about 0.03 % (weighted mean) |
| ibm_fez, two runs | 1.0 to 1.5 % | 29 to 43 % | about 0.2 % (weighted), 0.5 to 0.6 % (plain mean) |

So "direct" readings overstate excitation about 2 to 27 times here. The co-witness needs the qubit to be read, so it is not a method for qubits that must stay unread.

**Why single qubits still disagree.** The runs were hours apart and qubits change. Qubit 5 of ibm_fez went from 3.7 ± 0.2 % to 0.03 ± 0.01 %. Qubits 3 and 5 are also the two largest mismatches. Whether time alone explains ibm_fez needs both methods in one run.

## 6. Useful information in the "bad" measurements

1. **A clock inside the data.** About a dozen ibm_phoenix readers swing in frequency by 1 to 4 kHz at the frequency of the power grid. Its position in each block of circuits shows the hidden order of the shots: the processor runs 100 circuits in turn, once per shot, with 9.6 µs between shots.
   In the untouched run a fit gives 59.88 ± 0.02 Hz (error of the fit only; it assumes equal dead times). An unmodelled hum also imitates shared noise between readers.
2. **A map of joint loss**, a correlated error that matters for error correction and that single-qubit coherence times do not show.
3. **The true split** of "reading 1 from 0" into preparation and readout error.

![Hum](results/phase8/figures/mains.png)

## 7. Total cost

Processor time = shots × (wait + 9.55 µs). Queueing and set-up are not included.

| | ibm_phoenix | ibm_fez |
|---|---|---|
| Phase 7 headline | 4,000 shots | 4,000 shots |
| the same with its calibration (reader phases 76,000, shifts 76,000) | **at least 152,000 shots**, 13 s | the same |
| co-witness, shifts included | 208,000 shots, 11 s | 140,000 shots, 7 s |
| typical error for one qubit | indirect 0.47 %, co-witness 0.03 % | 1.34 %, 0.12 % |
| time to reach 0.1 % for a typical qubit, scaled | indirect 293 s, **co-witness 1 s** | 2,350 s, **10 s** |

Phase 7's "19 times fewer shots" remains true for precision with calibration already paid. For a single look, calibration is about 38 times the evaluation. The indirect method then has no cost advantage, and it estimates a different quantity.

## 8. What is known already

| our finding | earlier work |
|---|---|
| neighbours' state changes add dephasing | Shown, with a theory, by [Jurcevic and Govia 2022](https://arxiv.org/abs/2204.03104) |
| correlated two-qubit errors on processors | [Harper et al. 2019](https://arxiv.org/abs/1907.13022) found long-range pairs; [Harper and Flammia 2023](https://arxiv.org/abs/2303.00780); two-qubit noise spectra by [von Lüpke et al. 2019](https://arxiv.org/abs/1912.04982) and [Amezcua et al. 2026](https://arxiv.org/abs/2603.19373) |
| joint loss as a noise term | It resembles a weight-two term in [sparse Pauli-Lindblad models](https://arxiv.org/abs/2201.09866), whose usual form allows such terms only between coupled qubits. Ours also appears at distance 2. |
| 60 Hz in a transmon | [Vepsäläinen et al. 2021](https://arxiv.org/abs/2105.01107) |
| excitation from correlations, without good readout | [Kulikov et al. 2020](https://arxiv.org/abs/2001.00323), with two readings of one qubit. Co-witnessing uses a neighbour instead. |
| preparation and readout errors must be separated | [Laflamme, Lin and Mor 2022](https://arxiv.org/abs/2203.08114), [Yu and Wei 2023](https://arxiv.org/abs/2310.18881), [Khan et al. 2025](https://arxiv.org/abs/2509.19448) |
| excited or noisy couplers disturb neighbours | Considered by [Shirai et al. 2025](https://arxiv.org/abs/2511.01260); coupler noise hitting both qubits seen by [McCourt et al. 2022](https://arxiv.org/abs/2201.11173) |

**On discrepancies between indirect and direct values in the literature:** they are usually treated as mixed preparation and readout errors. Kulikov et al. found their methods to agree within errors, on one qubit. In a short search we did not find the opposite failure described here, a neighbour-based estimate that reads joint phase loss as excitation.
That is not a claim of novelty; the search was limited and the ingredients are known.

## 9. Corrections to earlier phases

The old reports stay as published. Read them with these changes:

- Phases 6 and 7, ibm_phoenix "about 0.6 % of unread qubits excited": **withdrawn**. Most of it is joint loss. The remaining value for all unread qubits is 0.12 ± 0.06 %.
- ibm_fez "1.8 to 2.1 %": partly joint loss, and still about twice the co-witness value.
- Phase 7 test D1 confirmed that the *signal* is real and repeatable. It did not test what causes it.
- Phase 7's shot savings are savings for measuring this mixed signal.

## 10. Limits

- The cause of the joint loss is unknown. We describe its behaviour only.
- C3 depends on the maker's ZZ values. On ibm_marrakesh, weakly coupled pairs show more excess (2.6 per ms) than strongly coupled ones (0.7).
- ibm_fez, ibm_kingston and ibm_marrakesh are one design. Only ibm_phoenix differs.
- Section 4 rests on development data except for C3 and C4. The fast start was found after opening all data and is not confirmed.
- Nothing here concerns the predictability of quantum outcomes. These are ordinary device imperfections.

## Reproduce

```bash
uv run butterfly phase8 fetch
```

```bash
uv run butterfly phase8 fetch_confirmation
```

```bash
uv run butterfly phase8 all
```

```bash
uv run butterfly phase8 report
```
