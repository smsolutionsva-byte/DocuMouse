"""Dataset registry. `authentic` means recorded from physical hardware by the cited authors."""
REGISTRY = {
    "epfl_kono2024": {
        "title": "Data for 'Mechanically induced correlated errors on superconducting qubits with relaxation "
                 "times exceeding 0.4 milliseconds'",
        "doi": "10.5281/zenodo.11034817", "paper_doi": "10.1038/s41467-024-48230-3", "license": "CC-BY-4.0",
        "authentic": True, "file": "Zenodo.zip", "bytes": 3112174133,
        "md5": "24f16c6f981e069d1b915ffb11342dbd",
        "url": "https://zenodo.org/api/records/11034817/files/Zenodo.zip/content",
        "download": "HTTP range requests for the needed zip members only (about 0.45 GB of 3.1 GB); each member is "
                    "checked against the CRC-32 in the archive's central directory",
        "units": "IQ quadratures normalised by the G-state sigma; accelerometer in volts (x5 = m/s^2); time in s",
        "timestamp_resolution": "readout every 1 ms (2.5 us pulses); accelerometer 5 us (run 751) or 100 us (Fig. 2); "
                                "both start from a common hardware trigger",
        "environmental_variables": ["top-plate acceleration (raw: 10 of 3100 sequences in run 751, plus single "
                                    "traces 480, 483, 562, 567)",
                                    "vibration alignment shift for all 3100 sequences of run 751 (1 ms grid)",
                                    "pulse tube on/off", "electromagnet shock trigger (Fig. 6, S9)"],
        "missing": ["raw vibration for sequences 11-3100", "wall-clock timestamps of sequences", "temperature",
                    "pressure", "humidity", "magnetic field", "radiation", "line voltage"],
        "preprocessing": "authors rotated IQ data by PCA, divided by the G-state sigma, and shifted each sequence by "
                         "the lag maximising cross-correlation with the first vibration trace",
    },
    "ibm_qrng_root2023": {
        "title": "QRNG Trial Sequences", "doi": "10.5281/zenodo.10542216", "paper_doi": "arXiv:2401.12250",
        "license": "CC-BY-4.0", "authentic": True, "file": "S_2023_trials.zip", "bytes": 32903717,
        "md5": "c76329c507922b97b3ce0a9b67162610",
        "url": "https://zenodo.org/api/records/10542216/files/S_2023_trials.zip/content",
        "download": "full file, MD5 checked", "units": "ASCII bits, 8192 per file",
        "timestamp_resolution": "none", "environmental_variables": [],
        "missing": ["all telemetry", "timestamps", "documentation of whether file and bit order follow execution order"],
        "preprocessing": "undocumented",
        "note": "Cannot test the environmental hypothesis; used only for history-based predictability (A1b). The "
                "archive also holds software PRNG sequences, used as controls and labelled synthetic.",
    },
    "nist_beacon": {
        "title": "NIST Randomness Beacon 2.0", "doi": None, "license": "US Government work", "authentic": True,
        "url": "https://beacon.nist.gov/beacon/2.0/", "used": False, "environmental_variables": [],
        "note": "Hashed output without synchronised telemetry: cannot test Hypothesis A. Not used.",
    },
    "google_mcewen2021": {
        "title": "Datasets for 'Resolving catastrophic error bursts from cosmic rays...'",
        "doi": "10.6084/m9.figshare.16673851.v1", "license": "not stated on record", "authentic": True, "used": False,
        "bytes": 940205274, "environmental_variables": [],
        "note": "No synchronised telemetry and no licence stated on the record; not used.",
    },
    "daqec_ibm": {
        "title": "DAQEC-Benchmark", "doi": "10.5281/zenodo.17881116", "license": "CC-BY-4.0", "authentic": "claimed",
        "used": False, "environmental_variables": [],
        "note": "Session-level calibration metadata; candidate for future held-out-device work. Not audited, not used.",
    },
    "syracuse_gamma2025": {
        "title": "Quasiparticle poisoning of superconducting qubits with active gamma irradiation",
        "doi": "10.5281/zenodo.16568030", "license": "CC-BY-4.0", "authentic": True, "used": False,
        "environmental_variables": ["gamma source condition (not a time series)"],
        "note": "Processed figure data only; candidate for future work. Not used.",
    },
}
