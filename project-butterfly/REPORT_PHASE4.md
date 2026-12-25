# Project Butterfly — Phase 4 report

**Independent validation, search for data, and preparation of a real experiment.** Phases 1–3 are unchanged.

## Answer

1. **The audit changed two conclusions.** The claim of "at least 0.84 unpredictable bits" is withdrawn: it was an upper estimate, not a lower limit. The advantage of our physics-based filter shrinks from 2.6 % to 1.4 % against a stronger baseline.
2. **No public dataset can test the original hypothesis.** None we found holds individual superposition outcomes together with environmental readings from the same place and time.
3. **More computation will not help.** We therefore stop running experiments on existing data. Any simulation would return only what we put into it, and public random bits without telemetry cannot show what telemetry adds.
4. **Such data exist, unpublished.** The closest match is at Lawrence Livermore National Laboratory. Requests are prepared; none has been sent.

## 1. Audit

Full text: [INDEPENDENT_AUDIT.md](INDEPENDENT_AUDIT.md). It was done by the same AI system, so it does not replace outside review.

| Checked | Result |
|---|---|
| "At least 0.84 bit remains" | **Withdrawn.** On its best circuit the same qubit was predictable to within 0.22 bit |
| Baseline in the Ramsey test | **Too weak.** Gain now 1.36 % (99 % CI 0.74 to 1.99) instead of 2.57 %; our threshold was 2 % |
| Baseline in the Google decoding test | Our adaptive prior (12.67 % logical errors) is no better than the archive's correlation-based prior (12.63 %) |
| Interferometer phase law | Confirmed by an independent derivation; one supporting argument was circular |
| Data leakage | None found |
| Citations | All resolve and match |
| Clean installation | Tests pass; 2,236 stored Phase 3 numbers rerun, no difference |

![A stronger baseline](results/phase4/figures/p4_fig1_baseline.png)

## 2. Search for data

**Required, all together:** (a) single outcomes, (b) of a superposition, (c) a physical sensor at the device, (d) a common clock, (e) enough quiet and disturbed time to test on later data.

**Searched:** Zenodo (28 queries, 414 different titles), Figshare, 40 or so DataCite queries (these also cover OSF, Dryad, 4TU, Dataverse and ETH), GitHub, data statements in Europe PMC, the NIST Bell archive, and the papers' own data statements.
**Not possible:** the sites of OSF, Dryad and Nature refused direct access, so we saw only their catalogue entries. GitHub limited part of the search. An unindexed dataset may exist.

### Closest candidates

| Source | Single outcomes | Superposition | Sensor at device | Public? | Missing |
|---|---|---|---|---|---|
| **[Castelli et al., Livermore](https://arxiv.org/abs/2512.18171)** | yes | **yes, Ramsey** | **radiation detectors above and below** | **no** | the files |
| [Li et al., BAQIS/IHEP](https://doi.org/10.6084/m9.figshare.28815041) | three 1 ms windows, chosen around events | parity sequence | two muon detectors | partly | public traces are averaged over qubits and smoothed; the 599 s raw record is not public |
| [Harrington et al., MIT](https://arxiv.org/abs/2402.03208) | yes, 62.8 billion cycles | no, decay | six scintillators | no | request needs sponsor approval |
| [Pinckney et al., MIT](https://arxiv.org/abs/2603.13460) | yes | yes, Ramsey | accelerator beam monitor | no | the files |
| [Binney et al., MIT](https://arxiv.org/abs/2603.16494) | yes | none mentioned | accelerometer, recorded separately | no | common clock, superposition |
| [Kono et al., EPFL](https://doi.org/10.5281/zenodo.11034817) | yes | **no, idle** | accelerometer | yes | superposition (used in Phase 1) |
| [Exail/LP2N](https://doi.org/10.5281/zenodo.11543715) | no, atom fractions | yes | gyroscope, accelerometers | yes | single atoms (used in Phase 2) |
| [DeBry et al., MIT-LL](https://arxiv.org/abs/2511.04767) | yes | yes | a second ion | no | the files |

### Examined and rejected

| Dataset | Reason |
|---|---|
| [QuTech error bursts](https://doi.org/10.4121/5fe71572-e7a9-4c07-88dd-3dfda3ff99a2), 75 GB | error events; no sensor record |
| Sundelin et al., Chalmers (Figshare 34803777) | times of parity events; no sensor |
| [Munich](https://doi.org/10.5281/zenodo.22936123), Delft and NIST Bell tests | single outcomes with times, **no environmental record**. NIST's notes mention a warming refrigerator but give no temperatures |
| ETH and Colorado Bell tests | beacon or summary data public; the rest on request; no telemetry mentioned |
| Loenen et al., diamond spins (4TU) | neighbouring spins as sensors, no environmental sensor |
| Zenodo 25322604 | 721 environmental files, but frequency ratios, no single ion outcomes |
| Zenodo 24989822 | IBM bits, no telemetry |
| Zenodo 7934347, 7774330 | classical or cosmic-ray random number generators, no qubit |
| Zenodo 24697949, 10160591 | simulations |
| 15 or so others from Phases 1–3 | aggregates, error events or no sensor |

**One tempting shortcut we did not take.** The Bell-test times could be joined to public weather, geomagnetic or cosmic-ray records. Those are not readings at the device, so a correlation would mean little and a null result less.

### Reading of the literature

That radiation changes the *probability* of a Ramsey outcome is already published. A successful test of that would be a replication. **What we did not find in any paper is the comparison our hypothesis needs:** sensors against the qubit's own history and a hardware model, per shot, on unseen data. That may be because it exists elsewhere, or because it is of limited interest; we make no claim of priority.

## 3. What data would settle it

One file per run with, for each shot: time, sequence type, commanded phase, outcome or raw signal; plus the raw sensor traces on the same clock. As a guide:†

| Aim | Minimum |
|---|---|
| Radiation, 0.10 jump in probability | 1,100 tagged events with the shots around them |
| Fast noise of 0.1 rad seen by a perfect sensor | 9,000 independent shots; 30,000 if it sees 30 % |
| Rule out effects above 0.001 bit | 51,000 independent shots in 23 or more independent blocks |

† 90 % power, one-sided α = 0.01/6; saved in [results/phase4/design](results/phase4/design/metrics.json).

The Livermore record reports more than 1,000 shots after two-detector events. That may be **just enough for a large effect** and too little for a small one.

## 4. Collaboration and experiment

- Groups with suitable equipment were identified and requests for data prepared. These are kept privately and are not part of this repository. **None has been sent.**
- [EXPERIMENTAL_PROPOSAL.md](EXPERIMENTAL_PROPOSAL.md): protocol, sensors, timing, power, controls and rules for replication.

Main design result: a sensor helps only against noise that the qubit cannot reveal itself in time.

![When a sensor helps](results/phase4/figures/p4_fig2_design.png)

## 5. Publication

[MANUSCRIPT_DRAFT.md](MANUSCRIPT_DRAFT.md) is a draft for a preprint about evaluation methods and negative results. **Our assessment:** suitable for a preprint or a workshop, not for a leading journal in its present form. It has no new physical data, two devices at most per result, and no expert co-author. Before posting it, a person must check the references and take responsibility as author. An AI system cannot be an author.

## 6. Next steps, in order

1. Ask groups that own suitable data whether they can share it.
2. Ask one human expert to read the audit.
3. If data arrive: register the analysis at OSF **before** opening the outcomes, then run it once.
4. If nothing arrives within two months, publish the summary as a negative result and close the project.

## Reproduce

```bash
uv sync --extra decoders
```

```bash
uv run butterfly phase4 fetch
```

```bash
uv run --extra decoders butterfly phase4 all
```

Takes about 15 minutes on four cores and needs the Phase 3 data.
