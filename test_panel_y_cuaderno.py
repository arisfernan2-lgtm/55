import json, pathlib, re, shutil, subprocess, pytest
ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_el_cuaderno_generado_compila_y_tiene_todo_src(tmp_path):
    import build_notebook
    nb = build_notebook.construir(tmp_path / "n.ipynb"); codigo = [c for c in nb["cells"] if c["cell_type"] == "code"]
    assert len(codigo) == len(list((ROOT / "src").glob("[0-9][0-9]_*.py")))
    for c in codigo:
        compile("\n".join(l for l in "".join(c["source"]).split("\n") if not l.lstrip().startswith(("!", "%"))), "celda", "exec")


@pytest.mark.skipif(shutil.which("node") is None, reason="node no instalado")
def test_el_javascript_del_panel_es_valido(tmp_path):
    s = (ROOT / "panel" / "dashboard_tpl.html").read_text(encoding="utf-8"); js = "\n".join(re.findall(r"<script>(.*?)</script>", s, re.S)); (tmp_path / "p.js").write_text(js, encoding="utf-8")
    r = subprocess.run(["node", "--check", str(tmp_path / "p.js")], capture_output=True, text=True); assert r.returncode == 0, r.stderr
