"""Prueba de solo lectura de fuentes para NBA desde GitHub Actions. No imprime claves."""
import os, requests, datetime as dt
def show(nombre, f):
    try: print(nombre, "->", f())
    except Exception as e: print(nombre, "ERROR", str(e)[:150])
S = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"
d = (dt.date.today() - dt.timedelta(days=1)).strftime("%Y%m%d")
def sb():
    j = requests.get(f"{S}/scoreboard", params={"dates": d}, timeout=30).json(); ev = j.get("events", [])
    e = ev[0] if ev else {}; c = (e.get("competitions") or [{}])[0].get("competitors", [{}])
    return f"{len(ev)} partidos el {d}; ej: {e.get('name')} {[(x.get('team',{}).get('abbreviation'), x.get('score')) for x in c]} estado={e.get('status',{}).get('type',{}).get('name')}"
show("ESPN scoreboard", sb)
show("ESPN lesiones", lambda: (lambda j: f"{sum(len(t.get('injuries',[])) for t in j.get('injuries',[]))} lesionados en {len(j.get('injuries',[]))} equipos; ej: {(j['injuries'][0]['injuries'] or [{}])[0].get('athlete',{}).get('displayName')} {(j['injuries'][0]['injuries'] or [{}])[0].get('status')}")(requests.get(f"{S}/injuries", timeout=30).json()))
show("ESPN equipos", lambda: len(requests.get(f"{S}/teams", timeout=30).json()["sports"][0]["leagues"][0]["teams"]))
def sch():
    j = requests.get(f"{S}/teams/13/schedule", params={"season": 2026}, timeout=30).json(); ev = j.get("events", [])
    return f"calendario equipo 13: {len(ev)} partidos; primero {ev[0]['date'] if ev else None}"
show("ESPN calendario", sch)
def box():
    j = requests.get(f"{S}/scoreboard", params={"dates": d}, timeout=30).json(); eid = j["events"][0]["id"]
    b = requests.get("https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary", params={"event": eid}, timeout=30).json()
    return f"boxscore equipos={len(b.get('boxscore',{}).get('teams',[]))} jugadores={len(b.get('boxscore',{}).get('players',[]))}"
show("ESPN boxscore", box)
k = os.environ.get("API_KEY_ODDS", "")
def odds():
    r = requests.get("https://api.the-odds-api.com/v4/sports/basketball_nba/odds", params={"apiKey": k, "regions": "eu", "markets": "h2h,spreads,totals", "oddsFormat": "decimal"}, timeout=30)
    j = r.json(); g = j[0] if isinstance(j, list) and j else {}
    return f"http {r.status_code} partidos={len(j) if isinstance(j, list) else j} casas={len(g.get('bookmakers', []))} creditos usados={r.headers.get('x-requests-used')} restantes={r.headers.get('x-requests-remaining')}; ej {g.get('away_team')} @ {g.get('home_team')}"
show("Odds API NBA", odds) if k else print("Odds API: sin clave")
