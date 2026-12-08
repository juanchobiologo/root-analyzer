# Model and evidence availability

The source distribution is separate from the trained estimators and original study evidence. No estimation model is retrained. All model deserialization must follow the SHA-256 checks in the implementation. The verified original assets are retained in the controlled research archive; no public access or redistribution rights are asserted by this candidate.

| Artifact | Role | SHA-256 |
|---|---|---|
| RF reconstructed estimator, `V4_0B_RECONSTRUCTED_NOT_CANONICAL.joblib` | Frozen recovered RF estimator (164,747,025 bytes in the research archive); original estimator serialization not recovered | `ea7cbf69551fa89f4a4f8307c4263ed8ac1a4c4575dd735b00fa4c75173065a1` |
| E01 archive | Five frozen held-out-pair Extra Trees estimators, model parameters, model manifest and archived evidence; required by the frozen E02 loader | `1cd5eb1938a8059f44b43b1e816a4da11ca3247ec6a205deadfaf9395d283200` |
| CP059 archive | Optional archived-point decision replay, not needed for image inference | `5af16ba52f43ce2314babe1afd31cb8fabaee37a788b6cddfd4ac020cd41bdc0` |

The research archive metadata SHA-256 values matched all three expected identifiers on 7 December 2026. Individual E02 estimator digests and validation gates are specified in `src/raizotron/experimental/e02_models.py`. Because the E01 archive also contains archived feature records, models must not be assumed to be freely redistributable with the entire archive. The existing implementation requires the original unmodified E01 archive, not a repackaged ZIP. Requests for access to authorized original assets should be directed to the corresponding author; the conditions of distribution are pending author confirmation. No public model download is promised. A separately deposited, verified model distribution would require a documented integrity-compatible loading route and repeat verification.

The large RF model is unsuitable for an ordinary GitHub source file. A controlled archive or a suitable research-data repository is the preferred future distribution channel. The software license, when selected, must explicitly distinguish source code from research models, data and third-party assets.
