import requests
S = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"
for nombre, p in (("dia", {"dates": "20261219"}), ("rango 10 dias", {"dates": "20261210-20261219"}), ("rango 10 dias limit", {"dates": "20261210-20261219", "limit": 1000}),
                  ("mes", {"dates": "20261101-20261130", "limit": 1000}), ("mes sin limit", {"dates": "20261101-20261130"}), ("temporada pasada mes", {"dates": "20251101-20251130", "limit": 1000})):
    try:
        r = requests.get(S, params=p, timeout=30); j = r.json() if r.status_code == 200 else {}
        ev = j.get("events", []); print(nombre, r.status_code, "eventos:", len(ev), "estados:", sorted({e["status"]["type"]["name"] for e in ev}), r.url[-60:])
    except Exception as e: print(nombre, "ERROR", str(e)[:120])
