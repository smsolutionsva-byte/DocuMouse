# Preregistration — Project Butterfly, Phase 2

Frozen by the git commit that first adds this file, together with `configs/phase2.yaml` and `src/butterfly/phase2/`.
Later changes go in the **Deviations log** at the end, never into the frozen text. Phase 1 documents and results are not
changed. **Phase 1 exploratory findings are treated as reasons to ask a question, not as evidence for the answer.**

## 0. What was already known when this was frozen

- **Atom interferometer (H1–H3).** We read the paper (Nat. Commun. 15, 6406, 2024), whose figures show that rotation
  physics explains the measured phase and contrast. H1 is therefore a **re-test of a published relation** with a matched
  history-only comparison; it is not a new discovery whatever its result. The parts not reported there are the matched
  history comparison, forecasts issued *before* the atoms are released, and transfer to unseen conditions. We checked the pairing of
  telemetry and shots using logged rotation rates only (r ≥ 0.996 at lag 0, ≤ 0.64 at ±1 shot). While finding out the file
  format we saw about four outcome values in each of two training runs. The authors' mirror gain (−0.013) was derived
  from the June 2023 data; ours is fitted to March training runs only.
- **Hammer runs 321 and 419 (H4).** We knew from the paper that strikes raise the excitation probability. While checking label
  thresholds we saw the overall event rates (0.68 % struck, 0.15 % air shot) and pooled readout histograms. No time-resolved outcome
  was computed. **The archived accelerometer file for the air shot is byte-identical to the file for the
  strikes**, so no vibration record of the air shot exists and none will be invented.
- **Gravimeter (H5).** We saw a few raw rows and header averages. No relation between gravity and a sensor was computed.
  Semi-synthetic runs show the design can detect about 60 nm/s² per K of head temperature, not 20.
- **Two-qubit hammer run 833 (H6).** No outcome was analysed. The strike period (1501 ms) came from the accelerometer alone. H6 was
  *suggested* by Phase 1 run 751, so run 751 cannot confirm it.
- **Simulations (H7).** One pilot replicate per mechanism was run with another seed (999); adaptive decoding helped in most of them.
- Synthetic checks changed the design three times: (i) equal-width sham padding everywhere; (ii) CPU thread limits; (iii) the
  same-shot statistic now divides out the ratio expected from a steep shared profile, and bin edges
  no longer coincide with integer times (that bug biased the statistic by −11 %).

## 1. Data

| Test | Data | Superposition measured? | Telemetry |
|---|---|---|---|
| H1–H3 | Rb-87 atom interferometer, Zenodo 11543715 | **Yes.** Every atom is split by a π/2 pulse and recombined | gyroscope 1 kHz and accelerometers 2.5 kHz, synchronous, on the apparatus |
| H4 | Transmon repeated readout under hammer strikes, Zenodo 11034817 run 321 | No: energy-basis readout | one 35 s accelerometer record sharing the trigger; **not simultaneous per record** |
| H5 | Absolute atom gravimeter, Zenodo 4279110 | Yes, but only 10-minute averages | 12 housekeeping sensors |
| H6 | Two transmons under hammer strikes, run 833 | No | strike period only |
| H7 | Stim simulation | simulated | none |

**What an atom-interferometer outcome is.** The archive gives the *fraction* of atoms found in one state, not each atom's
result. Telemetry can at best predict the *probability*. The information left in one atom's result when that probability is known
exactly will be reported next to every gain. Nothing here can show that an individual quantum outcome is predictable.

Exclusions, fixed on telemetry only: run 2023-03-15/30 (stream has 28 windows); 2022-09-02 runs (no stream); shots without a
complete telemetry window. Kept although different: run 15 (real-time feedback flag 0 rather than 1).

## 2. Comparison rule

All arms use one learner, the same rows and the same number of columns. A block an arm may not see is replaced by a **sham**:
the same block shifted in time within its record. History gets features of equal number and deliberately strong
ones (rolling fringe fit for atoms; Bayesian hammer-schedule tracker for the qubit). Every arm knows the experimenter's own
settings (laser phase, wavevector sign). Splits are chronological by whole run; nothing is shuffled.

gain = (loss of history + sham sensor − loss of history + real sensor) / loss of a constant forecast.

## 3. Primary hypotheses

| ID | H1 (the null is "no gain") | Held-out data | Smallest meaningful effect |
|---|---|---|---|
| **H1** nowcast | Motion measured during the interferometer predicts the outcome beyond history | rigid 0510/16, 0511/34; pointing 0317/11–20, 0320/22–25 | 5 % |
| **H2** early warning | Telemetry that ends **100 ms before the atoms are released** does so | same | 5 % |
| **H3** unseen conditions | H1's gain survives rotation twice as large as trained (0511/34) and an apparatus three months later (0612/16–19) | those runs | 5 % |
| **H4** sudden shock | The accelerometer predicts strike-induced excitation beyond qubit history and a learned schedule | last ~30 % of run 321 | 1 % (log loss) |
| **H5** calibration drift | Housekeeping sensors predict the next hour of gravity readings beyond history, tide and ocean loading | captures after 2020-03-20 | 5 % |
| **H6** two-qubit residual | Two qubits are excited in the *same shot* more often than a shared phase-dependent rate allows | run 833 | 10 % |

H1–H6 form one Holm family, α = 0.01, one-sided, block bootstrap with 4,000 resamples (20 shots; 1 record; 12 h; 1 record).
"Supported (meaningful)" also needs the lower 99 % limit to exceed the smallest meaningful effect.

**H7** (simulation, reported apart, so it cannot dilute or lend weight to real-data results): after an unannounced change of
noise mechanism, a decoder that re-estimates weights from syndromes makes fewer logical errors than one keeping its old weights
(distance 5, 4,000 shots after the change, six mechanisms pooled, 5 % smallest meaningful effect).

## 4. How H6 will be interpreted

| Observation | Reading |
|---|---|
| Joint readout errors in separate preparations exceed independence, or one readout cloud moves when the other qubit is excited | readout crosstalk can explain the excess |
| Excess only at lag 0, smooth curve elsewhere | same-shot mechanism: crosstalk or one event exciting both; timing alone cannot separate them |
| Excess spread over ±1 to ±5 ms | shared burst of finite width: a common *rate*, no direct coupling needed |
| Excess disappears with strict labels | misclassified, ambiguous shots |
| Synthetic worlds with a shared rate and variable strike strength reach the same value | nothing beyond heterogeneity is needed |

None of these establishes a cause. Any causal wording needs an experiment that changes one factor.

## 5. Secondary and exploratory (no confirmatory claims)

Lead time curve 0–800 ms; ridge and boosted trees; sensor alone; known-physics model; gain by rotation rate; vibration
as a forecast of forecast *error*; learning curves from 10–120 shots (cold start); gain by strike number; avoidable share of
strike damage versus alarm latency; 10 min and 6 h drift horizons; same-site and new-site; run 751 re-examined; labels made strict;
tube-off data; decoder results by mechanism and time since change; value of a perfect "something changed" flag against a
sham flag; pilot-bit table; synthetic single-shot regimes including frequency change, amplitude change,
irregular interference and reversed coupling.

**Noise-frequency change** and **irregular interference** have no authentic outcome-plus-telemetry data that we could find.
They are tested in simulation only and no claim about real devices will be made from them.

## 6. Negative controls

Telemetry of another run; apparatus at rest (0320/21); sham sensor in every contrast; fully null semi-synthetic
worlds; hammer without impact; simulated null worlds for H6; unrelated sensor in the simulated regimes. **If a control
shows a gain with its 99 % interval above zero, the matching primary result is not claimed until explained.**

## 7. Stop rules and limits

One confirmatory run per test from a clean commit. No change of features, learner, split or threshold afterwards. If code
fails, the fix and its commit are logged below. Known limits: atom ensembles, two instruments, one laboratory each; run
order within a day; telemetry stream has a few per cent of missing samples so lead times are uncertain by a few ms per 100 ms; gyroscope
measures one axis; vibration is already fed back to the laser by the apparatus, so only the remaining effect is testable; sensor and qubit
in H4 were not recorded at the same time; H5 has 3 same-site held-out captures.

## Deviations log

(none at freezing)

**D1. The preregistered sham was too generous for H1–H3.** Telemetry columns contain the known phase formula evaluated on
the sensor *and the commanded laser phase*. Moving whole rows therefore also hid a setting that every arm should know. The
control "apparatus at rest" exposed this: it showed a gain (3.7 %, 99 % CI 2.4–5.7 %), which by section 6 blocks any claim until
explained. Post-hoc part `atoms_followup` moves only the raw sensor record and rebuilds the features. The preregistered
numbers stay in `atoms_main` and in the verdict table; the stricter numbers are shown beside them.

**D2. The physics baseline was weak.** With published constants it explained little of the training data, and the fitted
mirror gain stopped at the edge of our grid (−0.06). `atoms_followup` fits the coefficients of the same formula on training runs.
It is post hoc and not used for any verdict.

**D3. Post-hoc explanations of failures** (`atoms_followup`: June session learned from June; `drift_followup`: which captures dominate;
`pairs_followup`: timing of joint errors in preparation files). None changes a verdict.

**D4. `pairs_main` was started while follow-up code was being added,** so its provenance said "dirty source" although
its own code was unchanged. It was run again from a clean commit; the first metrics are compared in the report.
