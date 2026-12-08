# Root Analyzer: scientific description of the CP131 algorithm

**RAIZOTRON-COLPOS — scientific release candidate 1.0.0rc2, derived from frozen V04.** This document specifies the computation reported in the Agronomy manuscript and separates that computation from software regression tests and the supplementary external-tool comparison.

## 1. Scope, inputs and outputs

Input: calibrated RGB photographs of the inclined rhizotron observation plane, a longitudinal calibration scale s in px cm⁻¹, authorized model artifacts and a verified nominal analysis domain.

Outputs: probability maps, binary masks (0 = background, 255 = root signal), occupancy, D50 and D95 (nominal image-plane coordinates), band-level profiles and projected root-trajectory length. RF and E02 masks are distinct outputs. E02 uses both RGB and the RF segmentation. Its output is not treated as a reference annotation.

The study comprises ten chambers grouped into five pairs (R01–R05), two chambers per pair. The nominal width is 35.5 cm and the longitudinal domain is 0–80 cm. The output describes visible structures within the observation plane, not three-dimensional architecture.

## 2. Geometric preparation

For each of the six chambers in R01–R03, the raw RGB photograph is cropped using archived reference coordinates and a horizontal cubic interpolation (OpenCV INTER_CUBIC) maps the recovered crop to W = round(35.5 × s) columns. Longitudinal resolution is unchanged. N = round(80 × s) determines the number of analyzed rows. R04–R05 use verified archived inputs; the geometry-recovery routine is specific to the documented R01–R03 acquisition set, not a general-purpose automatic calibration algorithm.

The reference geometry is not an independent certification of the soil-surface datum or vertical depth. Preserve the original masks and image resolutions.

Implementation: `experimental/geometry_35p5.py`, `experimental/cp108_cli.py`.

## 3. Random Forest (RF)

The frozen RF comprises 300 trees and 14 single-precision pixel descriptors, in the exact source order:

| Position | Predictor |
|---:|---|
| 1–3 | R, G, B normalized to [0, 1] |
| 4 | Grayscale intensity |
| 5–7 | OpenCV uint8 CIELAB L, a, b normalized by 255 |
| 8–10 | OpenCV HSV H/179, S/255, V/255 |
| 11 | Sobel gradient of grayscale intensity |
| 12–13 | Local grayscale standard deviations, reflect boundary |
| 14 | Frangi bright-ridge response |

The standard-deviation kernels are odd integers obtained from round(0.10s) and round(0.30s), with minimum sizes 3 and 5, respectively. The Frangi scales are 0.15, 0.30, 0.60 and 1.00 mm converted to pixels, with a minimum sigma of 0.5 px; bright ridges are selected.

Original development comprised 32,979 labeled pixels (13,757 root and 19,222 background), in 12 regions from R01–R03. Nine photometric conditions yielded 296,811 correlated records; these are not independent observations. Hyperparameters: max_features='sqrt', min_samples_leaf=5, class_weight='balanced', random_state=20260916, n_jobs=-1.

In the CP131 route, feature arrays and RF inference for R01–R03 span the entire rectified image before domain restriction. Probabilities of class 1 are evaluated in 150-row batches. The primary quantization policy is

```text
q = uint16(truncate(clip(p_float64 × 65535, 0, 65535)))
M_RF = q[0:N, :] >= 32768
```

The diagnostic float32 alternative is not the article's primary mask. An earlier serializable RF estimator was recovered from preserved components without retraining; the compatibility warning from serialization in scikit-learn 1.6.1 to loading in 1.8.0 remains part of the documented provenance. A recovered estimator is not claimed to be the original serialized file.

Implementation: `features.py`, `constants.py`, `experimental/e02_inference.py`, `segmentation.py`.

## 4. Experimental Extra Trees E02

E02 means the frozen experimental classification workflow, not a newly trained model. The 23 predictors are computed in float32: three RGB components, normalized Lab a and b, HSV saturation and grayscale; two local descriptors (contrast and standard deviation) for each of 5, 15 and 31 px windows; two Hessian-derived ridge descriptors (bright-ridge response and eigenvalue ratio) for each of 1, 2 and 4 px Gaussian scales; and four RF-derived descriptors (binary RF, signed distance clipped to ±12 px/12, local RF mean in 5 and 15 px windows).

Five pre-existing ExtraTreesClassifier estimators, each with 100 trees, max_depth=9, min_samples_leaf=5, max_features='sqrt' and random_state=20261124, correspond to exclusion of one paired rizotron. E02 uses the model and frozen threshold for the held-out pair.

| Pair | Threshold |
|---|---:|
| R01 | 0.275 |
| R02 | 0.225 |
| R03 | 0.200 |
| R04 | 0.275 |
| R05 | 0.250 |

The development reference comprised 1,500 stratified points (25 per each of 60 strata); 1,392 had defined root/soil labels and were eligible for fitting; 108 were indeterminate. Threshold candidates ranged from 0.10 to 0.90 in increments of 0.025, selected by the nested procedure using balanced error among admissible candidates. The original RF development included R01–R03; the assessment does not constitute an independent validation of the entire RF–E02 chain.

Within the N-row domain, E02 computes descriptors in 256-row windows and a clipped 48-pixel contextual halo. Frozen reference inference uses one processing thread; model probabilities are stored as float64 and thresholded using p >= t_pair.

Implementation: `experimental/e02_features.py`, `experimental/e02_models.py`, `experimental/e02_inference.py`.

## 5. Digital root-signal phenotypes

For binary mask M, let n_y denote the count of root pixels in row y, and P = sum(n_y). Occupancy (%) = 100P/(N×W). For quantile a = 0.50 or 0.95, let y_a be the first zero-indexed row whose cumulative sum reaches aP. D_a = (y_a + 0.5)/s cm. Empty root-signal masks or invalid scales do not produce valid depth quantiles.

Occupancy is a digital area fraction, not root biomass or volumetric density. D50 and D95 are nominal image-plane coordinates, not directly measured maximum depth.

Implementation: `phenotype.py`, `experimental/e02.py`.

## 6. Centerline RC2 ALL8: projected trajectory length

The analysis mask is divided into eight independent nominal 10-cm bands with rounded row boundaries, the last ending at the mask bottom. Each band is skeletonized independently using scikit-image. ALL8 constructs the full eight-neighbor graph; the Bridge alternative removes diagonal edges where an intermediate orthogonal skeleton neighbor exists.

Paths are traced from structural nodes (degree different from 2) and remaining closed loops, marking each undirected edge as visited in both directions. Path polylines are simplified with Ramer–Douglas–Peucker epsilon = 0.75 px. Length is the sum of Euclidean distances between consecutive simplified vertices. For each chamber, sum the band lengths in pixels divided by s and 100 to obtain meters. ALL8 is a verified reconstruction compatible with the archived reference behavior, not a claim of executable identity.

The primary article length uses E02–ALL8. The historical generic RF path is maintained for provenance; its prior benchmark values are not CP131 results. This estimator does not recover occluded roots or independently identify anatomical root axes; band boundaries and skeleton topology are part of the method. Graph traversal order is preserved by the implementation; equivalence across arbitrary runtimes must not be presumed.

Implementation: `centerline.py`, `experimental/e02.py`, `configs/centerline_rc2.json`.

## 7. Computational verification and scope

| Check | Result |
|---|---|
| Geometry/RF/E02 reference comparisons | 22/22 combined: 18 on macOS arm64 (R01–R03), 4 E02 comparisons on Colab Linux x86_64 (R04–R05) |
| E02 probability maximum discrepancy | 6.66 × 10⁻¹⁶ (criterion 10⁻¹⁴) |
| RF | Six quantized probability maps and masks pixel-exact against archived references |
| Archived E02 point decisions | 1,500/1,500; max probability difference 4.44 × 10⁻¹⁶, criterion 10⁻¹² |
| Centerline band checks | 160/160, 80 ALL8 and 80 Bridge within the same reference runtime |
| ALL8 chamber length | Maximum absolute discrepancy approximately 0.0107 mm versus the ten archived chamber totals |

The combined 22 tests do not establish complete equivalence on a single platform. Numerical differences between platforms and the alternate quantization route are retained as documented limitations. The independent legacy regression route in V04 is not CP131 article evidence and must not be conflated with it. No models were retrained for these verifications.

## 8. Local performance and external-tool benchmark

Six reference regions in four chambers from two paired rizotrons were assessed retrospectively. The principal Centerline RC2 ALL8 length comparison against Fiji is separate from the subsequent RVE benchmark.

| Model | Dice (%) | clDice (%) | MAPE ALL8 (%) |
|---|---:|---:|---:|
| RF | 54.80 | 56.00 | 69.98 |
| E02 | 61.64 | 65.83 | 33.50 |

For the supplementary comparison, four frozen RootPainter 0.3.0 models trained on chicory (Cichorium intybus L.) were evaluated on the same six RGB regions. Source commit: a24b2c0eeda481ab71362c2efa128e936977fa47; [published weights](https://doi.org/10.5281/zenodo.3754046). The route uses reflection padding, 572/500-pixel input/output windows and p > 0.5, then crops to original dimensions; no resizing, test-time augmentation, ensembling or retraining. In contrast, RF/E02 use camera-image context.

RVE [version 2.0.3](https://doi.org/10.5281/zenodo.5121845) measured 42 binary masks, including six Fiji reference masks. Input root signal was black on white, Broken roots mode, intensity threshold 128, no inversion, filtering, smoothing or pruning; length in pixels was converted with the respective scale. All 42 exported root domains and root-pixel counts matched their input. Each MAPE is relative to the length calculated by RVE on the corresponding Fiji mask, not an anatomical measurement.

| Model | Precision (%) | Sensitivity (%) | Dice (%) | IoU (%) | clDice (%) | MAPE RVE (%) | Signed RVE error (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| RF | 46.47 | 68.36 | 54.80 | 38.13 | 56.00 | 56.09 | 53.95 |
| E02 | 59.35 | 67.53 | 61.64 | 44.82 | 65.83 | 29.05 | -1.24 |
| towers_a_dense | 69.19 | 21.39 | 31.51 | 19.27 | 30.90 | 78.65 | -78.65 |
| towers_a_corrective | 69.89 | 16.65 | 26.18 | 15.37 | 27.61 | 79.89 | -79.89 |
| towers_b_dense | 62.94 | 20.85 | 30.30 | 18.24 | 29.91 | 80.89 | -80.89 |
| towers_b_corrective | 40.87 | 40.23 | 37.58 | 23.40 | 45.74 | 50.36 | -50.36 |

All values are arithmetic means across the six regions. Precision, sensitivity, Dice and IoU derive from pixel confusion matrices; clDice is the harmonic mean of the fraction of the predicted skeleton inside the reference mask and the fraction of the reference skeleton inside the predicted mask. MAPE is the mean of absolute regional relative length errors multiplied by 100; signed error retains the sign. All 36 segmentation comparisons and 42 RVE lengths were independently checked. The clDice recalculation using scikit-image 0.25.2 had a maximum discrepancy of 1.42 × 10⁻¹⁴ percentage points. The comparison is descriptive, local and retrospective: regions are not independent biological replicates, and the methods differ in training domain and inference context.
