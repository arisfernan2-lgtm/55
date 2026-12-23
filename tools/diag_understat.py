import re, requests
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
r = requests.get("https://understat.com/league/EPL/2025", headers=UA, timeout=30)
t = r.text
print("RESULTADO scripts:", re.findall(r'<script[^>]*src="([^"]+)"', t))
print("RESULTADO inline:", [s[:300] for s in re.findall(r"<script>(.*?)</script>", t, re.S)][:4])
for s in re.findall(r'<script[^>]*src="([^"]+)"', t):
    if "understat" in s or s.startswith("/"):
        u = s if s.startswith("http") else "https://understat.com" + s
        js = requests.get(u, headers=UA, timeout=30).text
        print("RESULTADO js", u, len(js), re.findall(r"""["'`]([^"'`]*(?:getLeagueData|getMatchData|api|ajax)[^"'`]*)["'`]""", js)[:10])
