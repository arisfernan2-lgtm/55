import datetime as dt, requests, json
UA = {"User-Agent": "Mozilla/5.0"}
B = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"
for k in range(1, 8):
    d = (dt.date.today() - dt.timedelta(days=k)).strftime("%Y%m%d")
    ev = [e for e in requests.get(f"{B}/scoreboard?dates={d}", headers=UA, timeout=30).json().get("events", []) if e["status"]["type"].get("completed")]
    if ev: break
print("RESULTADO fecha", d, "partidos", len(ev))
s = requests.get(f"{B}/summary?event={ev[0]['id']}", headers=UA, timeout=30).json()
bp = s["boxscore"]["players"]
print("RESULTADO equipos", [x["team"]["displayName"] for x in bp])
g = bp[0]["statistics"][0]
print("RESULTADO claves", g.get("keys") or g.get("names"), g.get("labels"))
a = g["athletes"][0]
print("RESULTADO jugador", a["athlete"]["displayName"], a["stats"], "starter", a.get("starter"), "dnp", a.get("didNotPlay"), a.get("reason"))
print("RESULTADO n_athletes", len(g["athletes"]), [(x["athlete"]["displayName"], x["stats"][:2], x.get("didNotPlay")) for x in g["athletes"][-3:]])
