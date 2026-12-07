"""SHA-256 integrity gates. Hashes are checked before any binary is trusted."""

import hashlib
from pathlib import Path

_CHUNK = 4 * 1024 * 1024


class IntegrityError(ValueError):
    """Raised when a file is missing or its SHA-256 differs from the expected value."""


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(_CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def require_sha256(path, expected, label="file"):
    """Return the observed digest if it equals ``expected``; raise otherwise."""
    path = Path(path)
    if not path.is_file():
        raise IntegrityError(f"{label} not found: {path}")
    observed = sha256_file(path)
    if observed != expected:
        raise IntegrityError(f"{label} SHA-256 mismatch: expected {expected}, observed {observed}")
    return observed


def refuse_existing(path):
    """Outputs always go to a new path; existing data are never overwritten."""
    if Path(path).exists():
        raise FileExistsError(f"Refusing to overwrite existing path: {path}")
