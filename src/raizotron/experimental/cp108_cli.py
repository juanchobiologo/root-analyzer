"""EXPERIMENTAL CP131 configuration (35.5 cm geometry, RF CP108 policy, E02). NOT canonical.

    python -m raizotron.experimental.cp108_cli geometry --raw repeticion_01.png --reference R01_CONTROL_RECTIFIED.png --camera R01_T1 --out R01_T1_RGB_35p5.png
    python -m raizotron.experimental.cp108_cli rf --rgb R01_T1_RGB_35p5.png --camera R01_T1 --model <rf.joblib> --out-dir R01_T1/
    python -m raizotron.experimental.cp108_cli e02 --rgb R01_T1_RGB_35p5.png --rf-mask R01_T1/RF_MASK.png --camera R01_T1 --e01 E01.zip [--cp059 CP059.zip] --out-dir R01_T1/
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from . import EXPERIMENTAL_STATUS
from .e02_models import THRESHOLDS

SCALES = {"R01": 44.17619047619047, "R02": 43.394047619047605, "R03": 44.2845238095238,
          "R04": 45.22857142857142, "R05": 42.35595238095238}  # CP108 TEN_CAMERAS.csv (R05: ...238)


def _new(path):
    if Path(path).exists():
        raise FileExistsError(f"Refusing to overwrite {path}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="cp108_cli", description=f"{EXPERIMENTAL_STATUS}: 35.5 cm geometry, RF (CP108) and E02")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("geometry"); g.add_argument("--raw", required=True); g.add_argument("--reference", required=True)
    g.add_argument("--camera", required=True, help="R01_T1 .. R03_T2"); g.add_argument("--out", required=True)
    r = sub.add_parser("rf"); r.add_argument("--rgb", required=True); r.add_argument("--camera", required=True)
    r.add_argument("--model", required=True); r.add_argument("--out-dir", required=True)
    e = sub.add_parser("e02"); e.add_argument("--rgb", required=True); e.add_argument("--rf-mask", required=True)
    e.add_argument("--camera", required=True); e.add_argument("--e01", required=True); e.add_argument("--cp059", default=None)
    e.add_argument("--n-jobs", type=int, default=1); e.add_argument("--out-dir", required=True)
    a = ap.parse_args(argv)
    pair, treatment = a.camera[:3], a.camera[-2:]
    if pair not in THRESHOLDS or treatment not in ("T1", "T2"):
        raise SystemExit("camera must look like R01_T1")
    import cv2
    from ..integrity import sha256_file

    if a.cmd == "geometry":
        from .geometry_35p5 import camera_geometry
        _new(a.out)
        raw = cv2.imread(a.raw, cv2.IMREAD_COLOR)
        ref = np.asarray(Image.open(a.reference).convert("RGB"))
        roi, rgb, audit = camera_geometry(pair, treatment, raw, ref)
        Image.fromarray(rgb).save(a.out)
        print(json.dumps({"camera": a.camera, "roi_xyxy": roi, "rgb_sha256": sha256_file(a.out), **audit}))
        return 0
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    rgb = np.asarray(Image.open(a.rgb).convert("RGB"))
    if a.cmd == "rf":
        from ..segmentation import load_verified_model
        from .e02_inference import rf_mask_from_probability, rf_probability_cp108
        for n in ("RF_PROBABILITY.png", "RF_MASK.png", "RF_MASK_FLOAT32.png"):
            _new(out / n)
        prob, alt = rf_probability_cp108(rgb, SCALES[pair], load_verified_model(a.model))
        mask = rf_mask_from_probability(prob, SCALES[pair])
        cv2.imwrite(str(out / "RF_PROBABILITY.png"), prob)
        Image.fromarray(mask.astype(np.uint8) * 255).save(out / "RF_MASK.png")
        Image.fromarray(alt.astype(np.uint8) * 255).save(out / "RF_MASK_FLOAT32.png")
        print(json.dumps({"camera": a.camera, "quantization_mask_flips_0_80": int((mask != alt).sum()),
                          **{n: sha256_file(out / n) for n in ("RF_PROBABILITY.png", "RF_MASK.png")}}))
        return 0
    from .e02_inference import e02_mask, e02_probability, threshold_margin
    from .e02_models import load_models, replay_archived_points
    for n in ("E02_PROB.npy", "E02_MASK.png"):
        _new(out / n)
    models = load_models(a.e01, n_jobs=a.n_jobs)
    checks = replay_archived_points(models, a.e01, a.cp059) if a.cp059 else None
    rf_mask = np.asarray(Image.open(a.rf_mask)) > 0
    p = e02_probability(rgb, rf_mask, pair, models)
    m = e02_mask(p, pair)
    np.save(out / "E02_PROB.npy", p, allow_pickle=False)
    Image.fromarray(m.astype(np.uint8) * 255).save(out / "E02_MASK.png")
    print(json.dumps({"camera": a.camera, "status": EXPERIMENTAL_STATUS, "threshold": THRESHOLDS[pair],
                      "positive_pixels": int(m.sum()), "occupancy_pct": float(m.mean() * 100),
                      "threshold_margin": threshold_margin(p, pair), "archived_point_checks": checks,
                      "E02_PROB.npy": sha256_file(out / "E02_PROB.npy"), "E02_MASK.png": sha256_file(out / "E02_MASK.png")}))
    return 0


def _entry():
    try:
        return main()
    except (FileExistsError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(_entry())
