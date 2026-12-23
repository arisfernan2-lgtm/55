"""Sonda de solo lectura: baja xG por partido de Understat (5 grandes ligas + RFPL)
y lo guarda en data/xg_understat.json. No toca el motor ni el registro."""
import json, re, sys, time, datetime as dt, requests

LIGAS = ["EPL", "La_liga", "Bundesliga", "Serie_A", "Ligue_1"]
TEMPS = [2024, 2025]
UA = {"User-Agent": "Mozilla/5.0 (research; contact: repo 55)"}

def _page(liga, t):
    r = requests.get(f"https://understat.com/league/{liga}/{t}", headers=UA, timeout=30)
    r.raise_for_status()
    m = re.search(r"datesData\s*=\s*JSON\.parse\('(.*?)'\)", r.text)
    if not m:
        raise ValueError("sin datesData en la pagina")
    return json.loads(m.group(1).encode().decode("unicode_escape"))

def _ajax(liga, t):
    h = dict(UA); h["X-Requested-With"] = "XMLHttpRequest"; h["Referer"] = f"https://understat.com/league/{liga}/{t}"
    r = requests.get(f"https://understat.com/getLeagueData/{liga}/{t}", headers=h, timeout=30)
    r.raise_for_status()
    return r.json()["dates"]

def bajar(liga, t):
    err = []
    for f in (_ajax, _page):
        try:
            return f(liga, t), f.__name__
        except Exception as e:
            err.append(f"{f.__name__}: {type(e).__name__} {str(e)[:80]}")
    raise RuntimeError(" | ".join(err))

def main():
    out, resumen = [], {}
    for liga in LIGAS:
        for t in TEMPS:
            try:
                fechas, via = bajar(liga, t)
            except Exception as e:
                print("FALLO", liga, t, e); continue
            n = 0
            for d in fechas:
                if not d.get("isResult"):
                    continue
                out.append({"liga": liga, "temp": t, "id": d["id"], "fecha": d["datetime"][:10],
                            "local": d["h"]["title"], "visita": d["a"]["title"],
                            "gl": int(d["goals"]["h"]), "gv": int(d["goals"]["a"]),
                            "xgl": float(d["xG"]["h"]), "xgv": float(d["xG"]["a"])})
                n += 1
            resumen[f"{liga}-{t}"] = (n, via)
            print("OK", liga, t, n, "partidos via", via)
            time.sleep(2)
    print("RESULTADO", resumen)
    if out:
        json.dump({"bajado": dt.datetime.utcnow().isoformat(timespec="seconds") + "Z", "partidos": out},
                  open("data/xg_understat.json", "w"), ensure_ascii=False, separators=(",", ":"))
        print("RESULTADO total", len(out), "ejemplo", out[-1])
    else:
        sys.exit(1)

if __name__ == "__main__":
    main()
