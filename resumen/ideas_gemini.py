"""Ideas 'fuera de la caja' generadas por Gemini a partir de estadísticas del sistema. SON HIPÓTESIS: ninguna entra al sistema sin pasar backtest."""
import json, os, datetime as dt
import requests

MODELOS = ["gemini-3.5-flash", "gemini-3.5-flash-lite"]
DATOS = ("goles, tiros, tiros a puerta, faltas, tarjetas y corners por equipo y partido (football-data.co.uk, ~10 años, con 2-5 días de retraso); árbitro; "
         "cuotas de cierre 1X2 y más/menos 2.5 goles; calendario (de ahí se derivan días de descanso y congestión); estadísticas de equipo y de jugador por partido de ESPN "
         "desde octubre de 2026 (posesión, pases, tiros, faltas, tarjetas por jugador); no hay lesiones, alineaciones, clima ni cuotas de mercados de jugadores o corners.")


def compacto(bt):
    f = lambda g: {k: g.get(k) for k in ("grupo", "n", "acierto", "prob_dicha", "brecha")} | {"brecha_h1": (g.get("h1") or {}).get("brecha"), "brecha_h2": (g.get("h2") or {}).get("brecha")}
    cel = sorted([c for c in bt.get("celdas", []) if c.get("n", 0) >= 100], key=lambda c: -abs(c.get("brecha", 0)))[:14]
    return {"global": bt.get("global"), "por_familia": [f(g) for g in bt.get("por_familia", [])],
            "celdas_mas_desviadas": [{"liga": c["liga"], "familia": c["familia"], "n": c["n"], "acierto": c["acierto"], "prob_dicha": c["prob_dicha"],
                                      "h1": (c.get("h1") or {}).get("brecha"), "h2": (c.get("h2") or {}).get("brecha")} for c in cel],
            "calibracion": [{k: c.get(k) for k in ("familia", "n", "acierto", "prob_dicha", "brier", "brier_base")} for c in bt.get("calibracion_familias", [])],
            "roi_simulado": {k: (bt.get("roi_mercado") or {}).get(k) for k in ("n_total", "estado")}}


def prompt(stats):
    return ("Eres un analista cuantitativo de apuestas deportivas con mente creativa y escéptica. Un sistema estadístico de fútbol (Dixon-Coles + mercado) produjo este backtest de una temporada "
            "(acierto vs probabilidad dicha, por familia de mercado y por liga×familia; 'brecha' = acierto − dicha; h1/h2 = mitades de la temporada):\n"
            + json.dumps(stats, ensure_ascii=False) + "\n\nDatos que SÍ tenemos: " + DATOS +
            "\n\nProponme 6 ideas para mejorar el sistema, al menos 3 poco convencionales (pensar fuera de la caja: ángulos que casi nadie prueba), todas comprobables con ESOS datos. "
            "Para cada una responde: titulo, hipotesis (una frase), por_que_podria_funcionar, como_probarla (pasos concretos de backtest sin ver el futuro), riesgo_de_autoengano (cómo podría engañarnos el azar). "
            "No prometas ganancias ni inventes cifras. Responde SOLO un arreglo JSON de 6 objetos con esas 5 claves, en español.")


def validar(txt):
    try:
        L = json.loads(txt)
    except Exception:
        return None
    if not isinstance(L, list):
        return None
    ok = [{k: str(x.get(k, ""))[:600] for k in ("titulo", "hipotesis", "por_que_podria_funcionar", "como_probarla", "riesgo_de_autoengano")} for x in L if isinstance(x, dict) and x.get("titulo") and x.get("hipotesis")]
    return ok[:6] or None


def generar(clave, bt, post=requests.post, hoy=None):
    p = prompt(compacto(bt))
    for m in MODELOS:
        try:
            r = post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", headers={"x-goog-api-key": clave, "Content-Type": "application/json"},
                     json={"contents": [{"parts": [{"text": p}]}], "generationConfig": {"temperature": 0.9, "maxOutputTokens": 12000, "responseMimeType": "application/json"}}, timeout=120)
            print("Gemini", m, "http", r.status_code, "" if r.status_code == 200 else r.text[:200].replace("\n", " "))
            if r.status_code == 200:
                c0 = r.json()["candidates"][0]; txt = "".join(x.get("text", "") for x in c0.get("content", {}).get("parts", []))
                ideas = validar(txt)
                if not ideas:
                    print("  respuesta no válida; finishReason:", c0.get("finishReason"), "inicio:", txt[:150].replace("\n", " "))
                if ideas:
                    return {"fecha": hoy or dt.date.today().isoformat(), "modelo": m, "aviso": "Hipótesis generadas por IA: no son hechos ni consejos. Solo pasan al sistema si superan un backtest.", "ideas": ideas}
        except Exception as e:
            print("  error:", type(e).__name__, str(e)[:120]); continue
    return None


if __name__ == "__main__":
    clave = os.environ.get("GEMINI_API_KEY")
    if not clave:
        raise SystemExit("sin GEMINI_API_KEY")
    out = generar(clave, json.load(open("data/backtest_temporada.json", encoding="utf-8")))
    if not out:
        raise SystemExit("Gemini no devolvió ideas válidas")
    json.dump(out, open("data/ideas_gemini.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for i in out["ideas"]:
        print("IDEA:", i["titulo"], "|", i["hipotesis"])
