# Root Analyzer | RAIZOTRON-COLPOS

Scientific software for two-dimensional digital root phenotyping in soil-grown plants imaged through a dual-chamber rhizotron observation plane.

**Scientific source distribution:** CP131, version 1.0.0, derived from frozen V04. This version identifies the code and documentation; it does not imply a DOI or public availability of research assets.

## Scientific workflow

The article reports a nominal image width of 35.5 cm and a longitudinal analysis domain of 0–80 cm. The computational workflow comprises the frozen Random Forest (RF), the experimental Extra Trees E02 module, digital root-signal occupancy and depth-distribution indicators, and the Centerline RC2 ALL8 estimator of projected trajectory length.

```mermaid
flowchart TD
    A["Calibrated RGB image"] --> B["Horizontal rectification"]
    B --> C["RF pixel classification"]
    C --> D["Nominal 0–80 cm domain"]
    D --> E["Experimental E02 classification"]
    D --> F["Digital mask"]
    E --> F["Digital mask"]
    F --> G["Occupancy, D50 and D95"]
    F --> H["Centerline RC2 ALL8"]
```

For the experimental dataset, six chambers were processed from recovered geometry; four chambers use verified archived inputs and outputs. E02 is evaluated as an experimental configuration, not an approved replacement for the historical RF chain. The inherited legacy verification workflow is independent of the CP131 article configuration; its outputs must not be substituted for CP131.

## Documentation

- [Scientific algorithm and computational verification](docs/SCIENTIFIC_METHOD.md): geometry, feature vectors, inference, projected length and scope.
- The implementation is the existing V04 software, not a newly trained algorithm. No training or mutation of frozen scientific sources is required to use the documented inference route.
- This distribution includes `src/raizotron`, `src/raizotron/experimental`, `configs`, `requirements`, `tests` and scientific documentation. Archived verification tools, source snapshots, reference tables, models and images remain in the private evidence collection. See [model and evidence availability](docs/MODEL_AVAILABILITY.md).

## Installation and reproducibility

The original package provides hash-locked runtime and test dependencies for Linux x86_64, CPython 3.13. The original reference lock was verified with CPython 3.13.18; the earlier software derivative was additionally tested with 3.13.5. The lock does not establish numerical equivalence on arbitrary platforms.

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip download --only-binary=:all: -d wheelhouse -r requirements/requirements-lock-linux-x86_64-cp313.txt
.venv/bin/python -m pip install --no-index --find-links wheelhouse --require-hashes -r requirements/requirements-lock-linux-x86_64-cp313.txt
.venv/bin/python -m pip install --no-deps .
```

These commands are intended for the source distribution under the MIT license. The build backend must be installed or obtained in the build environment; the runtime lock does not pin build dependencies. The serialized model files and image evidence are separate assets and are available upon reasonable request to the corresponding author and applicable permissions. Load only trusted, hash-verified model files.

## Interpretation and citation

Root Analyzer estimates visible digital root signal and projected trajectories, not anatomical total root length or independently calibrated vertical soil depth. The evaluation is local and retrospective. The RootPainter/RhizoVision Explorer comparison is a separate descriptive benchmark, not a universal ranking of algorithms and not an external biological validation.

Software developer: Juan Espinosa González (GitHub: juanchobiologo). Scientific article authorship and affiliations are recorded separately in the manuscript. The source code is licensed under MIT (see LICENSE). The license does not cover separately held model files, research data, images, or third-party assets.

### Authorized archived evidence

The source distribution excludes historical reference tables and experimental assets. The original private distribution is preserved. Reference-only commands require an authorized evidence directory via RAIZOTRON_DATA_DIR. The nominal 35.5-cm CP131 inference routes require the authorized RGB/reference and model artifacts described in the scientific method.

For the reviewed neutral batch interface, the nominal mode is NOMINAL_80CM; the exploratory mode is EXPLORATORY_RELATIVE. These are administrative interface labels, not model changes. The original interface remains in the private V05 candidate.

### CP131 command examples

Use authorized artifacts and new output paths. Geometry recovery applies only to the documented R01–R03 cameras.

```bash
python -m raizotron.experimental.cp108_cli geometry --raw raw.png --reference archived_reference.png --camera R01_T1 --out rectified_35p5.png
python -m raizotron.experimental.cp108_cli rf --rgb rectified_35p5.png --camera R01_T1 --model authorized_rf.joblib --out-dir results_R01_T1
python -m raizotron.experimental.cp108_cli e02 --rgb rectified_35p5.png --rf-mask results_R01_T1/RF_MASK.png --camera R01_T1 --e01 authorized_e01.zip --out-dir results_R01_T1
raizotron phenotype --mask results_R01_T1/E02_MASK.png --ppcm 44.17619047619047 --out phenotype_R01_T1 --centerline step44d_all8_reconstruction
```

The scale shown is specific to the documented R01 pair, not a general calibration or a recommended value for new images. For other cameras use the verified scale. Archived source data and serialized models are not included in this repository. The input paths are placeholders for separately authorized, hash-verified assets; see the availability document above. The CP131 RF route differs from the historical generic `raizotron segment` route. The latter must not be substituted for CP131.

Run the synthetic contract tests without experimental evidence:

```bash
.venv/bin/python -m pip install --require-hashes -r requirements/requirements-test-lock-linux-x86_64-cp313.txt
.venv/bin/python -m pytest tests/test_public_contract.py
```
