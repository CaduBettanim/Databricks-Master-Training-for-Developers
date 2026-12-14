"""Confere, sem workspace, que cada cola do guia da trilha 01 é idêntica à de patches.py.

    python3 tests/e2e/check_guia.py
"""
import glob
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import patches  # noqa: E402

TRILHA = os.path.join(AQUI, "..", "..", "01 - Data Engineering")
guia = "\n".join(open(f).read() for f in sorted(glob.glob(os.path.join(TRILHA, "1.*.md"))))
erros = 0
for nome in [n for n in dir(patches) if n.startswith("E") and n.endswith("PARA")]:
    falta = [l for l in getattr(patches, nome).strip("\n").splitlines() if l.strip() and l not in guia]
    erros += bool(falta)
    print(("ok    " if not falta else "FALTA "), nome, falta[:2])
sys.exit(1 if erros else 0)
