"""STEP36 canonical final mask: top 80 cm nominal rows, threshold on the quantised map.

Refactored from ``root_analyzer_rc4.py::derive_final_mask`` (SHA-256 db26f5b6...).
The rule intentionally differs from the RC1 float threshold: on the quantised map,
pixels with 0.5 <= p < 32768/65535 are negative. In R05_T2 this affects 20 of
5,539,345 full-image pixels (see docs/EQUIVALENCE_REPORT.md).
"""

import math

import numpy as np

from . import constants as C


def derive_final_mask(probability, ppcm):
    if probability.dtype != np.uint16 or probability.ndim != 2:
        raise ValueError("Expected 16-bit single-channel probability PNG")
    if not math.isfinite(ppcm) or ppcm <= 0:
        raise ValueError("Invalid px/cm")
    rows = round(C.ROI_DEPTH_CM * ppcm)
    if rows > probability.shape[0] or rows <= 0:
        raise ValueError("ROI shorter than 80cm or zero")
    return np.where(probability[:rows] >= C.FINAL_U16_THRESHOLD, 255, 0).astype(np.uint8)
