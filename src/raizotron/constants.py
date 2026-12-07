"""Frozen scientific constants of the canonical chain.

Every value here is transcribed from a frozen source; the source is cited next to
it. ``tests/unit/test_config_consistency.py`` asserts that ``configs/*.json``
declare exactly these values, so neither can drift silently.
"""

# --- Model identity (rc1_run_one_reference.py; STEP51B README) -----------------
MODEL_SHA256 = "ea7cbf69551fa89f4a4f8307c4263ed8ac1a4c4575dd735b00fa4c75173065a1"
MODEL_FILENAME = "V4_0B_RECONSTRUCTED_NOT_CANONICAL.joblib"
MODEL_N_FEATURES = 14

# --- Feature extraction (historical_v40b_features.py, PASO 30B) ----------------
FEATURE_NAMES = (
    "R", "G", "B", "gray",
    "L", "a", "b_lab",
    "H", "S", "V",
    "gradient",
    "std1", "std3",
    "frangi",
)
STD1_FACTOR = 0.10          # k1 = odd_kernel(ppcm * 0.10, 3)
STD1_MIN_KERNEL = 3
STD3_FACTOR = 0.30          # k3 = odd_kernel(ppcm * 0.30, 5)
STD3_MIN_KERNEL = 5
FRANGI_SIGMAS_MM = (0.15, 0.30, 0.60, 1.00)
FRANGI_MIN_SIGMA_PX = 0.5
FRANGI_BLACK_RIDGES = False
ROWS_PER_BATCH = 120        # rc1_run_one_reference.py passes 120 (function default is 150)

# --- Probability quantisation and RC1 binary (rc1_run_one_reference.py) ---------
U16_SCALE = 65535           # prob16 = clip(p * 65535, 0, 65535).astype(uint16)  (truncation)
RC1_THRESHOLD = 0.50        # binary_T050 = p >= 0.50 on float32 p (NOT on quantised u16)

# --- STEP36 final ROI (root_analyzer_rc4.py derive_final_mask) -----------------
ROI_DEPTH_CM = 80           # rows = round(80 * ppcm)
FINAL_U16_THRESHOLD = 32768 # final mask = u16 >= 32768 (quantised threshold)

# --- RC3 digital phenotype (root_analyzer_rc3.py mask_metrics) ------------------
STRATA_BOUNDS_CM = (0, 30, 60)   # bounds = (0, round(30*s), round(60*s), n_rows)

# --- Centerline RC2 (root_analyzer_rc3.py centerline; 14_BACKEND_COMPACTO_V1.py) -
CENTERLINE_BAND_CM = 10
CENTERLINE_N_BANDS = 8
CENTERLINE_RDP_EPSILON_PX = 0.75
GRAPH_VARIANTS = ("paso33_bridge_exclusion", "step44d_all8_reconstruction")

# --- Per-replicate vertical calibration, px/cm (17_REFERENCIA_CALIBRACION.csv) ---
PPCM_BY_REPLICATE = {
    "R01": 44.17619047619047,
    "R02": 43.394047619047605,
    "R03": 44.2845238095238,
    "R04": 45.22857142857142,
    "R05": 42.35595238095237,
}

# --- Operational interface (root_analyzer_operativo_v03.py) ---------------------
OPERATIONAL_SCALE_RANGE_PPCM = (5.0, 500.0)
REF_R01_RGB_SHA256 = "24ea8c38624e4d1728e351275c0ca044e585ff5ef5ba6ebe9b9ab7cdafa235c2"
REF_R01_PROB_SHA256 = "b208c1ff248c02a8708a4cc6b092392c9a7c5003c68fde247eed3dbb4aae6d5e"
REF_R01_FINAL_MASK_SHA256 = "0f3b42514d38aea04a9dcc21f230bcbfebc1b7b464719e6aa5e0bf001873ea8f"
