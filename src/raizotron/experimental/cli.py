"""``raizotron-experimental``: E02 post-processing of frozen CP108 masks (35.5 cm). NOT canonical."""

import argparse
import csv
import io
import json
import sys
import zipfile
from pathlib import Path

from .. import __version__
from . import EXPERIMENTAL_STATUS
from .e02 import NOMINAL_WIDTH_CM, aggregate, band_rows, camera_metrics, load_e02_mask

VARIANTS = {"all8": "step44d_all8_reconstruction", "bridge": "paso33_bridge_exclusion"}


def _mask_bytes(source, camera):
    rel = f"CP108/results/{camera}/E02_MASK.png"
    source = Path(source)
    if source.suffix == ".zip":
        with zipfile.ZipFile(source) as z:
            return z.read(rel)
    return (source / rel).read_bytes()


def main(argv=None):
    ap = argparse.ArgumentParser(prog="raizotron-experimental",
                                 description=f"EXPERIMENTAL E02 post-processing ({EXPERIMENTAL_STATUS}) v{__version__}")
    ap.add_argument("--masks", type=Path, required=True,
                    help="V20_B03_CLAUDE_AUDIT_PART2_MASKS.zip or a directory containing CP108/results/<camera>/E02_MASK.png")
    ap.add_argument("--table", type=Path, required=True, help="CP108 TEN_CAMERAS.csv (scale, shape, SHA-256)")
    ap.add_argument("--variant", choices=sorted(VARIANTS), default=None, help="Centerline RC2 variant; omit for metrics only")
    ap.add_argument("--out", type=Path, required=True, help="New output directory")
    args = ap.parse_args(argv)
    if args.out.exists():
        print(f"ERROR: refusing to overwrite {args.out}", file=sys.stderr)
        return 2
    with args.table.open(newline="") as handle:
        rows = list(csv.DictReader(handle))
    metrics, bands = [], []
    for r in rows:
        mask, digest = load_e02_mask(_mask_bytes(args.masks, r["camera"]), r["mask_sha256"],
                                     int(r["rows"]), int(r["columns"]), int(r["positive_pixels"]))
        scale = float(r["scale_px_cm"])
        metrics.append(camera_metrics(r["camera"], mask, scale))
        if args.variant:
            bands += band_rows(r["camera"], mask, scale, digest, VARIANTS[args.variant])
    args.out.mkdir(parents=True)
    import pandas as pd
    pd.DataFrame(metrics).to_csv(args.out / "E02_METRICS_35p5.csv", index=False)
    summary = {"status": EXPERIMENTAL_STATUS, "nominal_width_cm": NOMINAL_WIDTH_CM, "cameras": len(rows),
               "variant": VARIANTS.get(args.variant)}
    if args.variant:
        df, totals, pairs = aggregate(bands)
        df.to_csv(args.out / "E02_RC2_BANDAS_35p5.csv", index=False)
        totals.to_csv(args.out / "E02_RC2_CAMARAS_35p5.csv", index=False)
        pairs.to_csv(args.out / "E02_RC2_PARES_35p5.csv")
        summary.update(mean_T1_m=float(pairs.T1.mean()), mean_T2_m=float(pairs.T2.mean()),
                       delta_mean_m=float(pairs.delta_T2_T1_m.mean()),
                       pairs_negative=int((pairs.delta_T2_T1_m < 0).sum()))
    (args.out / "SUMMARY.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
