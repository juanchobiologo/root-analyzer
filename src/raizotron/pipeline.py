"""Canonical chain, in process: rectified RGB -> RF probability -> STEP36 final mask -> RC3 phenotype.

Replaces the subprocess chain RC4 -> RC1 -> RC3 (root_analyzer_rc4.py) with direct calls.
The on-disk layout is kept identical to RC4 so that existing audit scripts (for
example RC5 ``verify_rc5.py``) can read it:

    <out>/segment/probability_u16.png
    <out>/segment/binary_T050.png
    <out>/segment/run_metadata.json
    <out>/canonical_T050_FINAL.png
    <out>/phenotype/phenotype.json
    <out>/provenance.json
"""

import json
import math
from pathlib import Path

import cv2

from . import RELEASE_ID, __version__
from . import constants as C
from .centerline import centerline as centerline_estimate
from .integrity import refuse_existing, sha256_file
from .phenotype import COORDINATE_SYSTEM, load_binary_mask, mask_metrics
from .roi import derive_final_mask
from .segmentation import (binary_rc1, load_verified_model, predict_probability,
                           quantize_u16, read_rgb, write_png)


def _write_json(path, payload):
    Path(path).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf8")


def _check_ppcm(ppcm):
    if not (math.isfinite(ppcm) and 0 < ppcm < 1e4):
        raise ValueError("Invalid calibration (px/cm)")


def segment(rgb_path, ppcm, model, out_dir, model_sha256=C.MODEL_SHA256):
    """RF stage. ``model`` is an already verified estimator (see load_verified_model)."""
    _check_ppcm(ppcm)
    out_dir = Path(out_dir)
    refuse_existing(out_dir)
    p = predict_probability(read_rgb(rgb_path), ppcm, model)
    prob16 = quantize_u16(p)
    binary = binary_rc1(p)
    out_dir.mkdir(parents=True, exist_ok=False)
    write_png(out_dir / "probability_u16.png", prob16)
    write_png(out_dir / "binary_T050.png", binary)
    _write_json(out_dir / "run_metadata.json", {
        "input": str(rgb_path), "input_sha256": sha256_file(rgb_path),
        "model_sha256": model_sha256, "ppcm": ppcm, "threshold": C.RC1_THRESHOLD,
        "probability_quantization": "uint16 trunc(p*65535)",
        "mask_source": "float32 p>=0.50 (NOT thresholding quantized u16)",
        "roi_source": "input must already be rectified and cropped per historical protocol",
        "release": RELEASE_ID, "version": __version__})
    return out_dir / "probability_u16.png"


def phenotype(mask_path, ppcm, out_dir, centerline_variant=None, expected_mask_sha256=None):
    """RC3 stage on a binary 0/255 final mask; optional Centerline with an explicit variant."""
    _check_ppcm(ppcm)
    out_dir = Path(out_dir)
    refuse_existing(out_dir)
    if centerline_variant is not None and centerline_variant not in C.GRAPH_VARIANTS:
        raise ValueError(f"Unknown graph variant {centerline_variant!r}")
    observed = sha256_file(mask_path)
    if expected_mask_sha256 and observed != expected_mask_sha256:
        raise ValueError("Mask SHA256 mismatch")
    mask = load_binary_mask(mask_path)
    result = {"source_mask_sha256": observed, "scale_px_per_cm": ppcm,
              "coordinate_system": COORDINATE_SYSTEM, "metrics": mask_metrics(mask, ppcm)}
    if centerline_variant is not None:
        result["centerline"] = centerline_estimate(mask, ppcm, centerline_variant)
    out_dir.mkdir(parents=True, exist_ok=False)
    _write_json(out_dir / "phenotype.json", result)
    return result


def run_case(rgb_path, ppcm, model_path, out_dir, case=None, centerline_variant=None,
             expected_probability_sha256=None, expected_final_mask_sha256=None):
    """Full canonical chain for one rectified chamber image."""
    _check_ppcm(ppcm)
    out_dir = Path(out_dir)
    refuse_existing(out_dir)
    model = load_verified_model(model_path)
    out_dir.mkdir(parents=True, exist_ok=False)

    prob_path = segment(rgb_path, ppcm, model, out_dir / "segment")
    prob_hash = sha256_file(prob_path)
    if expected_probability_sha256 and prob_hash != expected_probability_sha256:
        raise RuntimeError("Expected probability SHA256 mismatch: " + prob_hash)

    u16 = cv2.imread(str(prob_path), cv2.IMREAD_UNCHANGED)
    final = derive_final_mask(u16, ppcm)
    final_path = out_dir / "canonical_T050_FINAL.png"
    write_png(final_path, final)
    final_hash = sha256_file(final_path)
    if expected_final_mask_sha256 and final_hash != expected_final_mask_sha256:
        raise RuntimeError("Expected final mask SHA256 mismatch: " + final_hash)

    phenotype(final_path, ppcm, out_dir / "phenotype", centerline_variant, final_hash)

    provenance = {
        "status": "COMPLETED_UNDER_OBSERVED_RUNTIME", "case": case,
        "input_rgb_sha256": sha256_file(rgb_path), "model_sha256": sha256_file(model_path),
        "probability_u16_sha256": prob_hash, "final_mask_sha256": final_hash,
        "final_mask_shape": list(final.shape), "final_mask_rule": "rows=round(80*ppcm), uint16 >= 32768",
        "ppcm": ppcm, "centerline": centerline_variant is not None, "graph_variant": centerline_variant,
        "release": RELEASE_ID, "version": __version__,
        "note": "Computational regression only. Not true anatomical root length or independent physical z0."}
    _write_json(out_dir / "provenance.json", provenance)
    return provenance
