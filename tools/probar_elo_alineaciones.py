"""Sonda de solo lectura: (1) ClubElo CSV; (2) si ESPN publica alineaciones antes del partido."""
import datetime as dt, requests
UA = {"User-Agent": "Mozilla/5.0"}
hoy = dt.date.today()
for url in (f"http://api.clubelo.com/{hoy}", f"https://api.clubelo.com/{hoy}"):
    try:
        r = requests.get(url, headers=UA, timeout=30); L = r.text.splitlines()
        print("RESULTADO clubelo", r.status_code, url, len(L), "filas", L[:3]); break
    except Exception as e:
        print("RESULTADO clubelo error", url, type(e).__name__, str(e)[:100])
n = 0
for lg in ("eng.1", "esp.1", "ita.1", "ger.1", "fra.1", "por.1", "tur.1", "gre.1", "esp.2", "ned.1"):
    for k in range(0, 3):
        d = (hoy + dt.timedelta(days=k)).strftime("%Y%m%d")
        try:
            j = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{lg}/scoreboard?dates={d}", headers=UA, timeout=30).json()
        except Exception:
            continue
        for e in j.get("events", []):
            if e["status"]["type"].get("state") != "pre":
                continue
            s = requests.get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{lg}/summary?event={e['id']}", headers=UA, timeout=30).json()
            ro = s.get("rosters", []); jug = sum(len(x.get("roster") or []) for x in ro)
            tit = sum(1 for x in ro for p in (x.get("roster") or []) if p.get("starter"))
            hrs = (dt.datetime.fromisoformat(e["date"].replace("Z", "+00:00")) - dt.datetime.now(dt.timezone.utc)).total_seconds() / 3600
            print("RESULTADO", lg, e["shortName"], f"faltan {hrs:.1f} h", "rosters", len(ro), "jugadores", jug, "titulares", tit, "claves", [k for k in s if k in ("lineups", "formations", "rosters", "injuries")])
            n += 1
            if n >= 14: raise SystemExit
