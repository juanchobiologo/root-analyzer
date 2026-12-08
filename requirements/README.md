# Dependency specification

| File | Purpose |
|---|---|
| `requirements-observed.txt` | Eight directly used packages with reference versions. |
| `requirements-lock-linux-x86_64-cp313.txt` | Hash-locked runtime wheels for Linux x86_64 and CPython 3.13; originally verified with CPython 3.13.18. |
| `requirements-test-lock-linux-x86_64-cp313.txt` | Hash-locked test dependencies. |

For another runtime/platform, construct a suitable lock and verify numerical equivalence against authorized reference outputs. The archived full-chain verification suite is not distributed here. Public synthetic tests do not require evidence or trained models. Build dependencies are separate from these runtime/test locks.
