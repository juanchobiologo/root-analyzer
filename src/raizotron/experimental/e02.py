"""E02 post-processing at 35.5 cm nominal width (frozen CP108 masks).

Refactored from CP118 ``run.py`` / ``run_bridge.py`` (SHA-256 71fc07ab... / cba5eb27...),
which produced the E02-RC2 ALL8 and Bridge lengths reported in CP131 (paragraphs 83,
87, 113, 193). Same band split, skeletonisation, graph variants, RDP epsilon and
pandas aggregation. Occupancy, D50 and D95 use the RC3 ``mask_metrics`` formula,
which reproduces CP108 ``TEN_CAMERAS.csv`` exactly.

Not reproduced here (source not recoverable in this release; see docs/HANDOFF):
E02 inference, the 37 -> 35.5 cm geometry preparation and the threshold policy.
"""

import hashlib
import io

import numpy as np
import pandas as pd
from PIL import Image

from ..centerline import band_lengths_px
from ..phenotype import mask_metrics
from . import EXPERIMENTAL_STATUS

NOMINAL_WIDTH_CM = 35.5


def load_e02_mask(png_bytes, expected_sha256, rows, columns, positive_pixels):
    """Decode and validate one frozen E02 mask exactly as CP118 did."""
    digest = hashlib.sha256(png_bytes).hexdigest()
    if digest != expected_sha256:
        raise ValueError(f"E02 mask SHA-256 mismatch: {digest}")
    a = np.asarray(Image.open(io.BytesIO(png_bytes)))
    if a.shape != (rows, columns) or set(np.unique(a)) != {0, 255} or int((a > 0).sum()) != positive_pixels:
        raise ValueError("E02 mask shape, values or positive count differ from CP108 table")
    return a > 0, digest


def band_rows(camera, mask, scale, mask_sha256, variant):
    out = []
    for j, band in enumerate(band_lengths_px(mask, scale, variant)):
        out.append(dict(camera=camera, model="E02", band_start_cm=j * 10, band_end_cm=(j + 1) * 10,
                        scale_px_cm=scale, length_m=band["length_px"] / scale / 100, paths=band["paths"],
                        skeleton_pixels=band["skeleton_pixels"], mask_sha256=mask_sha256))
    return out


def aggregate(bands):
    """Per-camera totals and T2 - T1 pair contrasts, with the CP118 pandas operations."""
    df = pd.DataFrame(bands)
    totals = df.groupby(["camera", "model", "scale_px_cm", "mask_sha256"], as_index=False).length_m.sum()
    pairs = totals.assign(pair=totals.camera.str[:3], treatment=totals.camera.str[-2:]).pivot(
        index="pair", columns="treatment", values="length_m")
    pairs["delta_T2_T1_m"] = pairs.T2 - pairs.T1
    return df, totals, pairs


def camera_metrics(camera, mask, scale):
    m = mask_metrics(mask, scale)
    return dict(camera=camera, scale_px_cm=scale, positive_pixels=m["positive_pixels"],
                occupancy_pct=100 * m["positive_fraction"], D50_image_plane_cm=m["D50_nominal_cm"],
                D95_image_plane_cm=m["D95_nominal_cm"], status=EXPERIMENTAL_STATUS)
