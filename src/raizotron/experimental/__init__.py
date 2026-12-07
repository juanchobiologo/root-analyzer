"""EXPERIMENTAL analyses. Not part of the canonical RF V4.0B chain.

E02 (ExtraTrees second stage over RF V4.0B) was evaluated as NO_GO_FOR_REPLACEMENT
(V42 E02 verdict; CP131 paragraph 129). This subpackage only post-processes the
frozen CP108 E02 masks (35.5 cm nominal width); it performs no E02 inference.
Canonical modules must never import from here (enforced by tests/unit/test_isolation.py).
"""

EXPERIMENTAL_STATUS = "EXPERIMENTAL_NOT_CANONICAL_NO_GO_FOR_REPLACEMENT"
