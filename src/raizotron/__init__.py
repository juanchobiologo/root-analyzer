"""RAIZOTRON-COLPOS Root Analyzer, scientific release candidate CP131 V01.

Modular, behaviour-preserving refactoring of the internal Root Analyzer chain
(RF V4.0B STEP51B segmentation -> STEP36 0-80 cm ROI -> RC3 digital phenotype ->
Centerline RC2). Historical sources are preserved byte-for-byte under
``frozen_sources/`` and are the equivalence oracle for this package.

The ``raizotron.experimental`` subpackage contains E02-related analyses. It is
NOT part of the canonical chain and must never be imported by canonical modules.
"""

__version__ = "1.0.0rc1"
RELEASE_ID = "RAIZOTRON_SCIENTIFIC_RELEASE_CP131_V01"
