"""Sonda de solo lectura: ¿Gemini (plan gratis) puede buscar noticias de bajas con fuentes? Imprime respuesta y fuentes."""
import json, os, requests
clave = os.environ.get("GEMINI_API_KEY")
if not clave:
    raise SystemExit("RESULTADO sin GEMINI_API_KEY")
try:
    p = json.load(open("data/picks_hoy.json"))["picks"]
    partido = f"{p[0]['partido']} ({p[0]['liga']}, {p[0]['fecha']})" if p else "Real Madrid vs Barcelona"
except Exception:
    partido = "Real Madrid vs Barcelona"
prompt = (f"Partido: {partido}. Busca noticias recientes y dime SOLO hechos con fuente: bajas por lesión, sanciones o rotaciones probables de ambos equipos. "
          "Si no encuentras nada confiable, responde 'sin información verificable'. No inventes. Responde en español, máximo 80 palabras.")
for m in ("gemini-3.5-flash-lite", "gemini-3.5-flash"):
    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", headers={"x-goog-api-key": clave},
                      json={"contents": [{"parts": [{"text": prompt}]}], "tools": [{"google_search": {}}], "generationConfig": {"temperature": 0.1}}, timeout=90)
    print("RESULTADO", m, "http", r.status_code)
    if r.status_code == 200:
        c = r.json()["candidates"][0]
        print("RESULTADO texto:", c["content"]["parts"][0]["text"][:600].replace("\n", " "))
        g = c.get("groundingMetadata", {})
        print("RESULTADO fuentes:", [(x["web"].get("title"), x["web"].get("uri", "")[:70]) for x in g.get("groundingChunks", [])][:5], "consultas:", g.get("webSearchQueries"))
        break
    print("RESULTADO error:", r.text[:300].replace("\n", " "))

r = requests.post("https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent", headers={"x-goog-api-key": clave},
                  json={"contents": [{"parts": [{"text": "Di hola en una palabra."}]}]}, timeout=60)
print("RESULTADO control sin busqueda http", r.status_code, r.text[:120].replace("\n", " "))
