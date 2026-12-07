"""Synthetic checks for the public-facing inference and phenotype contracts.
No experimental image, annotation or serialized model is used or trained.
"""
import numpy as np
from raizotron import constants as C
from raizotron.phenotype import mask_metrics
from raizotron.centerline import band_lengths_px
from raizotron.experimental.e02_features import FEATURE_NAMES, region
from raizotron.experimental.e02_inference import rf_probability_cp108, rf_mask_from_probability
from raizotron.experimental.geometry_35p5 import CAMERA_CONSTRAINTS, ARCHIVED_REFERENCE_COLUMNS, recover_roi, resize_rgb, corrected_rgb

def test_geometry_crop_and_resize():
    raw=np.random.default_rng(2026).integers(0,256,(120,190,3),dtype=np.uint8)
    reference=resize_rgb(raw[10:110,20:160],130)
    roi,audit=recover_roi(raw,reference,(10,110),140)
    assert roi==[20,10,160,110] and audit["pixel_exact"]
    assert corrected_rgb(raw,roi,4.0).shape==(100,142,3)
    assert set(ARCHIVED_REFERENCE_COLUMNS)==set(CAMERA_CONSTRAINTS)

def test_rf_quantization_contract():
    class Stub:
        def predict_proba(self,x):
            p=x[:,3].astype(np.float64)
            return np.column_stack([1-p,p])
    rgb=np.random.default_rng(7).integers(0,256,(100,40,3),dtype=np.uint8)
    p,alt=rf_probability_cp108(rgb,1.0,Stub())
    m=rf_mask_from_probability(p,1.0)
    assert p.dtype==np.uint16 and p.shape==(100,40)
    assert m.shape==(80,40) and np.array_equal(m,p[:80]>=32768)

def test_e02_descriptor_contract():
    rgb=np.random.default_rng(9).integers(0,256,(90,44,3),dtype=np.uint8)
    rf=rgb[:,:,0]>128
    f=region(rgb,rf,4,5,40,80)
    assert len(FEATURE_NAMES)==23 and f.shape==(75,36,23)
    assert f.dtype==np.float32 and np.isfinite(f).all()

def test_digital_phenotype_and_centerline():
    m=np.zeros((800,50),bool);m[100:700,24:27]=True
    a=mask_metrics(m,10)
    assert a["positive_pixels"]==1800 and a["positive_fraction"]==0.045
    assert a["D50_nominal_cm"]==39.95 and a["D95_nominal_cm"]==66.95
    b=band_lengths_px(m,10,"step44d_all8_reconstruction")
    assert len(b)==8 and np.isclose(sum(x["length_px"] for x in b)/10,58.2)
