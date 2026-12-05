"""Carga el motor desde src/ (un archivo por celda del cuaderno, en orden) en un solo espacio de nombres.
Es la misma lógica que ejecutar las celdas del cuaderno una tras otra, pero con archivos .py normales (se pueden versionar, revisar y probar)."""
import builtins, os, pathlib, sys, types

ROOT = pathlib.Path(__file__).resolve().parent
SRC = ROOT / "src"
MARCA_FINAL = "CELDA 29 — ACTUALIZAR"


def shim_colab():
    """El motor usa google.colab (descargas, Drive, tablas): fuera de Colab no hacen nada."""
    g = types.ModuleType("google"); c = types.ModuleType("google.colab")
    c.files = types.SimpleNamespace(download=lambda *a, **k: None, upload=lambda *a, **k: {})
    c.drive = types.SimpleNamespace(mount=lambda *a, **k: None)
    c.data_table = types.SimpleNamespace(enable_dataframe_formatter=lambda: None, disable_dataframe_formatter=lambda: None)
    g.colab = c; sys.modules.setdefault("google", g); sys.modules["google.colab"] = c
    builtins.display = lambda x=None, *a, **k: print(x)


def limpio(src):
    """Quita las líneas de Jupyter (!pip, %magic) que no son Python."""
    return "\n".join(l for l in src.split("\n") if not l.lstrip().startswith(("!", "%")))


def archivos():
    return sorted(SRC.glob("[0-9][0-9]_*.py"))


def cargar(ns=None, shim=True, hasta=None):
    """Ejecuta todos los módulos anteriores a 'Actualizar todo' (o hasta el prefijo numérico `hasta`). Devuelve (namespace, texto de la celda final)."""
    if shim:
        shim_colab()
    ns = {"__name__": "__main__"} if ns is None else ns; final = None
    for f in archivos():
        t = f.read_text(encoding="utf-8")
        if MARCA_FINAL in t:
            final = t; break
        if "# SOLO_COLAB" in t:
            continue                                    # celdas que solo se usan a mano en Colab
        if hasta is not None and f.name[:2] > hasta:
            break
        exec(compile(limpio(t), str(f), "exec"), ns)
    return ns, final
