# Preregistration, Phase 7: how few shots?

Written before the runs below. The commit time is the evidence; corrections go to the end.

**Status of the data.** All are recordings made by others ([Zenodo 25009164](https://doi.org/10.5281/zenodo.25009164)). Nothing here is a new physical experiment.

- `ibm_phoenix`, run "revival", arm 0, and run "zz" on both chips: **development**. Every choice was made there.
- `ibm_fez`, run "revival", arm 0: Phase 6 used it with the old estimator and we know its result (2.35 ± 0.30 %). The new estimator and the choice of circuits have not been applied. A **retrospective test, not blind**. Which circuits are predicted to be best was computed from the readers' own calibration (their mean values) and the map of shifts, without
  looking at any correlation in arm 0: 54 µs X, 50 µs X, 34 µs Y, 30 µs X.
- Run "direct" on both chips (neighbour prepared in 0 or 1): **never opened**. Its authors' plan was read, not its results.

**Method frozen in this commit:** `src/butterfly/phase7/{theory,chip,known,sequential}.py`.

## Tests

- **D1, fewer shots on real hidden qubits.** On ibm_fez the four circuits named above (4,000 of 76,000 shots) give the average excitation of the never-read qubits.
  *Confirmed* if (standard error of Phase 6)² × 76,000 / [(new standard error)² × 4,000] ≥ 10, the estimate exceeds zero by 3 standard errors, it agrees with 2.35 % within 3 combined standard errors, and five scrambled copies average within 3 standard errors of zero. Prediction from calibration: about 20.
- **D2, does the theory predict real readers?** Run "direct", copy 0 chooses each reader's best circuit and predicts its strength x; copy 1 measures it. *Confirmed* if the median of measured / predicted lies between 0.67 and 1.5 on both chips.
- **D3, a hidden qubit with four readers.** Semi-synthetic, from run "direct" on ibm_phoenix: shots to find 1 % excitation (3 sigma, 90 % power) at one well-chosen wait, against Phase 6's estimator with all waits of the same run used equally. *Confirmed* if the median saving over 40 random groups is at least 5. This is a hard baseline, because
  all waits of that run (1 to 39 µs) are in the useful range.
- **D4, stopping early.** On ibm_fez with the four circuits, the anytime-valid test needs on average at least 1.3 times fewer shots than the best fixed number at equal power. *We expect this to fail or to be marginal*: on ibm_phoenix the saving was about 1.1.

## What counts as what

*Retrospective:* fewer shots taken from existing records. *Semi-synthetic:* measured response of single readers, combined on paper. *Projected:* anything that needs a circuit nobody has run (own axis per reader, entangled readers, repeated rounds). Only the first may be called a demonstrated saving.
Costs of calibration are reported separately and not hidden in the comparison.

---

# Corrections and results, added after the runs

- **Loader.** The files of run "direct" keep the list of triples in another place than run "zz". One line of `known.py` was changed after the freeze (`r["info"]` became `r.get("info", r)`). It was found from an error message, before any outcome was read. Nothing else in the four frozen files changed.
- **D2 and D3, how untouched?** The shots of run "direct" were new to us. On ibm_fez its 33 triples are the same qubits as in the development run "zz", so there it is a test on new shots, not on new qubits. On ibm_phoenix no triple is shared and 5 of 40 edges are.
- **D4, wrong number in the text.** "On ibm_phoenix the saving was about 1.1" came from an earlier version that clipped extreme shots and was not strictly valid. The committed version gives 1.36 on ibm_phoenix. The rule and the expectation for ibm_fez were not touched.

| Test | Rule | Result | |
|---|---|---|---|
| D1 | saving ≥ 10, > 3 SE above zero, agrees with Phase 6, scrambled at zero | 19.1; 5.9 SE; 1.4 SE apart; 0.1 SE | confirmed |
| D2 | median measured / predicted within 0.67 to 1.5 on both chips | 1.01 and 0.99 | confirmed |
| D3 | median saving ≥ 5 | 10.1 | confirmed |
| D4 | early stopping saves ≥ 1.3 | 1.21 | **failed**, as expected |
