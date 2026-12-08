"""Centerline RC2: banded skeleton -> pixel graph -> traced branches -> RDP -> polyline length.

Provenance (all preserved byte-for-byte in the private frozen-source collection):
  * ``13_PASO33_ORIGINAL.py`` (PASO 33, cell 133): ``perpendicular_distance``, ``rdp``,
    ``euclidean_polyline_length``.
  * ``14_BACKEND_COMPACTO_V1.py``: compact 8-bit adjacency traversal ``compact_v3_length_px``.
  * ``centerline_graph_explicit.py``: ``adjacency_explicit`` with the two declared variants.
  * ``root_analyzer_rc3.py::centerline``: 8 independent 10 cm bands.

The traversal order (including the historical ``list(set(...))`` neighbour order and
the iteration over a ``set`` of structural nodes) is reproduced exactly because the
summed length depends on how branches are split. Operational progress printing and
the unused ``segments_callback`` hook were removed.

Scientific scope: a model-derived 2-D trajectory length, NOT anatomical root length.
``step44d_all8_reconstruction`` is a regression-compatible reconstruction, not the
original STEP36 executable; ``paso33_bridge_exclusion`` is the PASO 33 rule.
"""

import numpy as np
from skimage.morphology import skeletonize

from . import constants as C

DIRECTIONS = ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1))
OPPOSITE = (1, 0, 3, 2, 7, 6, 5, 4)
BIT_COUNTS = np.array([int(i).bit_count() for i in range(256)], dtype=np.uint8)

WARNING = ("Model-derived trajectory, NOT anatomical root length. PASO33 differs from all8; "
           "CP131 local benchmark results are documented in docs/SCIENTIFIC_METHOD.md.")


# --- PASO 33 geometry ----------------------------------------------------------
def perpendicular_distance(point, start, end):
    p = np.array(point, dtype=float)
    a = np.array(start, dtype=float)
    b = np.array(end, dtype=float)
    ab = b - a
    denom = np.dot(ab, ab)
    if denom == 0:
        return float(np.linalg.norm(p - a))
    t = np.dot(p - a, ab) / denom
    t = np.clip(t, 0.0, 1.0)
    projection = a + t * ab
    return float(np.linalg.norm(p - projection))


def rdp(points, epsilon):
    points = np.asarray(points, dtype=float)
    if len(points) <= 2:
        return points
    start = points[0]
    end = points[-1]
    max_distance = -1.0
    index = -1
    for i in range(1, len(points) - 1):
        d = perpendicular_distance(points[i], start, end)
        if d > max_distance:
            max_distance = d
            index = i
    if max_distance > epsilon and index > 0:
        left = rdp(points[:index + 1], epsilon)
        right = rdp(points[index:], epsilon)
        return np.vstack([left[:-1], right])
    return np.vstack([start, end])


def euclidean_polyline_length(points):
    points = np.asarray(points, dtype=float)
    if len(points) < 2:
        return 0.0
    differences = np.diff(points, axis=0)
    lengths = np.sqrt(np.sum(differences**2, axis=1))
    return float(np.sum(lengths))


# --- Graph construction ----------------------------------------------------------
def adjacency_explicit(skeleton, mode):
    if mode not in C.GRAPH_VARIANTS:
        raise ValueError(f"Unknown graph mode {mode!r}; choose one of {C.GRAPH_VARIANTS}")
    sk = np.asarray(skeleton, dtype=bool)
    if sk.ndim != 2:
        raise ValueError("skeleton must be 2-dimensional")
    h, w = sk.shape
    result = np.zeros((h, w), dtype=np.uint8)
    for i, (dy, dx) in enumerate(DIRECTIONS):
        ys = slice(max(0, -dy), h - max(0, dy))
        yd = slice(max(0, dy), h - max(0, -dy))
        xs = slice(max(0, -dx), w - max(0, dx))
        xd = slice(max(0, dx), w - max(0, -dx))
        valid = sk[ys, xs] & sk[yd, xd]
        if mode == "paso33_bridge_exclusion" and dy != 0 and dx != 0:
            valid = valid & ~(sk[ys, xd] | sk[yd, xs])
        result[ys, xs] |= np.uint8(1 << i) * valid.astype(np.uint8)
    return result


def edge_count(bitmask):
    return sum(int(i).bit_count() for i in np.asarray(bitmask).flat) // 2


# --- Compact traversal (14_BACKEND_COMPACTO_V1) ---------------------------------------
def compact_v3_length_px(edges, epsilon_px=C.CENTERLINE_RDP_EPSILON_PX):
    deg = BIT_COUNTS[edges]
    visited = np.zeros(edges.shape, dtype=np.uint8)
    stats = {"paths": 0, "edges": 0, "closed_loops": 0,
             "structural_nodes": int(np.count_nonzero((deg != 2) & (deg > 0)))}
    total = 0.0

    def mark(r, c, d):
        dy, dx = DIRECTIONS[d]
        rr, cc = r + dy, c + dx
        visited[r, c] |= np.uint8(1 << d)
        visited[rr, cc] |= np.uint8(1 << OPPOSITE[d])
        return rr, cc

    def neigh_order(r, c):
        # Historical list(set(...)) over (row, col) tuples; order is part of the method.
        bits = int(edges[r, c])
        candidates = []
        for d, (dy, dx) in enumerate(DIRECTIONS):
            if bits & (1 << d):
                candidates.append((r + dy, c + dx))
        return list(set(candidates))

    def direction(r, c, rr, cc):
        return DIRECTIONS.index((rr - r, cc - c))

    def step_path(r, c, d, closed):
        nonlocal total
        origin = (r, c)
        rr, cc = mark(r, c, d)
        path = [origin, (rr, cc)]
        stats["edges"] += 1
        prev = origin
        while True:
            if not closed and deg[rr, cc] != 2:
                break
            next_d = None
            for q in neigh_order(rr, cc):
                if q == prev:
                    continue
                di = direction(rr, cc, q[0], q[1])
                if int(visited[rr, cc]) & (1 << di):
                    continue
                next_d = di
                break
            if next_d is None:
                break
            prev = (rr, cc)
            rr, cc = mark(rr, cc, next_d)
            path.append((rr, cc))
            stats["edges"] += 1
            if closed and (rr, cc) == origin:
                break
        if closed:
            stats["closed_loops"] += 1
        simplified = rdp(path, epsilon_px)
        total += euclidean_polyline_length(simplified)
        stats["paths"] += 1

    ys, xs = np.nonzero((deg != 2) & (deg > 0))
    structural_nodes = {(int(r), int(c)) for r, c in zip(ys, xs)}
    for r, c in structural_nodes:
        for q in neigh_order(r, c):
            d = direction(r, c, q[0], q[1])
            if not (int(visited[r, c]) & (1 << d)):
                step_path(r, c, d, closed=False)
    del structural_nodes

    ys, xs = np.nonzero((edges != 0) & (edges != visited))
    for r, c in zip(ys, xs):
        r = int(r)
        c = int(c)
        for q in neigh_order(r, c):
            d = direction(r, c, q[0], q[1])
            if not (int(visited[r, c]) & (1 << d)):
                step_path(r, c, d, closed=True)

    if not np.all(visited == edges):
        raise RuntimeError("Not all edges of the compact graph were visited")
    stats["length_px"] = float(total)
    return stats


# --- Banded estimator (root_analyzer_rc3.py::centerline) ---------------------------------
def band_bounds(n_rows, scale):
    """Row bounds of the 8 nominal 10 cm bands; the last band ends at the mask bottom."""
    bounds = []
    last = C.CENTERLINE_N_BANDS - 1
    for j in range(C.CENTERLINE_N_BANDS):
        lo = round(j * C.CENTERLINE_BAND_CM * scale)
        hi = round((j + 1) * C.CENTERLINE_BAND_CM * scale) if j < last else n_rows
        if lo >= hi or hi > n_rows:
            raise ValueError("Mask does not span expected nominal 80-cm ROI")
        bounds.append((lo, hi))
    return bounds


def band_lengths_px(mask, scale, mode):
    """Per-band raw results: list of dicts with length_px, paths and skeleton_pixels."""
    out = []
    for lo, hi in band_bounds(mask.shape[0], scale):
        skeleton = skeletonize(mask[lo:hi])
        stats = compact_v3_length_px(adjacency_explicit(skeleton, mode))
        out.append(dict(length_px=stats["length_px"], paths=int(stats["paths"]),
                        skeleton_pixels=int(skeleton.sum())))
    return out


def centerline(mask, scale, mode):
    """RC3-compatible Centerline result (lengths in cm)."""
    bands = band_lengths_px(mask, scale, mode)
    lengths = [float(b["length_px"] / scale) for b in bands]
    paths = [b["paths"] for b in bands]
    return {"graph_variant": mode, "mode_is_historical_executable": False,
            "length_cm_model_2D": sum(lengths), "length_cm_by_10cm_band": lengths,
            "graph_paths_by_10cm_band": paths, "warning": WARNING}
