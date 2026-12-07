"""Frozen E02 ExtraTrees models (one per held-out pair) with integrity and replay gates.

Refactored from CP108 ``run_inference.py::load_models`` (SHA-256 4375a6cf...). Nothing
is trained: models are read from the verified E01 archive, their hyper-parameters
are compared with ``01_MODEL_PARAMS.json`` and, optionally, the 1,500 archived
out-of-fold point decisions are replayed before any image is processed.
"""

import hashlib
import io
import json
import zipfile

import numpy as np

E01_SHA256 = "1cd5eb1938a8059f44b43b1e816a4da11ca3247ec6a205deadfaf9395d283200"
CP059_SHA256 = "5af16ba52f43ce2314babe1afd31cb8fabaee37a788b6cddfd4ac020cd41bdc0"
E01_SOURCE_SHA256 = "8957973c8895361a1bde916a38dbd2ae46bf78b238ffff7879060a265e0bd487"
THRESHOLDS = {"R01": .275, "R02": .225, "R03": .2, "R04": .275, "R05": .25}
MODEL_SHA256 = {
    "R01": "0eabb8d02dce795c61252b944da39ebcc7894e9bd92c50328a0bdcc01650bbf5",
    "R02": "0b6aa90f9bbb2799ea39be4337679949b4426dc64b531236d8d48fe902ef346f",
    "R03": "f1cdd012f3aa4a802ceee3ca91974cc1563a90e04b7c82d43d2590493f47f681",
    "R04": "a29ec81e91cba16f0cdf8db52880190259a5ecdf338cf7679eaa79664520e44e",
    "R05": "6965013e3cdc37db0c754469154db67d9c060244ea416f9d051c0804a4ffd4d9",
}


class E02IntegrityError(ValueError):
    pass


def _require(condition, message):
    if not condition:
        raise E02IntegrityError(message)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def load_models(e01_zip, n_jobs=1):
    """Return {pair: ExtraTreesClassifier}. Hashes are checked before deserialisation.

    ``n_jobs`` only sets prediction threads. CP108 used 4; with more than one thread
    scikit-learn sums tree probabilities in completion order, so results can differ
    by a few ULP between runs. The default of 1 makes the summation order fixed.
    """
    with open(e01_zip, "rb") as handle:
        _require(_sha(handle.read()) == E01_SHA256, "E01 archive SHA-256 mismatch")
    import joblib  # after the archive hash gate

    models = {}
    with zipfile.ZipFile(e01_zip) as e01:
        manifest = json.loads(e01.read("resultados/13_MANIFEST.json"))
        params = json.loads(e01.read("resultados/01_MODEL_PARAMS.json"))["EXTRATREES"]
        for pair in THRESHOLDS:
            name = f"EXTRATREES_HOLDOUT_{pair}.joblib"
            blob = e01.read("resultados/" + name)
            _require(_sha(blob) == MODEL_SHA256[pair] == manifest["outputs"][name], f"{name} SHA-256 mismatch")
            model = joblib.load(io.BytesIO(blob))
            _require(model.get_params() == params and model.n_features_in_ == 23
                     and list(model.classes_) == [0, 1], f"{name}: parameters differ from E01 record")
            model.n_jobs = n_jobs
            models[pair] = model
    return models


def replay_archived_points(models, e01_zip, cp059_zip, tolerance=1e-12):
    """Replay the 1,500 archived out-of-fold decisions (300 per pair) with frozen thresholds."""
    import pandas as pd

    with open(cp059_zip, "rb") as handle:
        _require(_sha(handle.read()) == CP059_SHA256, "CP059 archive SHA-256 mismatch")
    checks = []
    with zipfile.ZipFile(e01_zip) as e01, zipfile.ZipFile(cp059_zip) as e02:
        features = pd.read_csv(e01.open("resultados/01_FEATURES.csv"), dtype={"id": str}).set_index("id")
        points = pd.read_csv(e02.open("resultados/04_OUTER_OOF_PRIVATE.csv"), dtype={"id": str})
        locked = pd.read_csv(e02.open("resultados/02_THRESHOLDS_LOCKED.csv"))
    _require(locked.set_index("outer").threshold.to_dict() == THRESHOLDS and not locked.fallback.any(),
             "Locked thresholds differ")
    _require(len(points) == 1500 and points.id.is_unique and features.index.is_unique
             and len(features.columns) == 23 and set(points.id) == set(features.index), "Invalid point corpus")
    for pair, threshold in THRESHOLDS.items():
        subset = points[points.pair == pair]
        _require(len(subset) == 300, "Invalid fold size")
        p = models[pair].predict_proba(features.loc[subset.id].to_numpy(np.float32))[:, 1]
        error = float(np.max(np.abs(p - subset.EXTRATREES_prob)))
        exact = bool(np.array_equal(p >= threshold, subset.ET_NESTED.to_numpy(bool)))
        _require(error <= tolerance and exact, f"Archived replay failed: {pair}")
        checks.append(dict(pair=pair, n=300, max_probability_error=error, classifications_exact=exact))
    return checks
