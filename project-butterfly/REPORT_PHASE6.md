# Phase 6: trying to break the hidden qubit

Phase 5 ended with a claim that was easy to like: a qubit nobody measured leaves its fingerprint in two that were. This phase tried to destroy it.

## Verdict

1. **The method works where the answer is known, including the direction.** On two IBM processors, qubits that were *never read* were reconstructed from their neighbours. On `ibm_fez`, whose data stayed sealed until the rule was public, the direction was right for **97 %** of 89 read qubits and the typical
   size error was 14 %. It also found the one coupling with the opposite sign among 15 that a separate experiment had measured.
2. **The claim about `ibmq_lima` got weaker, not stronger.** On untouched data the two sizes came back (42.6 and 49.6 kHz; published 42.7 and 48.9). But an object that is *never reset*, with a lifetime near 12 µs, explains the same data exactly as well. By our own rule this counts **against** qubit 1.
   The direction still contradicts the Hamiltonian. **We cannot say that the hidden object is qubit 1.** It is a candidate with matching sizes and an unexplained direction.
3. **It can detect errors in qubits nobody read.** Unread qubits that were prepared in 0 turned out to be excited 0.64 ± 0.06 % (`ibm_phoenix`) and 2.4 ± 0.3 % (`ibm_fez`) of the time, averaged over the chip. Scrambled partners gave zero.
4. **It is not a general-purpose diagnostic.** Values for single qubits did not agree with direct readout, and it needs roughly **3,000 to 5,000 times more shots** than reading the qubit. It is worth considering only where reading is impossible, or for data that already exist.
5. **The idea is not new.** Hidden Markov models already infer leakage in unread qubits, and a 2026 framework already fits hidden qubits coupled to two observed ones (section 6).

Rules and their dates: [PREREGISTRATION_PHASE6.md](PREREGISTRATION_PHASE6.md), including five deviations. All runs, failures included: [EXPERIMENT_LEDGER.md](EXPERIMENT_LEDGER.md), E18 to E29. Results: `results/phase6/`.

## 1. Which way should the shifts point?

Derived twice from theory, without outcomes (`phase6/signs.py`).

- **Hamiltonian.** Four coupled transmons with IBM's own parameters for `ibmq_lima`: exciting qubit 1 **raises** qubit 0 by 42.68 kHz and qubit 2 by 48.94 kHz. Moving qubit 1 by ±30 MHz keeps both positive (40 to 53 kHz).
- **Pulses.** After `sx` and a wait, a *raised* qubit gives **more** ones in the X measurement, both with the textbook gates and with `rz(+90) sx`. One plausible variant, `rz(-90) sx`, reverses this. The paper only says "appropriate basis change operation"
  ([arXiv 2505.23622](https://arxiv.org/abs/2505.23622)); an earlier paper of the same group uses "individual X(π/2) gates and virtual-Z gates" ([arXiv 2306.13021](https://arxiv.org/abs/2306.13021)), which fits both.

So the contradiction rests on the sign of one 90° rotation that the public record does not state. The drive frequency is given once for the whole campaign, so its re-calibrations cannot settle the matter either. Only the people who ran the circuits can answer this.

## 2. Positive control: Phoenix, qubit 86

In [arXiv 2612.34673](https://arxiv.org/abs/2612.34673) four neighbours watch one qubit on purpose. Data: [Zenodo 24527678](https://doi.org/10.5281/zenodo.24527678). Our method got only the neighbours' outcomes. It learned on batch 0 and was tested on batches 1 to 3.

| Test | Result | Verdict |
|---|---|---|
| P1 Forecast the hidden bit (82,944 shots) | AUC 0.887 (0.883 to 0.890); 0.564 bit against 0.903 for the base rate; calibration slope 0.94 | **Confirmed.** As good as the authors' filter with its known calibration (difference 0.001 ± 0.002 bit) |
| P2 Sizes | 11.0, 14.8, 22.0, 10.3 kHz against 11.3 ± 0.7, 14.7 ± 0.4, 16.0 ± 3.8, 10.3 ± 0.5 | **Confirmed, weakly for the third:** it is 38 % off and passes only because the reference is imprecise. Against the authors' calibration (17.3) it is 27 % too large |
| P3 Direction | All four positive | **Confirmed** |
| P4 Rates | Flip 0.106 per cycle (set: 0.10); excited at the start 3 % | **Confirmed** |
| P5 Invents nothing | After permuting shots, 1 % of the link remains | **Confirmed** |
| P6 A second hidden qubit | The control pairs deviate too | **Test failed.** No conclusion |

![Forecast of a bit the method never saw](results/phase6/figures/p6_fig1_hidden_bit.png)

**A failure worth knowing.** The obvious version, one hidden two-state chain, went wrong on batch 0: it locked on to a slow private flicker of neighbour 87 and called that the hidden qubit. It worked only after every neighbour was allowed a flicker of its own. *One* noisy neighbour can impersonate a hidden qubit; a naive passive diagnostic would report a ghost.

**What this control cannot show.** One readout axis measures direction only relative to the neighbour's own Ramsey calibration.

## 3. Whole chips with qubits that were never read

[Zenodo 25009164](https://doi.org/10.5281/zenodo.25009164) (Indahl 2026) contains a run made for another purpose. Half of the chip is prepared in 0, 1 or + and never read; the other half runs Ramsey clocks. The method sees only the *correlations* between clocks in the + arm. The answer comes from the arm with all
unread qubits in 1.

| | `ibm_phoenix` (development) | `ibm_fez` (sealed) | Rule |
|---|---|---|---|
| Never-read qubits; couplings | 60; 218 | 64; 176 | |
| **C1** Direction right | 100 % | **97 %** of 89 | ≥ 85 %: **confirmed** |
| Margin over the opposite direction | 1,724 | **2,684** | ≥ 100: **confirmed** |
| **C2** Typical error of the summed shift | 2.4 of 47 kHz | **1.6 of 11.4 kHz (14 %)** | < 30 %: **confirmed** |
| **C3** Unread qubits excited although prepared in 0 | 0.64 ± 0.06 % | **2.35 ± 0.30 %** | > 3 SE, scrambled ≈ 0: **confirmed** |

**A stricter check, not preregistered.** In another run each neighbour was prepared by hand in 0 or 1. On the couplings present in both runs the signs agree 12 of 12 and 15 of 15 times, with correlations of 0.77 and 0.93. Fez has one coupling with the opposite sign, between qubits 68 and 69: −3.8 kHz measured, −4.8 kHz inferred. Any
positive value fits 64 units worse. The method does not simply repeat "everything goes up".

![Inferred against measured couplings](results/phase6/figures/p6_fig2_direction.png)

![Excitation of qubits that were prepared in 0 and never read](results/phase6/figures/p6_fig3_excitation.png)

**Limits found here.**

- *Direction is fragile.* From random starts the optimiser found the sizes (about 13 kHz) but the direction only in 58 to 65 % of cases. It needs starts with a common sign, and clocks that are slightly detuned. Exactly on resonance, X and Y data of a pair would not contain the direction.
- *Single qubits are not reliable.* Against direct readout in a job some hours later the rank correlation was 0.11 (p = 0.58) on Fez and 0.34 (p = 0.09) on Phoenix. The method says 10 ± 1 % for qubit 3; direct readout says 2 %. The chip averages are of similar size (2.2 against 1.5 %, and 0.7 against 0.4 %) but not equal.

## 4. `ibmq_lima`: the attacks

Window 4 (sweeps 5,000 to 10,000) had never been used for a pair analysis.

| Test | Result | Verdict |
|---|---|---|
| L1 Is the wrong direction real? | It explains 123 units more than the best fit in the predicted direction; at the published sizes 378 more | **Threshold of 150 missed.** Same tendency, not confirmed |
| L2 Do the sizes return? | 42.6 ± 0.8 and 49.6 ± 0.8 kHz; 195 units better than "joint scrambling" | **Confirmed** |
| L3 Could something that is never reset do it? | Yes: lifetime 12 µs, shifts 34 and 45 kHz, difference 0.005 units | **Against qubit 1** |

![The reset attack](results/phase6/figures/p6_fig4_reset.png)

The idea behind L3: qubits are reset before every shot, a defect in the chip is not. A long-lived object that nobody resets is excluded. A short-lived one is not. With all four windows together (exploratory) qubit 1 at its published values is ahead by 76 units (95 % interval 17 to 126), but the newest window alone shows no difference (−2; −27 to 23).
The rule was set for the new window, and there the attack succeeded.

### Competing explanations

| Explanation | `ibmq_lima` | Test chips, where the cause is known |
|---|---|---|
| Readout crosstalk | Would not depend on the waiting time and would show in Z, where the link is −0.03 ± 0.01 %. Cannot make the main effect. A constant 0.4 % link stays unexplained | Loses to unread qubits by 4,411 and 4,639 units although it has more free parameters. 1 % crosstalk would shift the inferred excitation by −0.3 % or less |
| Shared classical noise | 0.1 ± 0.2 % once a third party is allowed | Loses by 4,725 and 5,081 units. A small real part on Phoenix (5 standard errors), none on Fez |
| Direct coupling of 0 and 2 | 0.022 kHz from the Hamiltonian, about 2,000 times too small | |
| Qubit 1 in its third level | Shifts of +184 and −136 kHz: 240 units worse or more in window 4 | |
| Qubit 1 mostly excited, sometimes in 0 | Would reverse the direction, but needs a lifetime of about 3 ms; published 83 µs | |
| **Something never reset, lifetime ~12 µs** | **Not excluded** | |
| **One reversed 90° rotation in the X measurement** | **Not excluded.** Would remove the direction problem | |

## 5. Could this become a passive diagnostic?

| Question | Finding |
|---|---|
| What is needed? | At least two read neighbours of the same unread qubit, their own Ramsey calibration, X and Y data at several waiting times. For blind learning without waiting times: at least three neighbours |
| Detection limit (real shots of known states, mixed by us: *semi-synthetic*) | Four neighbours with shifts of 9 to 17 kHz, 10 µs wait: 5 % excitation needs about 2,000 shots, 2 % about 10,000, 0.5 to 1 % about 50,000 |
| Against direct readout | 76,000 shots on a whole chip give ± 1.3 to 2.0 % per unread qubit; direct readout gives ± 0.02 to 0.04 % |
| Where it could pay | Couplers and defects without a readout line; archived data; experiments in which reading the qubit would disturb the run |
| Where it misleads | Private flicker of one neighbour; two unread qubits shared by the same pair; objects that behave like a qubit (section 4) |

The honest answer is **no** to "general-purpose", and **a narrow yes** to "possible where direct measurement is not".

## 6. Is it new?

Not the principle.

- [Bultink et al. 2020](https://arxiv.org/abs/1905.12731) detect leakage of data qubits with hidden Markov models from parity outcomes alone; [Varbanov et al. 2020](https://arxiv.org/abs/2002.07119) extend it to the surface code.
- [LIMINAL (Severin et al. 2026)](https://arxiv.org/abs/2605.00626) tests hidden-qubit extensions of processor models, including one hidden element coupled to both observed qubits, from tomography.
- [arXiv 2612.34673](https://arxiv.org/abs/2612.34673) reads a neighbour's state through residual ZZ on purpose. [arXiv 2510.12894](https://arxiv.org/abs/2510.12894) fits single-qubit revivals to a spectator.

We found no earlier report of two parts: a signed map of couplings to never-read qubits across a whole chip from correlations alone, checked against prepared states, and an estimate of their spontaneous excitation at the 1 % level. Our search was limited, so this is not a claim of priority. Both are modest steps from known methods.

## 7. Other datasets

| Dataset | Status |
|---|---|
| [25009164](https://doi.org/10.5281/zenodo.25009164) IBM Fez, Phoenix and others | **Used.** Two runs. The archive has more, among them repeated readouts on Kingston and Marrakesh, not analysed here |
| [25326225](https://zenodo.org/records/25326225) Tuna-9, ordered outcomes | Description read: gate sequences on two qubits, no Ramsey clocks around an unread qubit |
| [13273331](https://zenodo.org/records/13273331) Google surface codes | Data qubits are unread until the end, so in principle suitable, but we expect their decoupling pulses to cancel much of the ZZ shift, and the files hold 5.7 to 65 GB. Existing leakage methods fit better |
| [7249678](https://zenodo.org/records/7249678), [16568030](https://zenodo.org/records/16568030) Correlated errors from phonons and gamma rays | Archives of figure data (3 and 13 MB); whether they hold single outcomes was not checked |
| [23261019](https://zenodo.org/records/23261019), [20272164](https://zenodo.org/records/20272164) Gate crosstalk; soft readout | Judged by description only; no unread qubit between clocks |

## 8. What would settle `ibmq_lima`

1. **One sentence from the authors:** which rotation preceded the X measurement? If it was `rz(-90) sx`, the direction agrees with qubit 1.
2. **What qubit 1 did:** idle, reset before each shot, ever read?
3. **A new run on any chip:** the same circuits with the middle qubit in 0, 1 and +, plus one circuit with a known detuning. That separates a qubit, which answers to preparation and reset, from anything that does not. No money was spent and no hardware was used in this project.

## Reproduce

```bash
uv run butterfly phase6 fetch
```

```bash
uv run butterfly phase6 signs,hidden_bit,negative_control,blind_learning,second_hidden,threshold
```

```bash
uv run butterfly phase6 chip_phoenix,chip_fez,chip_rivals,direct_check,report
```

The Lima parts (`lima_seen`, `lima_window4`, `lima_duel`) need the Phase 5 forecasts and, for window 4, the same forecasts for sweeps 5,000 to 10,000: `uv run butterfly phase6 lima_forecast` (about 15 minutes on four cores).
