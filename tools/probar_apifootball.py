"""Prueba de solo lectura (3-4 consultas) de lo que permite la cuenta de API-Football: plan, cupo y acceso a temporada actual / estadísticas de jugadores. No imprime la clave."""
import os, json, requests
K = os.environ.get("APIFOOTBALL_KEY", "")
H = {"x-apisports-key": K}; B = "https://v3.football.api-sports.io"
def g(ep, **p):
    r = requests.get(f"{B}/{ep}", headers=H, params=p, timeout=30)
    return r.status_code, r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
if not K:
    print("SIN CLAVE"); raise SystemExit
c, j = g("status"); s = (j.get("response") or {})
print("status", c, "plan:", (s.get("subscription") or {}), "uso:", (s.get("requests") or {}), "errores:", j.get("errors"))
for temp, desde, hasta in ((2026, "2026-12-01", "2026-12-14"), (2025, "2025-11-01", "2025-11-14"), (2023, "2023-11-01", "2023-11-14")):
    c, j = g("fixtures", league=39, season=temp, **{"from": desde, "to": hasta})
    print(f"fixtures PL temporada {temp}: http {c} errores={j.get('errors')} n={len(j.get('response') or [])}")
    fx = (j.get("response") or [])
    if fx:
        fid = fx[0]["fixture"]["id"]; c2, j2 = g("fixtures/players", fixture=fid)
        resp = j2.get("response") or []
        if resp:
            p0 = resp[0]["players"][0]; print("  jugadores/partido OK. Ejemplo:", p0["player"]["name"], json.dumps(p0["statistics"][0].get("shots")), json.dumps(p0["statistics"][0].get("fouls")), json.dumps(p0["statistics"][0].get("cards")))
        else:
            print("  jugadores/partido: sin datos", j2.get("errors"))
        break
