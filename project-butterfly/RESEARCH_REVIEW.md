# Research review

Compiled 24 Dec 2026. Every arXiv entry was checked against the arXiv API and every DOI marked ✓ against Crossref or the publisher.
**Depth of reading:** [F] main text read; [P] relevant sections read; [A] abstract/metadata only. Claims are limited accordingly.

## 1. Environment → qubit errors

| Work | Established finding | Depth |
|---|---|---|
| Kono et al., *Nat. Commun.* **15**, 3950 (2024), [10.1038/s41467-024-48230-3](https://www.nature.com/articles/s41467-024-48230-3) ✓; data [zenodo 11034817](https://zenodo.org/records/11034817) | Pulse-tube vibration, recorded by an accelerometer triggered with the readout, drives phase-locked excitation (P_E 0.12 % off, 1.25 % on). Two-qubit MI 0.00278 bit unconditioned, smaller when time-resolved. Electromagnet shocks reproduce it. | F |
| Binney et al., [arXiv:2603.16494](https://arxiv.org/abs/2603.16494) (2026), DOI 10.1103/j235-47t6 | Separates radiation from pulse-tube bursts in time, space and frequency; gap engineering suppresses both. Accelerometer data were taken at room temperature **without** qubits; coincident operation is "left for future work". | P |
| Yelton et al., [arXiv:2503.09554](https://arxiv.org/abs/2503.09554) (2025) | Phonon-only poisoning; some packages are sensitive to pulse-tube impacts | A |
| Harrington et al., *Nat. Commun.* 2025, [10.1038/s41467-025-61385-x](https://doi.org/10.1038/s41467-025-61385-x) ✓ | Synchronous scintillators: cosmic rays cause 17 ± 1 % of correlated bursts, one per 10 min | A |
| Li et al., *Nat. Commun.* **16**, 4677 (2025), [arXiv:2402.04245](https://arxiv.org/abs/2402.04245) | Muon and gamma contributions separated with in-fridge muon detectors | A |
| McEwen et al., *Nat. Phys.* **18**, 107 (2022), [arXiv:2104.05219](https://arxiv.org/abs/2104.05219) | Time- and space-resolved error bursts across a processor | A |
| Vepsäläinen et al., *Nature* **584**, 551 (2020), [arXiv:2001.09190](https://arxiv.org/abs/2001.09190); Wilen et al., *Nature* **594**, 369 (2021), [arXiv:2012.06029](https://arxiv.org/abs/2012.06029) | Radiation limits coherence; charge noise and relaxation errors are correlated | A |
| Klimov et al., *PRL* **121**, 090502 (2018), [arXiv:1809.01043](https://arxiv.org/abs/1809.01043); Burnett et al., *npj QI* (2019), [arXiv:1901.04417](https://arxiv.org/abs/1901.04417); Zhu et al., *PRB* **113**, 094512 (2026), [arXiv:2409.09926](https://arxiv.org/abs/2409.09926) | T1 fluctuates through two-level defects and quasiparticles | A |
| Mariani et al., [arXiv:2512.10679](https://arxiv.org/abs/2512.10679); Brace et al., *JINST* **21** P04050 (2026), [arXiv:2601.08817](https://arxiv.org/abs/2601.08817) | Cryogenic muon tagger; commercial accelerometers working at mK temperatures | A |

## 2. Predictability of quantum randomness

- Truong et al., *IEEE TIFS* **14**, 403 (2019), [arXiv:1905.02342](https://arxiv.org/abs/1905.02342) [A]: ML finds correlations in an optical QRNG **when
  deterministic classical noise is prominent**; after filtering and extraction it does not. The predictable part is classical.
- Root & Becker, [arXiv:2401.12250](https://arxiv.org/abs/2401.12250) (2024) [A]: nine IBM machines, four QRNG circuits; most outputs fail statistical tests.
- Bierhorst et al., *Nature* **556**, 223 (2018), [NIST page](https://www.nist.gov/publications/experimentally-generated-random-numbers-certified-impossibility-superluminal-signaling) [A]: 1,024 bits certified by a loophole-free Bell test.
  Certification came from the physical protocol, not from output statistics.
- [NIST SP 800-90B](https://csrc.nist.gov/pubs/sp/800/90/b/final) (Jan 2018; errata noted May 2025) [P]: entropy-source validation. Its estimators
  give estimates under assumptions, not proofs.

## 3. Correlated noise and information recovery

- Memory can raise capacity at a fixed error rate: Gilbert, *BSTJ* 1960, [10.1002/j.1538-7305.1960.tb03959.x](https://doi.org/10.1002/j.1538-7305.1960.tb03959.x) ✓; Elliott, *BSTJ* 1963,
  [10.1002/j.1538-7305.1963.tb00955.x](https://doi.org/10.1002/j.1538-7305.1963.tb00955.x) ✓; quantum versions: Kretschmann & Werner, [quant-ph/0502106](https://arxiv.org/abs/quant-ph/0502106); Caruso et al., *RMP* **86**, 1203 (2014), [arXiv:1207.5435](https://arxiv.org/abs/1207.5435) [A].
- Kam et al., *Quantum Sci. Technol.* **10**, 035060 (2025), [arXiv:2410.23779](https://arxiv.org/abs/2410.23779) [A]: at fixed marginal rates some temporal structures ("streaky") badly hurt surface codes; others do not.
- Decoders that track noise: DGR, [arXiv:2311.16214](https://arxiv.org/abs/2311.16214); Bhardwaj et al., [arXiv:2511.09491](https://arxiv.org/abs/2511.09491); Nayak et al., [arXiv:2603.18231](https://arxiv.org/abs/2603.18231) (hidden
  quasiparticle density); Morales-Hashemi et al., [arXiv:2610.03545](https://arxiv.org/abs/2610.03545); Hoyt et al., [arXiv:2609.29018](https://arxiv.org/abs/2609.29018) [A]. **This is a crowded area.**
- Eickbusch et al., [arXiv:2611.21578](https://arxiv.org/abs/2611.21578) (2026) [A]: temporally correlated errors from leakage heating on hardware.
- Bennett et al., *PRA* **54**, 3824 (1996), [10.1103/PhysRevA.54.3824](https://doi.org/10.1103/PhysRevA.54.3824) ✓ [A]: entanglement and error correction.

## 4. Mathematics used

- **Skill** = 1 − LL(model)/LL(constant); log-loss difference in bits per shot lower-bounds the conditional information the better model uses.
- **Additive binary noise** Y = X ⊕ E with uniform X: I(Xⁿ;Yⁿ) = n − H(Eⁿ). At fixed marginal p, H(Eⁿ) ≤ n·h(p) with equality only for iid, so
  *correlation can only add recoverable information*, given a suitable code and decoder.
- **iid flips:** capacity 1 − h(p), symmetric about ½: 99 % flips carry as much as 1 %.
- **Dephasing/bit flip:** coherent information 1 − h(p). **Complete depolarisation:** output independent of input.
- **Shared-rate mixing:** two qubits independent given phase φ still have I(Q0;Q1) > 0; I(Q0;Q1|φ) = 0 separates common cause from extra coupling.
- **Pauli twirl** of relaxation + heating depends only on Γ↑+Γ↓: p_x = p_y = γ/4, p_z = ½ − γ/4 − ½√(1−γ).

## 5. Existing software

[Stim](https://github.com/quantumlib/Stim) ([arXiv:2103.02202](https://arxiv.org/abs/2103.02202)): stabilizer + Pauli noise. [PyMatching](https://github.com/oscarhiggott/PyMatching) ([arXiv:2303.15933](https://arxiv.org/abs/2303.15933)): matching decoder.
[Qiskit Aer](https://github.com/Qiskit/qiskit-aer): general channels.

| Noise | Aer | Stim | Here |
|---|---|---|---|
| Bit/phase flip, Pauli, depolarising | native | native | both |
| Amplitude/phase damping, thermal | native | no | Aer; Stim uses the Pauli-twirl **approximation** |
| Coherent over-rotation | native | no | Aer |
| Readout error | native | as pre-measurement flip | both |
| Temporal, periodic, bursty, drifting | not native | spatial correlation only (`CORRELATED_ERROR`) | custom generators; Stim circuits rebuilt per rate |
| Several sources at once | yes | yes | bridge experiment (idle + gate + readout) |

## 6. Gaps found, stated cautiously

Our searches (arXiv, Zenodo, Figshare, web; not exhaustive) did **not** find:
1. An out-of-sample, log-loss comparison of vibration telemetry against *qubit history alone*. Kono et al. report phase-averaged probabilities.
2. A measure of how much of the two-qubit correlation is explained by the shared phase-dependent rate, with a permutation null.
3. A decoder study driven by *measured* pulse-tube-resolved transition rates.

Absence from a search is not proof of novelty.

**Would count as a contribution:** a preregistered answer, positive or negative, to 1–3 on real data, with controls and open code.
**Would not:** showing that vibration modulates qubits (known); that 99 % flips can be inverted (textbook); that correlated noise differs from iid at equal
rate (known since 1960); that noise-aware decoders help (known); or any claim that quantum randomness is predictable from simulations.

## 7. Datasets
See `src/butterfly/datasets/registry.py` (`butterfly data list`). Only the EPFL set was found to have public synchronised telemetry. Harrington et al.
and Li et al. used synchronous muon detectors; we found no public raw release in our search.
IBM Quantum hardware was not used: it needs an account and credentials.

**Checks on 24 Dec 2026.** Volume and article number of Kono et al. (15, 3950) were read from the publisher page; Bierhorst et al. (556, 223-226) from Crossref.
