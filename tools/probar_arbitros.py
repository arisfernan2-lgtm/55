"""Sonda de solo lectura: ¿hay árbitro asignado ANTES del partido en football-data.org o ESPN?"""
import os, datetime as dt, requests
hoy = dt.date.today(); UA = {"User-Agent": "Mozilla/5.0"}
h = {"X-Auth-Token": os.environ.get("API_KEY_FD", "")}
r = requests.get("https://api.football-data.org/v4/matches", headers=h, params={"dateFrom": hoy.isoformat(), "dateTo": (hoy + dt.timedelta(days=4)).isoformat()}, timeout=40)
print("RESULTADO fd.org http", r.status_code)
if r.ok:
    M = r.json().get("matches", []); con = [m for m in M if m.get("referees")]
    print("RESULTADO fd.org partidos", len(M), "con árbitro", len(con), [(m["homeTeam"]["name"], m["referees"][0].get("name"), m["utcDate"][:10]) for m in con[:4]])
tot = con_e = 0; ej = []
for lg in ("eng.1", "esp.1", "ita.1", "ger.1", "fra.1", "por.1", "tur.1", "esp.2"):
    for k in range(0, 4):
        d = (hoy + dt.timedelta(days=k)).strftime("%Y%m%d")
        try: j = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{lg}/scoreboard?dates={d}", headers=UA, timeout=30).json()
        except Exception: continue
        for e in j.get("events", []):
            if e["status"]["type"].get("state") != "pre": continue
            s = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{lg}/summary?event={e['id']}", headers=UA, timeout=30).json()
            of = (s.get("gameInfo") or {}).get("officials") or []; tot += 1
            if of: con_e += 1; ej.append((lg, e["shortName"], of[0].get("fullName") or of[0].get("displayName"), d))
print("RESULTADO ESPN pendientes", tot, "con oficiales", con_e, ej[:4])
