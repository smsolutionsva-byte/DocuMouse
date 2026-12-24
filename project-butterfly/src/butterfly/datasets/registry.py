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
    "jarlaud2024": {
        "title": "Atom interferometry at arbitrary orientations and rotation rates (raw data)",
        "doi": "10.5281/zenodo.11543715", "paper_doi": "10.1038/s41467-024-50804-0", "license": "CC-BY-4.0",
        "authentic": True, "phase": 2, "file": "Raw_Data.zip", "bytes": 875547718, "md5": "103d382e42a6f600fd0768c2a3286c40",
        "url": "https://zenodo.org/api/records/11543715/files/Raw%20Data.zip/content",
        "download": "full file, MD5 checked, resumable",
        "units": "fraction of atoms in F=2 (0-1); gyroscope mrad/s; accelerometers m/s^2; laser phase rad",
        "timestamp_resolution": "stream 2.5 kHz (gyroscope updated at 1 kHz); shots matched to the stream by a shared counter; "
                                "median stream rate implied by logged times is 1-2 % below nominal, i.e. some samples are missing",
        "environmental_variables": ["rotation rate about x", "acceleration along y and z"],
        "missing": ["single-atom outcomes", "atom number per shot in the ratio tables", "magnetic field", "temperature",
                    "laser power", "gyroscope y axis in the stream", "stream for the 2022-09-02 runs"],
        "preprocessing": "the apparatus already subtracts accelerometer-measured vibration from the laser phase in real time",
    },
    "cooke2020": {
        "title": "First evaluation of an absolute quantum gravimeter (AQG#B01) for future field experiments (data)",
        "doi": "10.5281/zenodo.4279110", "paper_doi": "10.5194/gi-10-65-2021", "license": "CC-BY-4.0", "authentic": True, "phase": 2,
        "files": {"AQGB_data.zip": None, "AQG-B01_garage.zip": None, "Important_note.txt": None},
        "md5": "see configs/checksums_phase2.json", "url": "https://zenodo.org/api/records/4279110",
        "download": "full files, MD5 taken from the Zenodo record", "units": "gravity nm/s^2; temperature C; pressure hPa; tilt mrad",
        "timestamp_resolution": "10-minute averages used here (0.54 s raw rows exist)",
        "environmental_variables": ["pressure", "room, sensor-head, chamber, laser and tiltmeter temperature", "tilt", "laser polarisation monitors"],
        "missing": ["single-atom outcomes", "fringe populations", "vibration record", "humidity", "magnetic field"],
        "preprocessing": "gravity already corrected by the instrument for tide, ocean loading, pressure, tilt and vibration; "
                         "the authors warn of a sign error in the ocean-loading correction of some files",
    },
    "templier2022": {
        "title": "Hybrid quantum accelerometer triad (figure data)", "doi": "10.5281/zenodo.7043392", "license": "CC-BY-4.0",
        "authentic": True, "used": False, "phase": 2, "environmental_variables": ["processed tilt/acceleration summaries"],
        "note": "Processed per-run summaries, no per-shot telemetry. Not used.",
    },
    "bidel2022": {
        "title": "Airborne absolute gravimetry with a quantum sensor", "doi": "10.5281/zenodo.7245500", "license": "CC-BY-4.0",
        "authentic": True, "used": False, "phase": 2, "environmental_variables": ["aircraft acceleration (figure data)"],
        "note": "Filtered figure data (gravity on a grid); individual interferometer outcomes are not included. Not used.",
    },
    "age110_2021": {
        "title": "Interference fringes of the Age-110 absolute gravimeter with vibration data", "doi": "10.5281/zenodo.4785127",
        "license": "CC-BY-4.0", "authentic": True, "used": False, "phase": 2, "environmental_variables": ["vibration"],
        "note": "Seven digitised fringe records of about 280 MB with no per-shot populations: consistent with a classical "
                "free-fall optical gravimeter, and nothing in the record says atoms are used. Not evidence about superposition. Not used.",
    },
    "aion2026": {
        "title": "AION prototype differential atom interferometer", "doi": "10.5281/zenodo.19592552", "license": "CC-BY-4.0",
        "authentic": True, "used": False, "phase": 2, "environmental_variables": [],
        "note": "Laser noise is injected on purpose; no environmental sensor stream was found in the analysis archive. Not used.",
    },
    "peng2026": {
        "title": "Diffraction effects in a light-pulse atom interferometer", "doi": "10.5281/zenodo.25085587", "license": "CC-BY-4.0",
        "authentic": True, "used": False, "phase": 2, "environmental_variables": [], "note": "Fringe tables without telemetry. Not used.",
    },
    "npl_ramsey2026": {
        "title": "Fast-tracking and disentangling of qubit noise fluctuations ... dataset", "doi": "10.5281/zenodo.24310750",
        "paper_doi": "arXiv:2505.23622", "license": "CC-BY-4.0", "authentic": True, "phase": 3,
        "files": {"raw_measurements.h5": 97206105, "metadata.json": 1293, "README.md": 3863}, "md5": "see configs/checksums_phase3.json",
        "url": "https://zenodo.org/api/records/24310750", "download": "full files, MD5 checked",
        "units": "single outcomes 0/1; idle time us; start and end of each experiment as UTC seconds",
        "timestamp_resolution": "experiment (about 188 s); shots are ordered, about 95 us apart on average",
        "environmental_variables": [], "missing": ["all environmental telemetry", "time of each shot"], "preprocessing": "none stated",
    },
    "google_qec2022": {
        "title": "Data for 'Suppressing quantum errors by scaling a surface code logical qubit'", "doi": "10.5281/zenodo.6804040",
        "paper_doi": "10.1038/s41586-022-05434-1", "license": "CC-BY-4.0", "authentic": True, "phase": 3,
        "files": {"google_qec3v5_experiment_data.zip": 315490804}, "md5": "see configs/checksums_phase3.json",
        "url": "https://zenodo.org/api/records/6804040", "download": "full file, MD5 checked", "units": "single outcomes 0/1",
        "timestamp_resolution": "none; shots are indexed", "environmental_variables": [], "missing": ["telemetry", "timestamps"],
        "preprocessing": "detection events and predictions of four decoders supplied by the authors",
    },
    "ibm_repcode2026": {
        "title": "Calibration-Conditioned FiLM Decoders ... IBM repetition-code experiments, datasets", "doi": "10.5281/zenodo.20768087",
        "paper_doi": None, "license": "CC-BY-4.0", "authentic": True, "phase": 3,
        "files": {"ibm_fez.tar.gz": 9021652, "ibm_kingston.tar.gz": 71399630, "ibm_pittsburgh.tar.gz": 65285202, "README.md": 4399},
        "md5": "see configs/checksums_phase3.json", "url": "https://zenodo.org/api/records/20768087", "download": "full files, MD5 checked",
        "units": "single outcomes 0/1; T1, T2 in us; error rates as probabilities",
        "timestamp_resolution": "calibration time per snapshot; shots are ordered, without times",
        "environmental_variables": ["device calibration captured at submission: T1, T2, gate and readout errors per qubit"],
        "missing": ["physical environment (temperature, vibration, field, radiation)", "time of each job", "index.csv named in the README"],
        "preprocessing": "none stated; job identifiers removed by the authors",
    },
}
