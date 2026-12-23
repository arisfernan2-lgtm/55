import requests
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
for u, h in [("https://understat.com/league/EPL/2025", UA),
             ("https://understat.com/getLeagueData/EPL/2025", {**UA, "X-Requested-With": "XMLHttpRequest"})]:
    r = requests.get(u, headers=h, timeout=30)
    t = r.text
    print("RESULTADO", u, r.status_code, r.headers.get("content-type"), len(t), repr(t[:200]))
    print("RESULTADO claves:", [k for k in ("datesData", "teamsData", "getLeagueData", "JSON.parse", "cloudflare", "captcha") if k in t])
