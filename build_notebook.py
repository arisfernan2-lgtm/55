"""Genera el cuaderno de Colab a partir de src/ (la fuente de verdad).
  python build_notebook.py                              → Tipster_55.ipynb (sin claves)
  python build_notebook.py --credenciales MI_CUADERNO   → copia tu celda de configuración (claves) y tu clave de API-Football de tu cuaderno actual"""
import argparse, json, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent


def construir(salida, credenciales=None):
    meta = json.load(open(ROOT / "docs" / "notebook_meta.json", encoding="utf-8"))
    base = json.load(open(credenciales, encoding="utf-8")) if credenciales else None
    cfg_base = apif_key = None
    if base:
        for c in base["cells"]:
            t = "".join(c["source"])
            if c["cell_type"] == "code" and "CELDA 1 — CONFIGURACIÓN" in t:
                cfg_base = t
            m = re.search(r'APIFOOTBALL_KEY"\) or "([^"]+)"', t)
            if m:
                apif_key = m.group(1)
    archivos = sorted((ROOT / "src").glob("[0-9][0-9]_*.py")); cells = []; md = meta["markdown"]
    for k, f in enumerate(archivos):
        for m in md:
            if m["antes_de"] == k:
                cells.append({"cell_type": "markdown", "metadata": {}, "source": m["source"].splitlines(True)})
        t = f.read_text(encoding="utf-8")
        if cfg_base and "CELDA 1 — CONFIGURACIÓN" in t:
            t = cfg_base
        if apif_key and 'APIFOOTBALL_KEY") or ""' in t:
            t = t.replace('APIFOOTBALL_KEY") or ""', f'APIFOOTBALL_KEY") or "{apif_key}"')
        cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": t.rstrip("\n").splitlines(True)})
    nb = {"cells": cells, "metadata": meta["metadata"], "nbformat": meta["nbformat"], "nbformat_minor": meta["nbformat_minor"]}
    json.dump(nb, open(salida, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return nb


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--salida", default="Tipster_55.ipynb"); ap.add_argument("--credenciales")
    a = ap.parse_args(); n = construir(a.salida, a.credenciales); print(f"✔ {a.salida}: {len(n['cells'])} celdas")
