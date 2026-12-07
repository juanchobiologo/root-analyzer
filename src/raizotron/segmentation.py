"""RF V4.0B (STEP51B reconstructed) pixel segmentation of a rectified RGB chamber image.

Refactored from ``rc1_run_one_reference.py`` (G3 RC1 wrapper, SHA-256 f893369c...).
No training, threshold tuning or parameter change happens here.

Security note: joblib files can execute code while being deserialised. The model is
loaded only after its SHA-256 equals ``constants.MODEL_SHA256``.
"""

from pathlib import Path

import cv2
import numpy as np

from . import constants as C
from .features import extract_features, predict_feature_arrays
from .integrity import require_sha256


class ModelError(ValueError):
    pass


def load_verified_model(path, expected_sha256=C.MODEL_SHA256):
    require_sha256(path, expected_sha256, label="RF model")
    import joblib  # imported only after the hash gate

    model = joblib.load(path)
    if isinstance(model, dict):
        candidates = [v for v in model.values() if hasattr(v, "predict_proba")]
        if len(candidates) != 1:
            raise ModelError("Ambiguous model object in original file")
        model = candidates[0]
    if getattr(model, "n_features_in_", None) != C.MODEL_N_FEATURES:
        raise ModelError("Model is not the historical 14-feature classifier")
    return model


def read_rgb(path):
    """Read a rectified PNG as RGB uint8 exactly as the RC1 wrapper did (OpenCV, BGR->RGB)."""
    image = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"Input is not a readable image: {path}")
    return cv2.cvtColor(image, cv2.COLOR_BGR2RGB)


def predict_probability(rgb, ppcm, model):
    if not (0 < ppcm < 1e4):
        raise ValueError("ppcm must be positive and taken from the calibration archive")
    arrays = extract_features(rgb, ppcm)
    if len(arrays) != C.MODEL_N_FEATURES:
        raise ModelError("Extractor does not expose 14 predictor arrays")
    p = predict_feature_arrays(arrays, model, rows_per_batch=C.ROWS_PER_BATCH)
    if not np.isfinite(p).all():
        raise ModelError("Non-finite model probabilities")
    return p


def quantize_u16(p):
    """Historical STEP51B convention: multiply, clip, then truncate (no rounding)."""
    return np.clip(p * C.U16_SCALE, 0, C.U16_SCALE).astype(np.uint16)


def binary_rc1(p):
    """RC1 full-image mask from float32 p (differs from the STEP36 final rule by design)."""
    return np.where(p >= C.RC1_THRESHOLD, 255, 0).astype(np.uint8)


def write_png(path, array):
    if not cv2.imwrite(str(Path(path)), array):
        raise OSError(f"Could not write {path}")
