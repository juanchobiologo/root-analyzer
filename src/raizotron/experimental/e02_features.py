"""E02 23-descriptor extractor (RGB texture/ridge descriptors + four RF-mask descriptors).

Provenance: functions ``feat`` and ``region`` of ``RAIZOTRON_V42_E01.py`` (SHA-256
8957973c..., inside RAIZOTRON_V42_E01_EVIDENCIA.zip 1cd5eb19...), which CP108
``run_inference.py`` extracts by AST and executes. Preserved byte-for-byte in
``frozen_sources/cp108_e02/RAIZOTRON_V42_E01.py``.

Layout-only refactoring: same OpenCV calls, kernel sizes, sigmas, constants,
operation order and float32 dtype. Bitwise identity with the AST-extracted original
is asserted by ``tests/experimental/test_e02_cp108.py``. EXPERIMENTAL, not canonical.
"""

import cv2
import numpy as np

FEATURE_NAMES = (
    ["R", "G", "B", "Lab_a", "Lab_b", "HSV_s", "gray"]
    + [f"{n}_{k}" for k in [5, 15, 31] for n in ["contrast", "std"]]
    + [f"{n}_{s}" for s in [1, 2, 4] for n in ["bright_ridge", "ridge_ratio"]]
    + ["RF", "RF_signed_distance", "RF_local5", "RF_local15"]
)
BOX_KERNELS = (5, 15, 31)
RIDGE_SIGMAS = (1., 2., 4.)
HALO_PX = 48
DISTANCE_CLIP_PX = 12


def feat(im, r):
    """Return an (H, W, 23) float32 stack for an RGB uint8 crop ``im`` and boolean RF mask ``r``."""
    im = im.astype(np.float32) / 255.
    f = list(im.transpose(2, 0, 1))
    g = cv2.cvtColor(im, cv2.COLOR_RGB2GRAY)
    lab = cv2.cvtColor(im, cv2.COLOR_RGB2LAB)
    hsv = cv2.cvtColor(im, cv2.COLOR_RGB2HSV)
    f.extend([lab[:, :, 1] / 128, lab[:, :, 2] / 128, hsv[:, :, 1], g])
    for k in BOX_KERNELS:
        a = cv2.blur(g, (k, k))
        f.extend([g - a, np.maximum(cv2.blur(g * g, (k, k)) - a * a, 0) ** .5])
    for s in RIDGE_SIGMAS:
        b = cv2.GaussianBlur(g, (0, 0), s)
        xx = cv2.Sobel(b, cv2.CV_32F, 2, 0, ksize=3) * s * s
        yy = cv2.Sobel(b, cv2.CV_32F, 0, 2, ksize=3) * s * s
        xy = cv2.Sobel(b, cv2.CV_32F, 1, 1, ksize=3) * s * s
        delta = np.sqrt((xx - yy) ** 2 + 4 * xy ** 2)
        l1 = (xx + yy - delta) / 2
        l2 = (xx + yy + delta) / 2
        f.extend([np.maximum(-l1, 0), np.abs(l2) / (np.abs(l1) + 1e-6)])
    a = r.astype(np.float32)
    d = (cv2.distanceTransform(r.astype(np.uint8), cv2.DIST_L2, 5)
         - cv2.distanceTransform((~r).astype(np.uint8), cv2.DIST_L2, 5))
    f.extend([a, np.clip(d, -DISTANCE_CLIP_PX, DISTANCE_CLIP_PX) / DISTANCE_CLIP_PX,
              cv2.blur(a, (5, 5)), cv2.blur(a, (15, 15))])
    return np.stack(f, axis=-1).astype(np.float32)


def region(a, r, x0, y0, x1, y1):
    """Descriptors of the window [y0:y1, x0:x1], computed on a crop padded by a 48-px halo."""
    h, w = r.shape
    left = max(0, x0 - HALO_PX)
    up = max(0, y0 - HALO_PX)
    right = min(w, x1 + HALO_PX)
    bottom = min(h, y1 + HALO_PX)
    return feat(a[up:bottom, left:right], r[up:bottom, left:right])[y0 - up:y1 - up, x0 - left:x1 - left]
