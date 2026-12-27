"""Resumen diario: texto de plantilla (siempre) + reescritura opcional con Gemini (si hay GEMINI_API_KEY) + aviso opcional a Discord.
La IA solo redacta con los hechos dados: si introduce un número que no estaba en los datos, se descarta y queda la plantilla."""
import json, os, re, sys, datetime as dt
import requests

MODELOS = ["gemini-3.5-flash", "gemini-3.5-flash-lite"]
AVISO = "Son probabilidades, no garantías: máximo ~5% de la banca por apuesta, sin perseguir pérdidas. El sistema aún no demostró ventaja contra las cuotas."


def _j(ruta, defecto):
    try:
        return json.load(open(ruta, encoding="utf-8"))
    except Exception:
        return defecto


def _buscar(d, clave):
    if isinstance(d, dict):
        if clave in d:
            return d[clave]
        for v in d.values():
            r = _buscar(v, clave)
            if r is not None:
                return r
    return None


def plantilla(picks, aud, hist, nba, hoy):
    L = [f"Resumen del {hoy}"]
    P = (picks or {}).get("picks", [])
    if P:
        L.append(f"Picks de fútbol de hoy: {len(P)}")
        for p in P[:8]:
            c = f", cuota mínima {p['cuota_min']}" if p.get("cuota_min") else ""
            s = f", stake {p['stake_pct']}%" if p.get("stake_pct") else ""
            L.append(f"- {p['partido']} ({p['liga']}): {p['mercado']}, {round(p['prob'] * 100)}%{c}{s}")
    else:
        L.append("Hoy no hay picks de fútbol que cumplan los criterios.")
    ayer = (dt.date.fromisoformat(hoy) - dt.timedelta(days=1)).isoformat()
    H = [h for h in (hist or {}).get("lista", []) if h.get("dia") == ayer]
    if H:
        ok, fa = sum(h["resultado"] == 1 for h in H), sum(h["resultado"] == 0 for h in H)
        L.append(f"Picks de ayer: {ok} acertaron, {fa} fallaron, {len(H) - ok - fa} pendientes de cierre.")
    h = (hist or {}).get("resumen")
    if h and h.get("ok", 0) + h.get("fallo", 0):
        L.append(f"Acumulado de picks cerrados: {h['ok']} de {h['ok'] + h['fallo']} ({round(100 * h['ok'] / (h['ok'] + h['fallo']))}%).")
    if aud and aud.get("n_alertas"):
        L.append(f"Auditoría de datos: {aud['n_alertas']} alertas ({aud.get('estado', '')}). Revisa la pestaña de auditoría.")
    elif aud:
        L.append("Auditoría de datos: sin alertas.")
    NP = (nba or {}).get("picks", [])
    L.append(f"NBA (solo paper trading): {len(NP)} picks hoy." if NP else "NBA: sin picks hoy.")
    L.append(AVISO)
    return "\n".join(L)


def _nums(t):
    return set(re.findall(r"\d+(?:[.,]\d+)?", t.replace(",", ".")))


def valido(original, nuevo):
    """La reescritura solo vale si no inventa cifras y mantiene el aviso de riesgo."""
    return bool(nuevo) and _nums(nuevo) <= _nums(original) and "garant" in nuevo.lower() and len(nuevo) < 2500


def gemini(texto, clave, modelos=MODELOS, post=requests.post):
    prompt = ("Reescribe este resumen diario de un sistema de análisis de apuestas en español colombiano, claro y breve (máximo 170 palabras). "
              "REGLAS: usa solo los hechos y números del texto, no agregues cifras, no prometas ganancias, no des consejos nuevos, "
              "conserva la advertencia sobre que son probabilidades y no garantías.\n\n" + texto)
    for m in modelos:
        try:
            r = post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", headers={"x-goog-api-key": clave, "Content-Type": "application/json"},
                     json={"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.3, "maxOutputTokens": 600}}, timeout=60)
            if r.status_code == 200:
                t = r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                if valido(texto, t):
                    return t, m
        except Exception:
            continue
    return None, None


def generar(raiz=".", hoy=None, clave=None, webhook=None, post=requests.post):
    hoy = hoy or (dt.datetime.utcnow() - dt.timedelta(hours=5)).date().isoformat()
    picks = _j(f"{raiz}/data/picks_hoy.json", {}); aud = _j(f"{raiz}/data/auditoria.json", None)
    hist = _buscar(_j(f"{raiz}/site/dashboard_v4_data.json", {}), "picks_historial"); nba = _j(f"{raiz}/nba/data/picks_hoy.json", {})
    base = plantilla(picks, aud, hist, nba, hoy); texto, origen = base, "plantilla"
    if clave:
        t, m = gemini(base, clave, post=post)
        if t:
            texto, origen = t, f"gemini ({m})"
    out = {"fecha": hoy, "texto": texto, "origen": origen}
    for ruta in (f"{raiz}/data/resumen_diario.json", f"{raiz}/site/resumen_diario.json"):
        if os.path.isdir(os.path.dirname(ruta)):
            json.dump(out, open(ruta, "w", encoding="utf-8"), ensure_ascii=False)
    if webhook:
        try:
            post(webhook, json={"content": texto[:1900]}, timeout=30)
        except Exception as e:
            print("⚠ Discord no enviado:", type(e).__name__)
    return out


if __name__ == "__main__":
    o = generar(".", clave=os.environ.get("GEMINI_API_KEY") or None, webhook=os.environ.get("DISCORD_WEBHOOK") or None)
    print(f"Resumen diario ({o['origen']}):\n{o['texto']}")
