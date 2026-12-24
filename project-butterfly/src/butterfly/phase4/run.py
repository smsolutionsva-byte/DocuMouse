"""Phase 4 runner: results/phase4/<part>/{run,metrics}.json."""
from __future__ import annotations

import yaml

from ..datasets.registry import REGISTRY
from ..runinfo import ROOT, run
from . import audit, design

RAMSEY, ATOMS, GOOGLE = "npl_ramsey2026", "jarlaud2024", "google_qec2022"
PARTS = {"rotating_frame": (audit.rotating_frame, None), "axis_evidence": (audit.axis_evidence, None), "interleaving": (audit.interleaving, RAMSEY),
         "concurrency": (audit.concurrency, RAMSEY), "entropy_claim": (audit.entropy_claim, RAMSEY), "strong_baseline": (audit.strong_baseline, RAMSEY),
         "decoder_baseline": (audit.decoder_baseline, GOOGLE), "bell_example": (audit.bell_example, "bell_munich2017"), "design": (design.table, None)}
BELL = {"doi": "10.5281/zenodo.22936123", "license": "CC-BY-4.0", "authentic": True,
        "md5": {"Bell_2016-04-15.zip": "53544819317d4dcfbe5c63e039a8aa38", "Bell_2016-06-14.zip": "030ce1a0c6c6cc7f1107e1cd608cce77"}}


def config():
    return yaml.safe_load((ROOT / "configs/phase4.yaml").read_text())


def main(parts):
    for p in list(PARTS) if parts == ["all"] else parts:
        f, d = PARTS[p]
        ds = {} if d is None else {d: BELL if d.startswith("bell") else {k: REGISTRY[d].get(k) for k in ("doi", "license", "md5", "authentic")}}
        with run(f"phase4/{p}", config(), ds, "audit of earlier results on data already seen" if f.__module__ == audit.__name__ else "design calculation; simulations are synthetic") as r:
            r.metrics.update(f(config()))
        print(p, "done", flush=True)


def fetch(log=print):
    """The only new data set: 0.8 MB of public Bell-test events. The other parts reuse Phase 3 data (`butterfly phase3 fetch`)."""
    import urllib.request

    from ..runinfo import data_dir, file_md5
    d = data_dir() / "raw/bell_munich2017"
    d.mkdir(parents=True, exist_ok=True)
    for f, m in BELL["md5"].items():
        if not (d / f).exists():
            urllib.request.urlretrieve(f"https://zenodo.org/api/records/22936124/files/{f}/content", d / f)
        if file_md5(d / f) != m:
            raise OSError(f"checksum mismatch: {f}")
        log(f"{f} ok")
