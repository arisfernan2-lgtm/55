import os, pathlib, sys, tempfile
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tests"))


@pytest.fixture(scope="session")
def motor():
    """Todo el motor cargado desde src/ (sin red). Se comparte entre pruebas: las que cambian configuración deben restaurarla."""
    import tipster_loader
    ns, final = tipster_loader.cargar()
    ns["BOLETOS_CFG"]["ruta"] = os.path.join(tempfile.mkdtemp(), "boletos.json")
    ns["_final"] = final
    return ns


def modulo(nombre, **extra):
    """Carga un solo módulo de src/ en un espacio de nombres mínimo (para pruebas rápidas y aisladas)."""
    import io, json, numpy as np, pandas as pd
    from datetime import datetime
    ns = dict(io=io, np=np, pd=pd, json=json, os=os, datetime=datetime, BOLETOS_CFG={"ruta": os.path.join(tempfile.mkdtemp(), "b.json")}, FDUK_LEAGUES={"I1": "Serie A"}); ns.update(extra)
    f = next((ROOT / "src").glob(f"*{nombre}*.py")); exec(compile(f.read_text(encoding="utf-8"), str(f), "exec"), ns); return ns
