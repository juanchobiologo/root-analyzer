"""CP131 experimental configuration: RF at 35.5 cm (CP108 policy) followed by E02 ExtraTrees.

Refactored from CP108 ``run_inference.py::process`` (SHA-256 4375a6cf...). This is NOT
the canonical RF chain of ``raizotron.pipeline``; the differences are explicit here and
in docs/E02_CLOSURE_REPORT.md:

* input: RGB re-rectified at 35.5 cm from the raw photograph (``geometry_35p5``);
* RF probability quantised from float64 p (``rf_probability_cp108``); the canonical
  chain stores p in float32 first. In R01_T2 this flips one RF pixel (E02 unchanged);
* RF batches of 150 rows (canonical: 120); no effect on per-pixel RF output;
* E02: 23 descriptors over the first round(80 * scale) rows, 256-row windows with a
  48-px halo, the model held out for the camera's own pair and its frozen threshold.
"""

import numpy as np

from ..features import extract_features
from .e02_features import region
from .e02_models import THRESHOLDS

RF_ROWS_PER_BATCH_CP108 = 150
E02_ROWS_PER_WINDOW = 256
DEPTH_CM = 80
RF_U16_THRESHOLD = 32768


def analysis_rows(scale):
    return round(DEPTH_CM * scale)


def rf_probability_cp108(rgb, scale, rf_model):
    """RF over the full 35.5 cm RGB; returns (uint16 map from float64 p, float32-policy mask 0-80 cm)."""
    maps = extract_features(rgb, scale)
    h, w = rgb.shape[:2]
    rows = analysis_rows(scale)
    probability = np.empty((h, w), np.uint16)
    alternate_mask = np.empty((rows, w), dtype=bool)
    for y in range(0, h, RF_ROWS_PER_BATCH_CP108):
        end = min(y + RF_ROWS_PER_BATCH_CP108, h)
        batch = np.column_stack([f[y:end].reshape(-1) for f in maps]).astype(np.float32)
        if not np.isfinite(batch).all():
            raise ValueError("RF nonfinite feature")
        p = rf_model.predict_proba(batch)[:, 1].reshape(end - y, w)
        q64 = (p * 65535).clip(0, 65535).astype(np.uint16)
        q32 = (p.astype(np.float32) * 65535).clip(0, 65535).astype(np.uint16)
        stop = max(0, min(end, rows) - y)
        alternate_mask[y:y + stop] = q32[:stop] >= RF_U16_THRESHOLD
        probability[y:end] = q64
    return probability, alternate_mask


def rf_mask_from_probability(probability_u16, scale):
    """CP108 RF mask: first round(80 * scale) rows of the uint16 map, >= 32768."""
    rows = analysis_rows(scale)
    if probability_u16.dtype != np.uint16 or rows > probability_u16.shape[0]:
        raise ValueError("Expected a uint16 map spanning 80 nominal cm")
    return probability_u16[:rows] >= RF_U16_THRESHOLD


def e02_probability(rgb, rf_mask, pair, models):
    """E02 float64 probability over the RF-mask extent (rows 0 .. round(80 * scale))."""
    rows, w = rf_mask.shape
    rgb = rgb[:rows]
    if rgb.shape[:2] != (rows, w):
        raise ValueError("RGB and RF mask extents differ")
    model = models[pair]
    result = np.empty((rows, w), np.float64)
    for y in range(0, rows, E02_ROWS_PER_WINDOW):
        end = min(y + E02_ROWS_PER_WINDOW, rows)
        features = region(rgb, rf_mask, 0, y, w, end)
        if features.shape != (end - y, w, 23) or not np.isfinite(features).all():
            raise ValueError("E02 invalid features")
        result[y:end] = model.predict_proba(features.reshape(-1, 23))[:, 1].reshape(end - y, w)
    if not (np.isfinite(result).all() and result.min() >= 0 and result.max() <= 1):
        raise ValueError("Invalid E02 probability")
    return result


def e02_mask(probability, pair):
    return probability >= THRESHOLDS[pair]


def threshold_margin(probability, pair):
    """Smallest |p - threshold|: how far the nearest pixel is from flipping."""
    return float(np.min(np.abs(probability - THRESHOLDS[pair])))
