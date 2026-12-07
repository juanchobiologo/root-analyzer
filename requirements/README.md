# Requisitos

| Archivo | Uso |
|---|---|
| `requirements-observed.txt` | Las 8 dependencias directas con las versiones exactas del runtime RC5 observado. Sirve para cualquier plataforma (por ejemplo, Colab), sin garantía criptográfica. |
| `requirements-lock-linux-x86_64-cp313.txt` | Lock completo de ejecución: 17 ruedas, transitivas incluidas, cada una con SHA-256. Certificado el 2026-12-05 en Linux x86_64 con CPython 3.13.18 mediante `pip install --no-index --require-hashes` y `pip check`. |
| `requirements-test-lock-linux-x86_64-cp313.txt` | Lock de pytest 9.0.2 y sus dependencias (5 ruedas). |

Las ruedas de otra plataforma tienen otros SHA-256. Fuera de Linux x86_64/CPython 3.13 hay que regenerar el lock y volver a demostrar la equivalencia con `tools/verify_full_chain.py`.
