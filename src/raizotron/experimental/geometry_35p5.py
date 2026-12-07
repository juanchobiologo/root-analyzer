"""35.5 cm nominal geometry for R01-R03, recovered from the raw photographs.

Refactored from CP108 ``prepare_geometry.py`` (SHA-256 75188e89...). The archived
rectified RGB of each camera identifies the unique horizontal crop of the raw
photograph that reproduces it within one grey level per channel (cubic horizontal
resize, no vertical resize); the same crop is then resized to round(35.5 * scale)
columns. Archived reference images are used only to recover coordinates; their expected column counts are fixed from the archived acquisition record.
"""

import cv2
import numpy as np

CAMERA_CONSTRAINTS = {
    "R01": {"scale_px_cm": 44.17619047619047, "y_bounds": (180, 3838), "raw_widths": {"T1": 1421, "T2": 1402}},
    "R02": {"scale_px_cm": 43.394047619047605, "y_bounds": (179, 3808), "raw_widths": {"T1": 1360, "T2": 1427}},
    "R03": {"scale_px_cm": 44.2845238095238, "y_bounds": (182, 3876), "raw_widths": {"T1": 1383, "T2": 1413}},
}
WIDTH_CM = 35.5
ARCHIVED_REFERENCE_COLUMNS = {'R01': 1635, 'R02': 1606, 'R03': 1639}
DEPTH_CM = 80.0
MAX_CHANNEL_DELTA = 1


def resize_rgb(bgr, width):
    """Horizontal cubic resize of a BGR crop, returned as RGB (historical policy)."""
    resized = cv2.resize(bgr, (width, bgr.shape[0]), interpolation=cv2.INTER_CUBIC)
    return cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)


def recover_roi(raw_bgr, reference_rgb, y_bounds, raw_width):
    """Return ([x0, y0, x1, y1], audit) for the sole crop reproducing the reference within 1 level."""
    y0, y1 = y_bounds
    height, width = reference_rgb.shape[:2]
    if y1 - y0 != height or not (0 <= y0 < y1 <= raw_bgr.shape[0]) or not (0 < raw_width <= raw_bgr.shape[1]):
        raise ValueError("Crop constraints inconsistent with images")
    sample_rows = np.linspace(0, height - 1, 9, dtype=int)
    sample_raw = raw_bgr[y0 + sample_rows, :, :]
    sample_reference = reference_rgb[sample_rows].astype(np.int16)
    candidates = []
    for x0 in range(raw_bgr.shape[1] - raw_width + 1):
        sample = resize_rgb(sample_raw[:, x0:x0 + raw_width], width)
        if int(np.abs(sample.astype(np.int16) - sample_reference).max()) <= MAX_CHANNEL_DELTA:
            candidates.append(x0)
    if not candidates:
        raise ValueError("No crop reproduces the reference sample")
    verified = []
    reference_int = reference_rgb.astype(np.int16)
    for x0 in candidates:
        replay = resize_rgb(raw_bgr[y0:y1, x0:x0 + raw_width], width)
        delta = np.abs(replay.astype(np.int16) - reference_int)
        if int(delta.max()) <= MAX_CHANNEL_DELTA:
            verified.append({"x0": x0, "different_channels": int(np.count_nonzero(delta)),
                             "different_pixels": int(np.count_nonzero(np.any(delta != 0, axis=2))),
                             "max_channel_difference": int(delta.max())})
    if len(verified) != 1:
        raise ValueError(f"Reference does not identify one unique crop: {verified}")
    match = verified[0]
    audit = {"sample_rows": sample_rows.tolist(), "sample_candidates_x0": candidates,
             "full_image_verified_candidates": 1, "different_channels": match["different_channels"],
             "different_pixels": match["different_pixels"], "max_channel_difference": match["max_channel_difference"],
             "pixel_exact": match["different_channels"] == 0, "allowed_max_channel_difference": MAX_CHANNEL_DELTA,
             "status": "PASS_EXACT" if match["different_channels"] == 0 else "PASS_WITHIN_ONE"}
    return [match["x0"], y0, match["x0"] + raw_width, y1], audit


def corrected_rgb(raw_bgr, roi, scale):
    x0, y0, x1, y1 = roi
    return resize_rgb(raw_bgr[y0:y1, x0:x1], round(WIDTH_CM * scale))


def camera_geometry(repeat, treatment, raw_bgr, reference_rgb):
    """Full recovery for one camera: ROI, 35.5 cm RGB and audit."""
    c = CAMERA_CONSTRAINTS[repeat]
    scale = c["scale_px_cm"]
    expected_ref = (c["y_bounds"][1] - c["y_bounds"][0], ARCHIVED_REFERENCE_COLUMNS[repeat], 3)
    if reference_rgb.shape != expected_ref:
        raise ValueError(f"Unexpected archived reference shape {reference_rgb.shape}, expected {expected_ref}")
    roi, audit = recover_roi(raw_bgr, reference_rgb, c["y_bounds"], c["raw_widths"][treatment])
    rgb = corrected_rgb(raw_bgr, roi, scale)
    if round(DEPTH_CM * scale) > rgb.shape[0]:
        raise ValueError("Analysis exceeds available image")
    return roi, rgb, audit
