# Phase 7: how few measurements reveal a hidden qubit?

**Short answer.** On recordings of real chips, 19 times fewer shots give the same precision for the average excitation of qubits nobody reads (rule fixed before the test). For a single hidden qubit the saving on existing recordings is about 178 times on ibm_phoenix and 13 times on ibm_fez. Circuits
that nobody has run yet should reach about 320 and 25 times. Reading the qubit directly is still 6 times cheaper on ibm_phoenix and 130 times cheaper on ibm_fez.

Most of the saving comes from two plain things: waiting the right time, and weighting the evidence correctly. The clever parts (Bayesian scheduling, early stopping, entangled readers) add little or nothing. Part of the gain repairs our own Phase 6 method, which was a weak baseline.

Phase 7 used other people's recordings only ([Zenodo 25009164](https://doi.org/10.5281/zenodo.25009164), [24527678](https://zenodo.org/records/24527678)). No new experiment was run. Rules: [PREREGISTRATION_PHASE7.md](PREREGISTRATION_PHASE7.md). Attempts one by one: [EXPERIMENT_LEDGER.md](EXPERIMENT_LEDGER.md), E30 to E41.

## 1. Why did it take so many shots?

A hidden qubit is excited in a small share *p* of the shots. Its neighbours ("readers") then turn a little further during their Ramsey wait. Nobody knows in advance how often a reader answers 1 when the hidden qubit is quiet. A small change of one reader is therefore no evidence; only answers that change **together** are.

For *d* readers the information per shot about a small *p* is

> I = (1 + x₁)(1 + x₂)…(1 + x_d) − 1 − (x₁ + … + x_d), and the shots needed are about 18 / (p² I) for 3 sigma with 90 % power.

x = (b − a)² / (a(1 − a)) is the strength of one reader; a and b are its probabilities of answering 1 with the hidden qubit quiet and excited. The formula was checked against the exact relative entropy.

Three things follow.

1. **One reader alone says nothing** (I = 0), however good it is.
2. **Weak readers are punished twice.** For two readers I = x². With x around 0.1 to 0.5, as in a scan over all waits, almost every shot is wasted. In the Phase 6 data the best 16 of 76 circuits hold 93 % of the information on ibm_phoenix and 66 % on ibm_fez.
3. **The cost grows as 1/p² for weak readers and closer to 1/p for strong ones.** A strong reader sits at a dark fringe: it almost always answers 0 unless the neighbour is excited.

## 2. Limits

| Limit | Meaning | Shots at p = 1 % |
|---|---|---|
| Counting | below ln(10)/p the hidden qubit has a 10 % chance of never being excited | 230 |
| Any four readers, however good, without a reference run | what they share is at most (d − 1) times the entropy of the hidden bit | 33 (weaker than counting here) |
| Four readers like ibm_phoenix (13 kHz, T2 120 µs) at their best wait | relative entropy to the closest world without a hidden qubit; also holds for tests that stop early | 920 |
| The same with three, two readers | | 2,300 and 11,000 |
| Four readers like ibm_fez (5 kHz, T2 90 µs) | | 55,000 |

The simple test we use needs 1.7 to 2.6 times more shots than its limit at p = 1 %, so better statistics cannot give another order of magnitude. Better readers can: what counts is shift × coherence time. Four readers instead of two are worth a factor of about 9 on ibm_phoenix-like devices, which is what a square lattice offers over a chain. In the heavy-hexagon
lattice a qubit has two or three neighbours.

## 3. Results on real shots

![Precision against shots](results/phase7/figures/precision.png)

**Average excitation of all never-read qubits**

| | Phase 6, 76,000 shots | New, 4,000 shots | Saving | from better weights | from choosing circuits |
|---|---|---|---|---|---|
| ibm_fez (rule fixed before, D1) | 2.35 ± 0.30 % | 1.77 ± 0.30 % | **19×** | 5.2× | 3.7× |
| ibm_phoenix (development) | 0.64 ± 0.06 % | 0.49 ± 0.06 % | 15× | 1.8× | 8.0× |

**One hidden qubit at a time** (exploratory)

| | ibm_phoenix | ibm_fez |
|---|---|---|
| Saving with the four best circuits of each qubit, median (middle half) | 178× (87 to 262) | 13× (11 to 20) |
| The same against the *new* weights with all circuits | 12× | 9× |
| Saving with one common set of four circuits for the whole chip | 101× | **3.5×** |
| Qubits more than 3 SE above zero: Phase 6 → new | 1 → 15 of 60 | 8 → 7 of 64 |
| The same after scrambling the shots | 0 | 0 |

The 178 is large because the Phase 6 estimate for single qubits ignored how informative each circuit is. The fair number for "choosing circuits" alone is 9 to 12. Precision here means the error expected without any excitation.

**Does the theory predict real readers? (D2)** Strength predicted from one half of the shots, measured in the other half, neighbour prepared by the experimenters: median ratio 1.01 (40 edges) and 0.99 (66 edges). Single edges scatter, weak ones by factors of up to about twelve.

![Predicted and measured strength](results/phase7/figures/readers.png)

## 4. Results on mixed data (semi-synthetic)

- **Four readers, 1 % excitation, ibm_phoenix (D3):** 2,850 shots instead of 30,100, a median saving of 10. The readers' responses are measured; that they surround one hidden qubit is assumed. Against the new weights with all waits the saving is about 3.7.
- **Four real neighbours of one real qubit, measured together** (Phoenix, qubit 86). At the wait its experimenters had already chosen, our full four-reader score needs 93,000 shots at 1 % and the simple Phase 6 filter 104,000. At 5 and 10 % the filter is as good or better. **Better statistics alone bring almost nothing once the wait is good.** 10 µs was too short for this purpose.

## 5. Designs that need a new experiment

![Shots needed](results/phase7/figures/ladder.png)

Each reader waits 22 to 30 µs on ibm_phoenix (18 to 54 µs on ibm_fez) and turns its last pulse to its own dark fringe, which costs no extra gate. From measured clocks and shifts we expect, at 1 % excitation:

| Median over hidden qubits | ibm_phoenix | ibm_fez |
|---|---|---|
| Phase 6 | 2,470,000 | 4,870,000 |
| New circuits (**projected**) | 7,200 | 289,000 |
| Median saving | 320× | 25× |
| Direct readout with known error | 1,250 | 2,170 |

A test that could refute this: ibm_phoenix or a similar chip, unread qubits prepared in 0 and, in a random 1 % of the shots, in 1. If four readers with these settings need more than about 15,000 shots at the median, the projection is wrong.

Repeating the questions within the lifetime of the hidden qubit should help further: with three rounds, 4 to 8 times more information per round (theory). It also lets each reader's own slow noise imitate a hidden qubit, so only links *between* readers should count; that still leaves 4 to 6 times. Following hidden states over
repeated checks is [established](https://arxiv.org/abs/1905.12731).

Direct readout has its own blind spot: without a reference it cannot tell excitation from readout error, so its figures assume that this error is known.

## 6. What did not help

| Idea | Outcome |
|---|---|
| Stopping early | 1.2× on ibm_fez, 1.36× on ibm_phoenix. D4 failed. Its real use is safety: looking repeatedly without correction gave 12 % false alarms on ibm_phoenix instead of 0.1 %. |
| Bayes chooses the next wait (simulated, shifts unknown) | Against one good fixed wait the median is equal (13,500 and 13,800 shots with three readers) and the mean 1.4 to 1.7 times better at 1 %: it rescues unlucky cases. Against a scan over all waits about 3 times. |
| Entangled readers | Worse. Four readers joined into one lose everything (one reader alone says nothing); two pairs keep 1 to 13 % of the information. |
| Full four-reader likelihood | At most 1.1× at a good wait. |
| Precise calibration | Hardly needed. One typical shift for all couplings and clocks taken from the same 4,000 shots gave equal precision on ibm_phoenix and 1.4 times worse on ibm_fez. |

![Bayesian scheduling](results/phase7/figures/adaptive.png)

## 7. Trying to break it

- **Wrong neighbours.** Readers that share no hidden qubit, with the same clocks and shots: averages between −0.15 and +0.11 % on ibm_phoenix and between −0.54 and +0.68 % on ibm_fez, centred on zero and as wide as the noise.
- **Wrong map.** Shifts off by 40 % on average leave the signal above 3 SE in every try.
- **Other shots.** On ibm_phoenix the two halves by copy differ by 2.3 SE (0.63 and 0.36 %); by time they agree. On ibm_fez both agree.
- **Other circuits.** Of the 15 qubits found on ibm_phoenix, 11 are also above 2 SE in the 72 circuits not used to find them; on ibm_fez 4 of 7.
- **Direct readout, unresolved.** The values of *single* qubits still do not follow direct readout in another job (rank correlation 0.07 and 0.12). Qubit 3 on ibm_fez is 7 to 11 % excited by inference and at most 1.8 % by readout. Better precision did not cure this Phase 6 problem, so the cause is not only noise. Possible:
  the excitation depends on the circuit, changed within hours, or something else moves the same readers. **We can say that something hidden moves these readers together, not how excited a given qubit is.**

## 8. What is demonstrated, and what is not

| Claim | Status |
|---|---|
| 19× (15×) fewer shots for the chip average | retrospective, real shots; ibm_fez with the rule fixed before, but not blind |
| 13× to 178× for single hidden qubits | retrospective, real shots, exploratory; precision, not correctness of each value |
| 10× with four readers at 1 % | semi-synthetic |
| 25× to 320× | projected, needs new experiments |
| Scheduling, entangled readers, repeated rounds | simulation or theory |

Hidden costs: choosing the best circuits used the full calibration (76,000 shots for the clocks, plus the map of shifts). That pays off for repeated monitoring, not for a single look. Strong readers need a stable frequency: a phase error of 0.3 rad leaves 56 % of the information of four ibm_phoenix-like readers, 0.6 rad 13 %.

**When to use this at all.** If the qubit can be read, read it. If it can take part in gates, an ancilla check is the established way. What remains are objects without readout or control.

## 9. Earlier work

We claim no new principle. A targeted search, not a complete one, found every ingredient:

- Crosstalk as broken independence between regions, with a test that needs many settings and samples: [Sarovar et al.](https://arxiv.org/abs/1908.09855). It assumes no mechanism, which makes it general and expensive.
- Spectator qubits that flag crosstalk in single shots, with timing adapted to known parameters: [Kang et al.](https://arxiv.org/abs/2502.14225), after [Harper et al.](https://arxiv.org/abs/2402.02753). The closest in spirit; the results there are simulations.
- Hidden leakage from repeated parity checks with hidden Markov models: [Bultink et al.](https://arxiv.org/abs/1905.12731)
- Many correlated errors learned at once with few samples: [Harper, Flammia, Wallman](https://arxiv.org/abs/1907.13022), [sparse noise](https://arxiv.org/abs/2007.07901), [Rouzé et al.](https://arxiv.org/abs/2307.02959). They prepare and read the qubits concerned.
- Bayesian choice of Ramsey waits, 2 to 4 times faster: [McMichael et al.](https://arxiv.org/abs/2105.02327); in real time on a transmon: [Berritta et al.](https://arxiv.org/abs/2501.05386) Our small gain fits.
- Limits for sequential quantum tests: [Martínez-Vargas et al.](https://arxiv.org/abs/2011.10773); tests valid at any time in tomography: [Cumitini et al.](https://arxiv.org/abs/2601.20761)
- Hidden binary causes found from the covariance of binary observers: [tetrad constraints](https://arxiv.org/abs/2009.08606).

We did not find the reference-free information formula applied to Ramsey spectators, nor a measured shot budget for passive detection. Not finding is weak evidence, and the formula is a short calculation.

## 10. Repeat it

```bash
uv run butterfly phase7 fetch
```
```bash
uv run butterfly phase7 rescore_fez,readers_direct_phoenix,readers_direct_fez,groups_phoenix_4,stopping_fez,verdicts
```
```bash
uv run butterfly phase7 report
```

Phase 7 changes no earlier report. Phase 6's costs stand as measured with its method; its sentence that passive detection is 3,000 to 5,000 times more expensive than readout applies to that schedule, not to the principle.
