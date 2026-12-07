"""Command-line interface of the canonical chain: ``raizotron <command>``."""

import argparse
import json
import sys
from pathlib import Path

from . import RELEASE_ID, __version__
from . import constants as C
from .integrity import IntegrityError, require_sha256


def _ppcm(args):
    if args.ppcm is not None:
        return args.ppcm
    if args.replicate:
        return C.PPCM_BY_REPLICATE[args.replicate]
    raise SystemExit("Provide --ppcm or --replicate (R01..R05)")


def _add_scale(p):
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--ppcm", type=float, help="Per-image vertical scale, px/cm, from the calibration archive")
    g.add_argument("--replicate", choices=sorted(C.PPCM_BY_REPLICATE), help="Use the archived R01-R05 scale")


def build_parser():
    ap = argparse.ArgumentParser(prog="raizotron", description=f"{RELEASE_ID} {__version__} (canonical RF V4.0B chain)")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="command", required=True)

    v = sub.add_parser("verify-model", help="Check the model SHA-256 without deserialising it")
    v.add_argument("--model", type=Path, required=True)

    s = sub.add_parser("segment", help="RF stage: rectified RGB -> probability_u16.png + binary_T050.png")
    s.add_argument("--rgb", type=Path, required=True); _add_scale(s)
    s.add_argument("--model", type=Path, required=True); s.add_argument("--out", type=Path, required=True)

    f = sub.add_parser("final-mask", help="STEP36 rule: probability_u16.png -> canonical_T050_FINAL.png")
    f.add_argument("--probability", type=Path, required=True); _add_scale(f)
    f.add_argument("--out", type=Path, required=True, help="New PNG path")

    p = sub.add_parser("phenotype", help="RC3 digital metrics (+ optional Centerline) from a final mask")
    p.add_argument("--mask", type=Path, required=True); _add_scale(p)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--centerline", choices=C.GRAPH_VARIANTS, default=None,
                   help="Explicit graph variant; Centerline is never computed by default")
    p.add_argument("--expected-mask-sha256", default=None)

    r = sub.add_parser("run", help="Full chain for one image (RC4-compatible output layout)")
    r.add_argument("--rgb", type=Path, required=True); _add_scale(r)
    r.add_argument("--model", type=Path, required=True); r.add_argument("--out", type=Path, required=True)
    r.add_argument("--case", default=None)
    r.add_argument("--centerline", choices=C.GRAPH_VARIANTS, default=None)
    r.add_argument("--expected-probability-sha256", default=None)
    r.add_argument("--expected-final-mask-sha256", default=None)

    a = sub.add_parser("audit-reference", help="Historical RC2 PASS flags (no image processing)")
    a.add_argument("--case", required=True)

    b = sub.add_parser("batch", help="V03 operational batch from a reviewed CSV manifest")
    b.add_argument("--manifest", type=Path, required=True); b.add_argument("--model", type=Path, required=True)
    b.add_argument("--results", type=Path, required=True)

    t = sub.add_parser("manifest-template", help="Write the V03 CSV manifest template")
    t.add_argument("--out", type=Path, required=True)
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        if args.command == "verify-model":
            print(json.dumps({"model_sha256": require_sha256(args.model, C.MODEL_SHA256, "RF model"), "status": "PASS"}))
        elif args.command == "segment":
            from .pipeline import segment
            from .segmentation import load_verified_model
            out = segment(args.rgb, _ppcm(args), load_verified_model(args.model), args.out)
            print(json.dumps({"status": "COMPLETE_NOT_HISTORICAL_VERIFICATION", "probability": str(out)}))
        elif args.command == "final-mask":
            import cv2
            from .integrity import refuse_existing
            from .roi import derive_final_mask
            from .segmentation import write_png
            refuse_existing(args.out)
            write_png(args.out, derive_final_mask(cv2.imread(str(args.probability), cv2.IMREAD_UNCHANGED), _ppcm(args)))
            print(json.dumps({"status": "PASS_EXECUTED", "output": str(args.out)}))
        elif args.command == "phenotype":
            from .pipeline import phenotype
            phenotype(args.mask, _ppcm(args), args.out, args.centerline, args.expected_mask_sha256)
            print(json.dumps({"status": "PASS_EXECUTED", "output": str(args.out),
                              "centerline_evaluated": args.centerline is not None}))
        elif args.command == "run":
            from .pipeline import run_case
            print(json.dumps(run_case(args.rgb, _ppcm(args), args.model, args.out, args.case, args.centerline,
                                      args.expected_probability_sha256, args.expected_final_mask_sha256), indent=2))
        elif args.command == "audit-reference":
            from .reference import audit_reference
            print(json.dumps(audit_reference(args.case), indent=2))
        elif args.command == "batch":
            from .operational import process_batch
            print(json.dumps(process_batch(args.manifest, args.model, args.results), ensure_ascii=False, indent=2))
        elif args.command == "manifest-template":
            from .operational import example_manifest
            example_manifest(args.out)
            print(json.dumps({"status": "WRITTEN", "output": str(args.out)}))
    except (IntegrityError, FileExistsError, KeyError, ValueError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
