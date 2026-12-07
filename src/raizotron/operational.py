"""Operational batch interface with human-review gates.

Refactored from ``root_analyzer_operativo_v03.py`` (V03, 2026-11-21, SHA-256 c7b5d927...).
Changes are structural only: the verified RC4 ZIP is no longer extracted and executed
through subprocesses; the same chain is called in process (``raizotron.pipeline``).
All V03 gates are preserved: per-image ruler calibration bounded to 5-500 px/cm,
mandatory human confirmations, refusal to stretch the scale to reach 80 cm, no
physical Centerline in exploratory mode, SHA-gated frozen R01 regression.
"""

import csv
import json
import math
import re
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

from . import RELEASE_ID, __version__
from . import constants as C
from .integrity import sha256_file
from .pipeline import run_case, segment
from .segmentation import load_verified_model

FIELDS = ["case_id", "experiment", "rgb_path", "ruler_y1_px", "ruler_y2_px", "ruler_distance_cm",
          "scale_plane_reviewed", "rectification_reviewed", "origin_reviewed", "qc_approved",
          "analysis_mode", "centerline", "notes"]
MODES = ("NOMINAL_80CM", "EXPLORATORY_RELATIVE")
SCOPE_WARNING = ("Las coordenadas 0–80 cm son nominales y exigen confirmación metrológica; "
                 "no afirmar longitud anatómica, raíz total 3D o superioridad genética.")


def bool_yes(value):
    return str(value).strip().upper() in ("SI", "SÍ", "YES", "TRUE", "1")


def safe_id(value):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,59}", str(value)):
        raise ValueError("case_id: use solo letras, dígitos, guiones y guion bajo; máx. 60 caracteres")
    return value


def calc_scale(row, frozen=False):
    if frozen:
        return C.PPCM_BY_REPLICATE["R01"]
    try:
        y1 = float(row["ruler_y1_px"])
        y2 = float(row["ruler_y2_px"])
        dist = float(row["ruler_distance_cm"])
    except (KeyError, ValueError, TypeError) as exc:
        raise ValueError("Ingrese y1, y2 y distancia real de regla por imagen") from exc
    if not all(map(math.isfinite, [y1, y2, dist])) or dist <= 0 or abs(y2 - y1) <= 0:
        raise ValueError("Calibración inválida: regla y distancia real obligatorias")
    scale = abs(y2 - y1) / dist
    lo, hi = C.OPERATIONAL_SCALE_RANGE_PPCM
    if not lo <= scale <= hi:
        raise ValueError(f"Escala {scale:.3f} px/cm fuera de rango operativo conservador 5–500")
    return scale


def preflight(row, frozen=False):
    case = safe_id(row["case_id"])
    mode = row["analysis_mode"].strip().upper()
    if mode not in MODES:
        raise ValueError("analysis_mode debe ser NOMINAL_80CM o EXPLORATORY_RELATIVE")
    for key in ["scale_plane_reviewed", "rectification_reviewed", "qc_approved"]:
        if not frozen and not bool_yes(row.get(key, "")):
            raise ValueError(f"{case}: falta confirmación humana {key}=SI")
    if mode == "NOMINAL_80CM" and not frozen and not bool_yes(row.get("origin_reviewed", "")):
        raise ValueError(f"{case}: origen de suelo 0 cm no revisado; bloquear 0–80")
    rgb = Path(row["rgb_path"])
    if not rgb.is_file() or rgb.suffix.lower() != ".png":
        raise ValueError(f"{case}: se requiere PNG previamente rectificado")
    image = cv2.imread(str(rgb), cv2.IMREAD_COLOR)
    if image is None or image.ndim != 3 or image.shape[2] != 3:
        raise ValueError(f"{case}: PNG RGB inválido")
    scale = calc_scale(row, frozen)
    if mode == "NOMINAL_80CM" and round(scale * C.ROI_DEPTH_CM) > image.shape[0]:
        raise ValueError(f"{case}: la imagen no alcanza 80 cm nominales; NO ajustar escala para forzarla")
    if mode == "EXPLORATORY_RELATIVE" and bool_yes(row.get("centerline")):
        raise ValueError(f"{case}: Centerline físico NO está permitido en modo exploratorio")
    if frozen and sha256_file(rgb) != C.REF_R01_RGB_SHA256:
        raise ValueError("El RGB R01 original no coincide con SHA histórico")
    return {"case_id": case, "mode": mode, "rgb": rgb, "im": image, "shape": image.shape,
            "ppcm": scale, "input_sha256": sha256_file(rgb), "centerline": bool_yes(row.get("centerline"))}


def make_qc(image, mask, out):
    """Magenta BGR overlay for visual review only; not a validated segmentation rendering."""
    if mask.shape != image.shape[:2]:
        image = image[:mask.shape[0], :mask.shape[1], :]
    overlay = image.copy()
    positive = mask > 0
    overlay[positive] = (0.55 * image[positive] + 0.45 * np.array([180, 20, 215])).astype(np.uint8)
    target = Path(out) / "QC_OVERLAY_PREVIEW.png"
    cv2.imwrite(str(target), overlay)
    return target


def process(row, model_path, results, frozen=False, ref_prob=None, ref_mask=None):
    details = preflight(row, frozen=frozen)
    case, mode = details["case_id"], details["mode"]
    suffix = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    out = Path(results) / f"{case}_{suffix}_{uuid.uuid4().hex[:6]}"
    if out.exists():
        raise RuntimeError("Ruta de salida existente")
    t0 = time.perf_counter()
    try:
        if mode == "NOMINAL_80CM":
            run_case(details["rgb"], details["ppcm"], model_path, out, case=case,
                     centerline_variant="step44d_all8_reconstruction" if details["centerline"] else None,
                     expected_probability_sha256=C.REF_R01_PROB_SHA256 if frozen else None)
        else:
            out.mkdir(parents=True, exist_ok=False)
            segment(details["rgb"], details["ppcm"], load_verified_model(model_path), out / "segment")
    except Exception as exc:
        out.mkdir(parents=True, exist_ok=True)
        (out / "FAILED.json").write_text(json.dumps({"case": case, "stage": "inference",
                                                     "error": repr(exc)[-3000:]}, indent=2), encoding="utf8")
        raise RuntimeError(f"{case}: fallo de ejecución. Ver {out}/FAILED.json") from exc
    elapsed = time.perf_counter() - t0

    prob_path = out / "segment/probability_u16.png"
    prob = cv2.imread(str(prob_path), cv2.IMREAD_UNCHANGED)
    if prob is None or prob.dtype != np.uint16:
        raise RuntimeError("Probabilidad no válida")
    if mode == "NOMINAL_80CM":
        mask_path = out / "canonical_T050_FINAL.png"
        payload = json.loads((out / "phenotype/phenotype.json").read_text())
        metrics, centerline = payload["metrics"], payload.get("centerline")
        status = "INTERNAL_DIGITAL_QC_REVIEW_REQUIRED"
    else:
        mask_path = out / "segment/binary_T050.png"
        m = cv2.imread(str(mask_path), cv2.IMREAD_UNCHANGED)
        metrics = {"positive_pixels": int(np.count_nonzero(m)), "total_pixels": int(m.size),
                   "positive_fraction": float(np.count_nonzero(m) / m.size)}
        centerline = None
        status = "EXPLORATORY_PIXEL_ONLY_NOT_PHYSICALLY_VALIDATED"
    mask = cv2.imread(str(mask_path), cv2.IMREAD_UNCHANGED)
    make_qc(details["im"], mask, out)
    checks = {"image_rectified_confirmed": bool_yes(row.get("rectification_reviewed")) or frozen,
              "scale_plane_confirmed": bool_yes(row.get("scale_plane_reviewed")) or frozen,
              "human_qc_preapproved": bool_yes(row.get("qc_approved")) or frozen,
              "algorithm_output_review_required": True, "physical_depth_certified": False,
              "anatomical_length_validated": False}
    if frozen:
        if sha256_file(ref_prob) != C.REF_R01_PROB_SHA256 or sha256_file(ref_mask) != C.REF_R01_FINAL_MASK_SHA256:
            raise ValueError("Referencia histórica R01 no autorizada por hash")
        p = cv2.imread(str(ref_prob), cv2.IMREAD_UNCHANGED)
        m = cv2.imread(str(ref_mask), cv2.IMREAD_UNCHANGED)
        checks.update({"probability_exact": bool(p.shape == prob.shape and np.array_equal(p, prob)),
                       "final_mask_exact": bool(m.shape == mask.shape and np.array_equal(m, mask))})
        ok = checks["probability_exact"] and checks["final_mask_exact"]
        status = "FROZEN_COMPUTATIONAL_PASS" if ok else "FAIL_FROZEN_REGRESSION"
    info = {"case_id": case, "experiment": row["experiment"], "mode": mode, "status": status,
            "run_utc": datetime.now(timezone.utc).isoformat(),
            "rgb_original_path": str(details["rgb"]), "rgb_sha256": details["input_sha256"],
            "software": f"{RELEASE_ID} {__version__}", "model_sha256": C.MODEL_SHA256,
            "ppcm_individual": details["ppcm"], "scale_evidence": row.get("notes", ""),
            "pixel_dimensions": details["shape"][:2], "probability_u16_sha256": sha256_file(prob_path),
            "mask_sha256": sha256_file(mask_path), "metrics": metrics, "centerline": centerline,
            "checks": checks, "processing_seconds": round(elapsed, 2), "scope_warning": SCOPE_WARNING,
            "output_directory": str(out)}
    (out / "REPORT.json").write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    with (out / "METRICS.csv").open("w", newline="", encoding="utf8") as handle:
        flat = {"case_id": case, "experiment": row["experiment"], "mode": mode, "status": status,
                "ppcm": details["ppcm"], **metrics}
        writer = csv.DictWriter(handle, fieldnames=list(flat))
        writer.writeheader()
        writer.writerow(flat)
    return info


def example_manifest(path):
    path = Path(path)
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    common = dict(scale_plane_reviewed="NO", rectification_reviewed="NO", origin_reviewed="NO",
                  qc_approved="NO", centerline="NO")
    with path.open("w", newline="", encoding="utf8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerow(dict(case_id="EJEMPLO_NUEVA_CAMARA", experiment="EXAMPLE_NOMINAL",
                             rgb_path="/ruta/IMAGEN_RECTIFICADA.png", ruler_y1_px="100", ruler_y2_px="540",
                             ruler_distance_cm="10", analysis_mode="NOMINAL_80CM",
                             notes="EJEMPLO: reemplazar coordenadas; registrar evidencia de regla y datum", **common))
        writer.writerow(dict(case_id="EJEMPLO_EXPLORATORY", experiment="EXPLORATORY",
                             rgb_path="/ruta/EXPLORATORY_RECTIFICADA.png", ruler_y1_px="100", ruler_y2_px="860",
                             ruler_distance_cm="10", analysis_mode="EXPLORATORY_RELATIVE",
                             notes="SOLO píxeles; NO banderas 0-80 físicas", **common))


def manifest_rows(path):
    # D-01: V03 used encoding="utf8-sig", an unknown codec name in Python 3.11-3.13 (LookupError);
    # "utf-8-sig" is the evident intent (tolerate a BOM). No scientific computation is affected.
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        missing = set(FIELDS) - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Faltan columnas: {sorted(missing)}")
        return [r for r in reader if r.get("case_id", "").strip() and not r["case_id"].startswith("EJEMPLO_")]


def process_batch(path, model_path, results):
    rows = manifest_rows(path)
    if not rows:
        raise RuntimeError("Sin casos aprobados: completa el CSV y cambia EJEMPLO_ por nombres reales")
    ids = [r["case_id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("case_id duplicado: cada imagen necesita identidad única")
    results = Path(results)
    results.mkdir(parents=True, exist_ok=True)
    out = []
    for row in rows:
        try:
            report = process(row, model_path, results)
            out.append({"case_id": row["case_id"], "status": report["status"], "report": report["output_directory"]})
        except Exception as exc:
            out.append({"case_id": row["case_id"], "status": "BLOCKED", "error": str(exc)})
    name = f"BATCH_SUMMARY_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
    (results / name).write_text(json.dumps(out, ensure_ascii=False, indent=2))
    return out
