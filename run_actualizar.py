"""Ejecuta 'Actualizar todo' (src/55_actualizar_todo.py, la celda 29 del cuaderno) sin Colab y deja el panel listo en site/.
Uso local o en GitHub Actions:  python run_actualizar.py
Variables de entorno: API_KEY_FD (football-data.org), API_KEY_ODDS (the-odds-api.com, opcional)."""
import json, os, sys, types, builtins, pathlib, re, traceback

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def cargar_motor():
    """Carga el motor desde src/ (todos los módulos anteriores a 'Actualizar todo')."""
    import tipster_loader
    os.chdir(ROOT)
    for d in ("data", "site"):
        (ROOT / d).mkdir(exist_ok=True)
    ns, final = tipster_loader.cargar()
    ns["BOLETOS_CFG"]["ruta"] = str(ROOT / "data" / "boletos.json")      # registro, CLV y cachés se guardan en data/ (se versiona en el repo)
    ns["DB_PATH"] = str(ROOT / "data" / "cache_tipster.db")
    ns["montar_drive"] = lambda ruta=None: None
    exp = ns["export_dashboard_v4"]
    def _exp(a, c=None, path=None):
        ruta = str(ROOT / "site" / "dashboard_v4_data.json"); r = exp(a, c, ruta)
        try:   # estadísticas por jugador de ESPN (data/espn_resumen.json), si existen; si fallan, el panel sale igual
            rj = ROOT / "data" / "espn_resumen.json"
            if rj.exists():
                d = json.load(open(ruta, encoding="utf-8")); d["jugadores"] = json.load(open(rj, encoding="utf-8"))
                ro = ROOT / "data" / "obs_resumen.json"
                if ro.exists():
                    d["jugadores_obs"] = json.load(open(ro, encoding="utf-8"))
                json.dump(d, open(ruta, "w", encoding="utf-8"), ensure_ascii=False)
        except Exception as e:
            print("⚠ jugadores ESPN no agregados:", e)
        try:   # fueras de juego por equipo (observación); si falla, el panel sale igual
            rf = ROOT / "data" / "espn_futbol.json"
            if rf.exists():
                sys.path.insert(0, str(ROOT / "espn")); import fuera_juego as _FJ
                fj = _FJ.construir(str(rf))
                if fj:
                    d = json.load(open(ruta, encoding="utf-8")); d["fuera_juego"] = fj
                    json.dump(d, open(ruta, "w", encoding="utf-8"), ensure_ascii=False)
                import tendencias as _TD
                td = _TD.construir(str(rf)); d = json.load(open(ruta, encoding="utf-8")); d["rachas"] = td
                re_ = ROOT / "data" / "escudos.json"
                if re_.exists(): d["escudos"] = json.load(open(re_, encoding="utf-8"))
                json.dump(d, open(ruta, "w", encoding="utf-8"), ensure_ascii=False)
        except Exception as e:
            print("⚠ fuera de juego / rachas no agregados:", e)
        return r
    ns["export_dashboard_v4"] = _exp
    ns["_celda_final"] = final
    return ns


def _limpio(src):
    return "\n".join(l for l in src.split("\n") if not l.lstrip().startswith(("!", "%")))


def ejecutar(ns):
    exec(compile(_limpio(ns["_celda_final"]), "actualizar_todo", "exec"), ns)
    return ns.get("_estado", [])


def resumen_md(estado):
    f = ["## Actualizar todo", "", "| Paso | Estado | Detalle |", "|---|---|---|"]
    f += [f"| {n} | {'✅' if e == 'OK' else '❌'} | {d} |" for n, e, d in estado]
    return "\n".join(f)


def main():
    if not os.environ.get("API_KEY_FD"):
        print("⚠ Falta API_KEY_FD (secret de GitHub): sin ella no hay calendario de football-data.org.")
    ns = cargar_motor()
    try:
        estado = ejecutar(ns)
    except Exception:
        traceback.print_exc()
        estado = ns.get("_estado", [])
        _escribir_resumen(estado, "\n\n**La corrida se detuvo en un paso crítico (ver log).**")
        sys.exit(1)
    _escribir_resumen(estado, "")
    import build_site
    build_site.main()
    if any(e != "OK" for _, e, _ in estado):
        print("Aviso: algunos pasos no críticos fallaron (ver resumen); el panel se publicó con lo que sí salió.")


def _escribir_resumen(estado, extra):
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as f:
            f.write(resumen_md(estado) + extra + "\n")


if __name__ == "__main__":
    main()
