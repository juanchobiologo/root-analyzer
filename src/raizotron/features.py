"""Fourteen-feature pixel descriptor of the RF V4.0B classifier.

Provenance: PASO 30B of the Colab notebook RAIZOTRON_VISION_PQ2 (cell index 128,
0-based), recovered verbatim as ``historical_v40b_features.py``
(SHA-256 b1b2fe159d1fbff467a37536feda51e913e3044bec3e456dc42f3e5e0f11019e,
preserved in ``frozen_sources/rc4_code/``).

This module is a layout-only refactoring of that file: the same operations are
applied in the same order, with the same dtypes and casts. Bitwise identity with
the frozen source is asserted by ``tests/equivalence/test_features_bitwise.py``.
"""

import cv2
import numpy as np
from scipy.ndimage import uniform_filter
from skimage.filters import frangi, sobel

from . import constants as C


def odd_kernel(x, minimum):
    k = max(minimum, int(round(x)))
    if k % 2 == 0:
        k += 1
    return k


def local_std(gray, kernel_size):
    mean = uniform_filter(gray, size=kernel_size, mode="reflect")
    mean2 = uniform_filter(gray * gray, size=kernel_size, mode="reflect")
    var = np.maximum(mean2 - mean**2, 0)
    return np.sqrt(var).astype(np.float32)


def extract_features(rgb, ppcm):
    """Return the 14 float32 predictor arrays, in ``constants.FEATURE_NAMES`` order."""
    rgb_u8 = rgb.astype(np.uint8)
    rgbf = rgb_u8.astype(np.float32) / 255.0
    R = rgbf[:, :, 0]
    G = rgbf[:, :, 1]
    B = rgbf[:, :, 2]

    gray = cv2.cvtColor(rgb_u8, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0

    lab = cv2.cvtColor(rgb_u8, cv2.COLOR_RGB2LAB).astype(np.float32)
    L = lab[:, :, 0] / 255.0
    a = lab[:, :, 1] / 255.0
    b_lab = lab[:, :, 2] / 255.0

    hsv = cv2.cvtColor(rgb_u8, cv2.COLOR_RGB2HSV).astype(np.float32)
    H = hsv[:, :, 0] / 179.0
    S = hsv[:, :, 1] / 255.0
    V = hsv[:, :, 2] / 255.0

    gradient = sobel(gray).astype(np.float32)

    k1 = odd_kernel(ppcm * C.STD1_FACTOR, C.STD1_MIN_KERNEL)
    k3 = odd_kernel(ppcm * C.STD3_FACTOR, C.STD3_MIN_KERNEL)
    std1 = local_std(gray, k1)
    std3 = local_std(gray, k3)

    sigmas_px = [max(C.FRANGI_MIN_SIGMA_PX, mm * ppcm / 10.0) for mm in C.FRANGI_SIGMAS_MM]
    fr = frangi(gray, sigmas=sigmas_px, black_ridges=C.FRANGI_BLACK_RIDGES).astype(np.float32)

    return [R, G, B, gray, L, a, b_lab, H, S, V, gradient, std1, std3, fr]


def predict_feature_arrays(feature_arrays, model, rows_per_batch=C.ROWS_PER_BATCH):
    """Row-batched ``predict_proba`` for class 1; returns a float32 probability map."""
    height, width = feature_arrays[0].shape
    probability = np.zeros((height, width), dtype=np.float32)
    for y0 in range(0, height, rows_per_batch):
        y1 = min(y0 + rows_per_batch, height)
        X = np.column_stack([f[y0:y1, :].reshape(-1) for f in feature_arrays]).astype(np.float32)
        p = model.predict_proba(X)[:, 1]
        probability[y0:y1, :] = p.reshape(y1 - y0, width)
        del X, p
    return probability
