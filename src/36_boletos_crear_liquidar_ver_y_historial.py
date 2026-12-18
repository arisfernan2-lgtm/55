# ══════════════════════════════════════════════════════════════════════════
# CELDA 47 — BOLETOS: crear, liquidar, ver y historial
# ══════════════════════════════════════════════════════════════════════════
def _buscar_partido(analisis, q):
    qn = _n(q); res = [m for m in analisis.get("matches", []) if qn in _n(m["partido"]) or qn == _n(m["id"])]
    if not res:
        raise ValueError(f"No encuentro el partido '{q}' en el análisis. Escribe parte del nombre de uno de los equipos (ej. 'Newcastle').")
    if len(res) > 1:
        raise ValueError(f"'{q}' coincide con varios partidos: {[m['partido'] for m in res]}. Sé más específico.")
    return res[0]

def _cumple_goles(spec, i, j):
    """¿El marcador local i - visitante j cumple la línea? None si la línea no depende solo de los goles."""
    t = spec.get("tipo")
    if t == "resultado":
        return {"1": i > j, "X": i == j, "2": i < j}.get(spec.get("res"))
    if t == "btts":
        return (i > 0 and j > 0) == bool(spec.get("si", True))
    if t == "total" and spec.get("stat") == "goles":
        v = {"total": i + j, "local": i, "visitante": j}.get(spec.get("ambito"))
        if v is None:
            return None
        return v > spec["linea"] if spec.get("op") == "over" else v < spec["linea"]
    return None

def prob_conjunta_partido(mm, specs):
    """Probabilidad de que se cumplan A LA VEZ varias líneas de goles del MISMO partido, sumando la matriz de marcadores Dixon-Coles
    (no multiplicando: 'local gana' y 'más de 1.5 goles' no son independientes). None si alguna línea no es de goles."""
    lh, la, rho = mm.get("lambda_local"), mm.get("lambda_visit"), mm.get("rho", 0.0)
    if lh is None or la is None:
        return None
    M = score_matrices([lh], [la], [rho or 0.0])[0]; tot = 0.0
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            r = [_cumple_goles(sp, i, j) for sp in specs]
            if any(x is None for x in r):
                return None
            tot += M[i, j] if all(r) else 0.0
    return float(tot)

def prob_conjunta_boleto(L, analisis):
    """Producto entre partidos distintos (independientes) × probabilidad conjunta exacta dentro de cada partido cuando son líneas de goles."""
    grupos = {}
    for x in L:
        grupos.setdefault(x["match_id"], []).append(x)
    pr = 1.0
    for g in grupos.values():
        pj = None
        if len(g) > 1:
            try:
                pj = prob_conjunta_partido(_buscar_partido(analisis, g[0]["partido"]), [x["spec"] for x in g])
            except Exception:
                pj = None
        if pj is None:
            ps = [x["prob_modelo"] for x in g]
            if any(v is None for v in ps):
                return None
            pj = float(np.prod(ps))
        pr *= pj
    return pr

def nuevo_boleto(analisis: dict, lineas: list, nombre="", stake=0.0, tipo="combinada", cuota_total=None, casa=""):
    """
    lineas = [(partido, línea, cuota), ...]   ej: ("Newcastle", "o2.5", 1.85), ("Newcastle", "corners o9.5", 1.90)
    tipo = "combinada" (una sola apuesta, deben cumplirse todas; stake total) o "simples" (cada línea es su propia apuesta con ese stake).
    cuota_total: si tu casa te da una cuota distinta al producto (suele bajarla en combinaciones del mismo partido), ponla aquí.
    """
    db = _cargar(); L = []
    for q, txt, cuota in lineas:
        mm = _buscar_partido(analisis, q); spec = leer_linea(txt)
        if not (cuota and cuota > 1):
            raise ValueError(f"Falta la cuota de '{txt}' en {mm['partido']} (tiene que ser > 1).")
        p = prob_modelo_linea(spec, mm)
        L.append({"match_id": mm["id"], "fecha": mm["fecha"], "hora": mm.get("hora", ""), "partido": mm["partido"], "local": mm["local"], "visitante": mm["visitante"],
                  "liga": mm["liga"], "spec": spec, "texto": describir(spec, mm["local"], mm["visitante"]), "cuota": float(cuota),
                  "prob_modelo": None if p is None else round(float(p), 4), "resultado": None, "detalle": ""})
    prod = float(np.prod([x["cuota"] for x in L]))
    b = {"id": db["siguiente_id"], "nombre": nombre or f"Boleto {db['siguiente_id']}", "creado": datetime.now().strftime("%Y-%m-%d %H:%M"), "tipo": tipo,
         "casa": casa, "stake": float(stake), "cuota_total": float(cuota_total) if cuota_total else prod, "lineas": L, "estado": "PENDIENTE", "ganancia": None}
    try:
        b["prob_conjunta"] = None if tipo != "combinada" else prob_conjunta_boleto(L, analisis)
    except Exception:
        b["prob_conjunta"] = None
    db["boletos"].append(b); db["siguiente_id"] += 1; _guardar(db)
    probs = [x["prob_modelo"] for x in L]
    if tipo == "combinada" and all(p is not None for p in probs):
        pm = float(np.prod(probs))
        if b.get("prob_conjunta") is not None:
            pm = float(b["prob_conjunta"])
        print(f"🎫 Boleto #{b['id']} guardado. Cuota total {b['cuota_total']:.2f}. Probabilidad del modelo si las líneas fueran independientes: {pm*100:.1f}% "
              f"(cuota justa {1/pm:.2f}). OJO: líneas del mismo partido están correlacionadas, es solo una referencia.")
    else:
        print(f"🎫 Boleto #{b['id']} guardado ({len(L)} líneas).")
    return b["id"]

def _fila(hist, ucl, l):
    f = pd.Timestamp(l["fecha"], tz="UTC")
    g = hist[(hist["home"] == l["local"]) & (hist["away"] == l["visitante"])]
    if len(g):
        d = g.assign(_d=(g["date"].dt.tz_convert("UTC").dt.normalize() - f).abs()).sort_values("_d")
        if d.iloc[0]["_d"] <= pd.Timedelta(days=1):
            r = d.iloc[0].to_dict(); r["goles_h"], r["goles_a"] = r.get("goals_h"), r.get("goals_a")
            return r
    if ucl is not None and len(ucl):
        u = ucl[(ucl["home"] == l["local"]) & (ucl["away"] == l["visitante"]) & ((ucl["date"].dt.normalize() - f).abs() <= pd.Timedelta(days=1))].dropna(subset=["goals_h", "goals_a"])
        if len(u):
            r = u.iloc[0]; return {"goles_h": r["goals_h"], "goles_a": r["goals_a"]}
    return None

def liquidar_boletos(hist: pd.DataFrame, usar_champions=True):
    """Revisa todos los boletos con líneas pendientes: marca cada línea (✔/✘/anulada) y decide el boleto. Guarda los cambios."""
    db = _cargar(); ucl = None
    if usar_champions:
        try:
            ucl = completar_ucl_con_fd(alinear_nombres_ucl(fetch_ucl_raw(), hist))
        except Exception as e:
            print(f"  ⚠️ Champions no disponible: {e}")
    cambios = 0
    for b in db["boletos"]:
        for l in b["lineas"]:
            if l["resultado"] is not None:
                continue
            r = _fila(hist, ucl, l)
            if r is None:
                continue
            res, det = evaluar_linea(l["spec"], r)
            l["detalle"] = det
            if res is not None:
                l["resultado"] = res; cambios += 1
        _decidir(b)
    _guardar(db)
    print(f" 🔄 {cambios} líneas liquidadas")
    return db

def _decidir(b):
    L = b["lineas"]; st = b["stake"]
    if b["tipo"] == "simples":
        cer = [x for x in L if x["resultado"] is not None]
        g = sum(st * (x["cuota"] - 1) if x["resultado"] == 1 else (-st if x["resultado"] == 0 else 0.0) for x in cer)
        b["ganancia"] = g if cer else None
        b["estado"] = "PENDIENTE" if len(cer) < len(L) else ("GANADO" if g > 0 else "PERDIDO" if g < 0 else "ANULADO")
        return
    if any(x["resultado"] == 0 for x in L):                      # una línea fallada ya pierde la combinada, aunque falten otras
        b["estado"] = "PERDIDO"; b["ganancia"] = -st; return
    if any(x["resultado"] is None for x in L):
        b["estado"] = "PENDIENTE"; b["ganancia"] = None; return
    vivas = [x for x in L if x["resultado"] == 1]
    if not vivas:
        b["estado"] = "ANULADO"; b["ganancia"] = 0.0; return
    cuota = b["cuota_total"] if len(vivas) == len(L) else float(np.prod([x["cuota"] for x in vivas]))   # líneas anuladas se quitan de la cuota
    b["estado"] = "GANADO"; b["ganancia"] = st * (cuota - 1)

_ICON = {1: "✔", 0: "✘", 2: "↩", None: "⏳"}

def ver_boletos(solo=None):
    """Muestra los boletos con cada línea marcada. solo = 'PENDIENTE' | 'GANADO' | 'PERDIDO' | None (todos)."""
    db = _cargar()
    for b in db["boletos"]:
        if solo and b["estado"] != solo:
            continue
        g = "" if b["ganancia"] is None else f" · resultado {b['ganancia']:+,.0f}"
        print(f"\n🎫 #{b['id']} {b['nombre']} · {b['tipo']} · stake {b['stake']:,.0f} · cuota {b['cuota_total']:.2f} · {b['estado']}{g}" + (f" · {b['casa']}" if b['casa'] else ""))
        for l in b["lineas"]:
            pm = "" if l["prob_modelo"] is None else f" (modelo {l['prob_modelo']*100:.0f}%)"
            print(f"   {_ICON[l['resultado']]} {l['partido']} [{l['fecha']}] · {l['texto']} @{l['cuota']:.2f}{pm}" + (f" → {l['detalle']}" if l["detalle"] else ""))
    if not db["boletos"]:
        print("Aún no hay boletos guardados.")

def historial_boletos(exportar=True):
    """Resumen acumulado: aciertos por tipo de línea, ROI, y si las probabilidades del modelo se cumplen. También lo exporta a CSV junto al archivo."""
    db = _cargar(); filas = []
    for b in db["boletos"]:
        for l in b["lineas"]:
            fam = l["spec"]["tipo"] if l["spec"]["tipo"] != "total" else l["spec"]["stat"]
            filas.append({"boleto": b["id"], "nombre": b["nombre"], "fecha": l["fecha"], "partido": l["partido"], "linea": l["texto"], "familia": fam, "cuota": l["cuota"],
                          "prob_modelo": l["prob_modelo"], "resultado": {1: "cumplida", 0: "fallada", 2: "anulada", None: "pendiente"}[l["resultado"]], "detalle": l["detalle"]})
    d = pd.DataFrame(filas)
    if d.empty:
        print("Aún no hay boletos."); return d
    cer = d[d["resultado"].isin(["cumplida", "fallada"])]
    print(f"\n📊 {len(db['boletos'])} boletos · {len(d)} líneas ({len(cer)} cerradas, {int((d['resultado']=='pendiente').sum())} pendientes)")
    if len(cer):
        print(f"   Líneas cumplidas: {(cer['resultado']=='cumplida').mean()*100:.1f}%")
        t = cer.assign(ok=(cer["resultado"] == "cumplida")).groupby("familia").agg(lineas=("ok", "size"), cumplidas=("ok", "sum"), acierto=("ok", "mean"), prob_modelo=("prob_modelo", "mean"))
        t["acierto"] = (t["acierto"] * 100).round(1); t["prob_modelo"] = (t["prob_modelo"] * 100).round(1)
        print(t.to_string())
        if len(cer) < 100:
            print("   ⚠️ Menos de 100 líneas cerradas: los porcentajes todavía son puro ruido. Sigue registrando.")
    cb = [b for b in db["boletos"] if b["ganancia"] is not None and b["stake"] > 0]
    if cb:
        inv = sum(b["stake"] * (len(b["lineas"]) if b["tipo"] == "simples" else 1) for b in cb); gan = sum(b["ganancia"] for b in cb)
        print(f"   Boletos decididos: {len(cb)} · ganancia total {gan:+,.0f} sobre {inv:,.0f} apostados (ROI {gan/inv*100:+.1f}%)")
    if exportar:
        p = os.path.splitext(BOLETOS_CFG["ruta"])[0] + "_historial.csv"; d.to_csv(p, index=False, encoding="utf-8-sig"); print(f"   💾 Detalle exportado a {p}")
    return d

def borrar_boleto(id_):
    db = _cargar(); n = len(db["boletos"]); db["boletos"] = [b for b in db["boletos"] if b["id"] != id_]; _guardar(db)
    print("🗑️ Borrado" if len(db["boletos"]) < n else "No existe ese boleto")

print("✅ Boletos listos")
