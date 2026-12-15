import json, requests
U = "https://www.datos.gov.co/resource/axk9-g2nh.json"
def g(**p):
    r = requests.get(U, params={"$" + k: v for k, v in p.items()}, timeout=90)
    print(r.status_code, json.dumps(r.json(), ensure_ascii=False)[:3500])
    return r.json()
x = g(limit=2)
f = next(k for k in x[0] if "fecha" in k)
u = g(select=f"max({f})")
d = list(u[0].values())[0]
for k in x[0]:
    if any(s in k for s in ("unidad", "subcuenta", "cuenta", "uca")):
        g(select=f"distinct {k}", where=f"{f}='{d}'", limit=60)
