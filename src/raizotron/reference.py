"""Read-only access to authorized historical reference tables; use RAIZOTRON_DATA_DIR."""

import csv
import os
from pathlib import Path


def data_dir():
    env = os.environ.get("RAIZOTRON_DATA_DIR")
    if env:
        return Path(env)
    raise FileNotFoundError("Archived reference tables are not distributed; set RAIZOTRON_DATA_DIR to authorized evidence.")


def rc2_chambers():
    with (data_dir() / "G3_RC2_10_CHAMBERS_VERIFIED.csv").open(newline="") as handle:
        return {row["case_id"]: row for row in csv.DictReader(handle)}


def rc2_bands():
    out = {}
    with (data_dir() / "G3_RC2_80_BANDS_VERIFIED.csv").open(newline="") as handle:
        for row in csv.DictReader(handle):
            out.setdefault(row["case_id"], []).append(row)
    return {k: sorted(v, key=lambda r: r["band"]) for k, v in out.items()}


def audit_reference(case):
    """Historical RC2 PASS flags for one chamber; no image is reprocessed."""
    rows = rc2_chambers()
    if case not in rows:
        raise KeyError(f"Unknown case {case!r}")
    checks = {k: v == "True" for k, v in rows[case].items() if k.startswith("PASS_")}
    if not checks or not all(checks.values()):
        raise RuntimeError("FROZEN REFERENCE FAILED")
    return {"case": case, "status": "FROZEN_REFERENCE_PASS", "checks": checks}
