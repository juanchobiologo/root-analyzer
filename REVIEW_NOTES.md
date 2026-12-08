# CP131 — historical technical release review (V07)

The V07 tree was a **private review candidate** for a possible public repository. The editorial candidate version is 1.0.0rc2. The initial private V06 commit is retained unchanged in Git history. No rights, public release tag, or DOI are implied.

The frozen V04 and V05 audit packages remain intact. In this derived tree four modules have limited changes: neutral operational identifiers, comment labels, fixed archived reference column counts exactly equivalent to the original guard, and explicit access to authorized reference tables. Sixteen implementation modules are byte-identical. The mathematical operations, fitted model artifacts, features, thresholds, primary geometry and metrics are unchanged. Eleven archived reference tables have been withheld without altering their original data. No model was retrained.

The adapted private regression suite passed 96 tests (32 evidence-dependent or slow tests excluded); four public synthetic contract tests passed both from source and from the installed wheel. These checks were performed under CPython 3.13.5 with hash-verified dependencies and do not replace the archived reference-platform checks.

At the time of V07 review, publication was blocked pending confirmation of distribution rights and licensing. The author has identified Juan Espinosa González as software developer. Public access to the code alone cannot guarantee complete reproduction of the study without authorized evidence assets.

The editorial revision corrects descriptions and private-only references, and replaces an obsolete historical benchmark in the Centerline output warning with a reference to the CP131 method. Release identifiers and version markers change accordingly; numerical logic, model hashes and thresholds do not change.

For version 1.0.0, the author approved MIT for source code and reasonable-request access for separate research assets. See LICENSE and docs/MODEL_AVAILABILITY.md. Only release metadata and documentation have changed; this note records the earlier tests, not a new platform-equivalence experiment.
