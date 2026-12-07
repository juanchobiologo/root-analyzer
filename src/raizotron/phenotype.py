"""RC3 digital root-signal phenotype from a binary 0/255 final mask.

Refactored from ``root_analyzer_rc3.py::mask_metrics`` (SHA-256 4f0d9470...).
Depths are nominal image-plane coordinates from the image origin (z = 0); the
physical soil-surface datum is not certified by this computation.
"""

import numpy as np
from PIL import Image

from . import constants as C

COORDINATE_SYSTEM = "nominal image depth, not independently certified physical soil surface"


def load_binary_mask(path):
    """Read a 2-D PNG with values exactly {0, 255}; return the boolean root-signal mask."""
    image = np.asarray(Image.open(path))
    if image.ndim != 2 or not np.isin(image, [0, 255]).all():
        raise ValueError("Expected 2D binary mask with values 0 and 255")
    return image != 0


def mask_metrics(mask, scale):
    row = np.asarray(mask, dtype=bool).sum(axis=1).astype(np.int64)
    total = int(mask.size)
    n = int(row.sum())
    if not (n > 0 and np.isfinite(scale) and scale > 0):
        raise ValueError("No positive signal or invalid scale")
    coords = (np.arange(len(row)) + .5) / scale
    cum = row.cumsum()
    p50 = int(np.searchsorted(cum, .5 * n))
    p95 = int(np.searchsorted(cum, .95 * n))
    _, s30, s60 = C.STRATA_BOUNDS_CM
    bounds = (0, round(s30 * scale), round(s60 * scale), len(row))
    return dict(
        positive_pixels=n,
        total_pixels=total,
        positive_fraction=n / total,
        mean_nominal_depth_cm=float(np.average(coords, weights=row)),
        D50_nominal_cm=float(coords[p50]),
        D95_nominal_cm=float(coords[p95]),
        surface_signal_fraction_0_30=float(row[bounds[0]:bounds[1]].sum() / n),
        middle_signal_fraction_30_60=float(row[bounds[1]:bounds[2]].sum() / n),
        deep_signal_fraction_60_80=float(row[bounds[2]:bounds[3]].sum() / n),
    )
