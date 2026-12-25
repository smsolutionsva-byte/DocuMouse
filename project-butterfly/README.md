# Project Butterfly

**Do sensors in the lab predict quantum hardware errors better than the qubits' own history? And does information survive extreme noise?**

This is a preregistered, open study that tries to disprove both ideas. It uses real, hardware-synchronised vibration and qubit
data from EPFL, plus labelled simulations.

![Effects of every primary test, secondary test and control](results/figures/fig3_effects.png)

## Short answer

| Question | Verdict | Evidence |
|---|---|---|
| Does vibration telemetry predict excitation errors? | **Yes, as already published** | Removes about 24 % of the log loss; confirmed on held-out sequences |
| Does it add to qubit history? | **Not meaningfully** | 0.13 % of the baseline for the next shot, against a preset threshold of 1 %. Joint events: not significant, and a fake random sensor scored almost as well |
| When is telemetry useful? | **In roughly the first second** | Before the qubits have revealed the pulse-tube phase |
| Can quantum randomness be predicted? | **No evidence, and not testable here** | The qubits were idle; no superposition was measured |
| Does heavily corrupted data stay recoverable? | **Yes, exactly as channel theory says** | No bound was beaten in any simulation |

One preregistered control (NC3) **failed**. Its design was at fault; the diagnosis is in the
[report](REPORT.md#controls). Read [REPORT.md](REPORT.md) for the full results and [LIMITATIONS.md](LIMITATIONS.md) before citing anything.

## Phase 2

A second preregistered study tested real superposition measurements in an atom interferometer. Motion sensors predicted outcome *probabilities* well beyond history,
100 ms ahead, but the model failed on a session three months later, and single-atom results stayed almost fully random. Read [REPORT_PHASE2.md](REPORT_PHASE2.md),
its [preregistration](PREREGISTRATION_PHASE2.md) and the [laboratory specification](LAB_SPECIFICATION.md).

## Phase 3

A third preregistered study explained Phase 2's unexplained factor 1.99 (a second gyroscope axis had been left out), tested predictors that adapt while a qubit drifts, compared adaptive decoders with
published ones, and audited the earlier statistics. Adaptation gave modest, real gains; no individual quantum outcome became predictable. Read [REPORT_PHASE3.md](REPORT_PHASE3.md) and its
[preregistration](PREREGISTRATION_PHASE3.md).

## Phase 4

An audit in the role of an outside reviewer withdrew one earlier statement ("at least 0.84 bit remains") and lowered one gain from 2.6 % to 1.4 %. A wide search found no public data that could test the original hypothesis, so no
further experiments on existing data were run. The phase ends with a laboratory protocol. Start with [REPORT_PHASE4.md](REPORT_PHASE4.md),
the [audit](INDEPENDENT_AUDIT.md) or the [research summary](RESEARCH_SUMMARY.md).

## Phase 5

Instead of looking for a sensor, this phase asked what trace any sensor's target would leave in the outcomes. It found that slow sensors could add at most about 1.5 % on this chip, and it found strong signs of an unmeasured qubit: the size of
its influence on two recorded neighbours matches IBM's published couplings on data held back for the test. The direction of that influence does not match, and this is unresolved. Read [REPORT_PHASE5.md](REPORT_PHASE5.md), the [preregistration](PREREGISTRATION_PHASE5.md) and the [experiment ledger](EXPERIMENT_LEDGER.md).

## Phase 6

An attempt to break the Phase 5 result. The method passed on two other IBM chips where the hidden qubits' states were known, including the direction of the shifts on a chip kept sealed until the rule was public. The claim about the original chip got weaker: a short-lived object that is never reset explains it equally
well, and the direction is still wrong. Read [REPORT_PHASE6.md](REPORT_PHASE6.md), its [preregistration](PREREGISTRATION_PHASE6.md) and the [ledger](EXPERIMENT_LEDGER.md), E18 to E29.

## Phase 7

How few measurements reveal a hidden qubit? 19 times fewer than in Phase 6 for a chip average, on real recordings and with the rule fixed beforehand. Larger savings are projections that need new experiments, and reading the qubit directly remains cheaper. Read [REPORT_PHASE7.md](REPORT_PHASE7.md), its
[preregistration](PREREGISTRATION_PHASE7.md) and the [ledger](EXPERIMENT_LEDGER.md), E30 to E41.

## Phase 8

What did our estimator really measure? Mostly not what we intended. On ibm_phoenix the "excitation" of unread qubits was a loss of phase that neighbouring readers share. Three of four preregistered tests passed, one failed. Read
[REPORT_PHASE8.md](REPORT_PHASE8.md), its [preregistration](PREREGISTRATION_PHASE8.md) and the [ledger](EXPERIMENT_LEDGER.md), E42 to E52.

## Install

You need Python 3.11-3.13, [uv](https://docs.astral.sh/uv/), about 1.5 GB of disk and no GPU. The same commands work in PowerShell.

```bash
uv sync --extra aer
```

Leave out `--extra aer` if Qiskit Aer will not install. Only the `b3` part needs it.

## Try it without downloading data

```bash
uv run butterfly check
```

```bash
uv run butterfly environmental --profile smoke --synthetic null
```

```bash
uv run butterfly corruption --profile smoke
```

The second command runs the whole pipeline on a synthetic world with no environmental effect. It should report `do not reject H0`.

## Reproduce the study

Download only the needed parts of the public archives (about 420 MB; resumable, checksummed):

```bash
uv run butterfly data fetch
```

```bash
uv run butterfly data verify
```

```bash
uv run butterfly data ingest
```

Then run the experiments and rebuild every figure and table:

```bash
uv run butterfly reproduce
```

```bash
uv run butterfly environmental
```

```bash
uv run butterfly corruption
```

```bash
uv run butterfly qrng
```

```bash
uv run butterfly report
```

`--part` runs one piece at a time, for example `butterfly environmental --part light`. If a run stops, repeat only the parts that are missing.

| Profile | For | Measured here (4 cores) |
|---|---|---|
| `smoke` | Old laptop, first test | About 10 s for `environmental --part main` on 300 real sequences |
| `standard` | The results in the report | About 5 min for `environmental --part main`, 4-5 min for each of the four refitted controls, 2-3 min for everything else |
| `extended` | Bigger models and simulations | Not run |

**Short on memory?** `standard` peaks at about 3.8 GB for the model fits. On an 8 GB laptop, close other programs and run `--part` one at a time.
Set `BUTTERFLY_DATA` to keep the data on another drive.

## Layout

```
PREREGISTRATION.md   frozen protocol (commit 64ffa1a) and the deviations log
RESEARCH_REVIEW.md   literature, mathematics, gaps, what would and would not be new
REPORT.md            results, claims and evidence
LIMITATIONS.md       what this cannot show
FUTURE_EXPERIMENTS.md  recommendations for physical labs
configs/             seeds, thresholds, profiles, data checksums
src/butterfly/
  datasets/          registry, download, checksums, EPFL and IBM readers
  telemetry/         pulse-tube phase, causal alignment, qubit-only phase tracker
  noise/ quantum/    noise processes, channels, Aer and Stim
  predictors/        causal features and models
  experiments/       reproduction, Experiment A, controls, Experiment B
  statistics/ evaluation/ reporting/
results/             metrics, provenance, figures, TABLES.md
tests/
```

Runs are seeded. With the same number of threads they repeat exactly; changing `OMP_NUM_THREADS` moved some logistic-regression scores in the fourth decimal.

Each run writes `run.json` (git commit, settings, seeds, dataset checksum, package versions, hardware, run time, peak memory, warnings,
failures) and `metrics.json`. Ground truth such as error masks and hidden states stays in the generators and never reaches a predictor.

## Tests

```bash
uv run pytest
```

They cover causality of every feature, known answers (99 % flips recovered by inversion, 0 bits at 50 %), channel theory, determinism, and null worlds.

## Data and credit

- Kono et al., *Nat. Commun.* **15**, 3950 (2024), [paper](https://www.nature.com/articles/s41467-024-48230-3), [data](https://doi.org/10.5281/zenodo.11034817) (CC BY 4.0).
- Root & Becker, [arXiv:2401.12250](https://arxiv.org/abs/2401.12250), IBM random bit files.

Run `uv run butterfly data list` for sources, licences, units and missing fields. The data are not redistributed here. Code: MIT, as in the parent repository.
