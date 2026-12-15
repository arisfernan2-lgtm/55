"""Simulador de inversión mensual: mercado colombiano e internacional. Todo en COP."""
import json
import os
import numpy as np
import pandas as pd

APORTE = int(os.getenv("APORTE") or 200_000)
PERFIL = os.getenv("PERFIL") or "moderado"
CDT_EA = float(os.getenv("CDT_EA") or 9) / 100  # supuesto: cámbialo por la tasa que te ofrezcan
MESES = 60
COMISION = float(os.getenv("COMISION") or 0.5) / 100    # supuesto por compra
INFLACION = float(os.getenv("INFLACION") or 5.5) / 100  # supuesto anual

# ticker: (nombre, mercado, es_accion_individual)
ACTIVOS = {
    "ICOLCAP.CL": ("ETF iColcap", "Nacional", False),
    "ECOPETROL.CL": ("Ecopetrol", "Nacional", True),
    "ISA.CL": ("ISA", "Nacional", True),
    "GEB.CL": ("Grupo Energía Bogotá", "Nacional", True),
    "VOO": ("ETF S&P 500", "Internacional", False),
    "VXUS": ("ETF mundo sin EE. UU.", "Internacional", False),
    "BND": ("ETF bonos EE. UU.", "Internacional", False),
    "CIBEST.CL": ("Grupo Cibest (Bancolombia)", "Nacional", True),
    "GRUPOARGOS.CL": ("Grupo Argos", "Nacional", True),
    "CEMARGOS.CL": ("Cementos Argos", "Nacional", True),
    "GRUPOSURA.CL": ("Grupo Sura", "Nacional", True),
    "CELSIA.CL": ("Celsia", "Nacional", True),
    "MINEROS.CL": ("Mineros", "Nacional", True),
    "AAPL": ("Apple", "Internacional", True),
    "MSFT": ("Microsoft", "Internacional", True),
    "NVDA": ("Nvidia", "Internacional", True),
    "AMZN": ("Amazon", "Internacional", True),
    "GOOGL": ("Google", "Internacional", True),
    "KO": ("Coca-Cola", "Internacional", True),
    "QQQ": ("ETF Nasdaq 100", "Internacional", False),
    "VWO": ("ETF emergentes", "Internacional", False),
    "GLD": ("ETF oro", "Internacional", False),
    "BTC-USD": ("Bitcoin (referencia)", "Internacional", True),
}
PERFILES = {  # pesos de ejemplo, edítalos
    "conservador": {"CDT": .60, "BND": .15, "VOO": .15, "ICOLCAP.CL": .10},
    "moderado": {"CDT": .25, "BND": .10, "VOO": .35, "VXUS": .10, "ICOLCAP.CL": .20},
    "arriesgado": {"VOO": .40, "VXUS": .20, "ICOLCAP.CL": .20, "ECOPETROL.CL": .10, "ISA.CL": .10},
}

def descargar():
    import yfinance as yf
    datos = yf.download(list(ACTIVOS) + ["COP=X"], period="10y", auto_adjust=True, progress=False, threads=False)["Close"]
    return datos

def retornos_cop(diarios):
    m = diarios.ffill(limit=5).resample("ME").last()
    m = m[m.index <= pd.Timestamp.today()]  # quita el mes incompleto
    for t, (_, mercado, _) in ACTIVOS.items():
        if t in m and mercado == "Internacional":
            m[t] = m[t] * m["COP=X"]
    return m.drop(columns="COP=X").pct_change(fill_method=None)

def simular(serie, n=10_000, bloque=6, semilla=55):
    """Monte Carlo por bloques sobre retornos históricos del portafolio."""
    rng = np.random.default_rng(semilla)
    r = serie.to_numpy()
    inicios = rng.integers(0, len(r) - bloque + 1, (n, MESES // bloque))
    caminos = r[inicios[..., None] + np.arange(bloque)].reshape(n, MESES)
    saldo = np.zeros(n)
    for i in range(MESES):
        saldo = (saldo + APORTE * (1 - COMISION)) * (1 + caminos[:, i])
    return saldo

def cop(x):
    return "$" + f"{x:,.0f}".replace(",", ".")

def ranking(ret):
    """Puntaje 0-100 comparando los mismos 5 años; excluye activos con menos de 36 meses."""
    filas = {}
    for t in ACTIVOS:
        s = ret[t].tail(MESES).dropna() if t in ret else []
        if len(s) < 36:
            continue
        acum = pd.concat([pd.Series([1.0]), (1 + s).cumprod()])
        filas[t] = {"anual": acum.iloc[-1] ** (12 / len(s)) - 1, "vol": s.std() * 12 ** .5,
                    "caida": (acum / acum.cummax() - 1).min()}
    d = pd.DataFrame.from_dict(filas, orient="index")
    d["puntaje"] = 100 * (.4 * d.anual.rank(pct=True) + .3 * d.vol.rank(pct=True, ascending=False)
                          + .3 * d.caida.rank(pct=True))
    return d.sort_values("puntaje", ascending=False)

def precios_cop(diarios):
    """Último precio de cada activo, en COP, con su fecha."""
    dolar = diarios["COP=X"].dropna().iloc[-1]
    salida = {}
    for t, (nombre, mercado, _) in ACTIVOS.items():
        s = diarios[t].dropna() if t in diarios else []
        if len(s):
            precio = float(s.iloc[-1] * (dolar if mercado == "Internacional" else 1))
            salida[t] = {"nombre": nombre, "precio": precio, "fecha": f"{s.index[-1]:%Y-%m-%d}"}
    return salida

def fichas():
    """Datos de cada empresa o ETF según Yahoo. Lo que falte queda en None."""
    import yfinance as yf
    salida = {}
    for t in ACTIVOS:
        if t == "BTC-USD":
            continue
        ficha = {}
        try:
            tk = yf.Ticker(t)
            h = tk.history(period="1y", auto_adjust=False)
            if len(h) and "Dividends" in h:
                precio, div = float(h["Close"].dropna().iloc[-1]), float(h["Dividends"].sum())
                if 0 <= div / precio < .25:  # por encima suele ser error del dato
                    ficha["dividendo"] = div / precio
            if ACTIVOS[t][2]:
                info = tk.info
                for k, campo in (("margen", "profitMargins"), ("deuda", "debtToEquity"), ("per", "trailingPE")):
                    x = info.get(campo)
                    if isinstance(x, (int, float)) and np.isfinite(x):
                        ficha[k] = float(x)
        except Exception as e:
            print(f"Ficha incompleta {t}: {type(e).__name__}")
        salida[t] = ficha
        print("ficha", t, {k: round(v, 3) for k, v in ficha.items()})
    return salida

def tasa_cdt():
    """CDT a 360 días: promedio ponderado por monto, últimos 30 días (Superfinanciera, datos.gov.co)."""
    import requests
    url = "https://www.datos.gov.co/resource/axk9-g2nh.json"
    base = "nombre_unidad_de_captura='EMISIONES PUNTUALES Y RANGOS DE EMISION DE CDT' and uca='1' and subcuenta='130'"
    try:
        def pedir(**p):
            r = requests.get(url, params={"$" + k: v for k, v in p.items()}, timeout=90)
            r.raise_for_status()
            return r.json()[0]
        fin = pd.Timestamp(pedir(select="max(fechacorte) as f", where=base)["f"])
        desde = f"{fin - pd.Timedelta(days=30):%Y-%m-%dT00:00:00}"
        x = pedir(select="sum(tasa*monto) as a, sum(monto) as b", where=f"{base} and tasa>0 and fechacorte>='{desde}'")
        tasa = float(x["a"]) / float(x["b"]) / 100
        if 0 < tasa < .4:
            return tasa, f"{fin:%Y-%m-%d}"
    except Exception as e:
        print(f"Sin tasa de CDT oficial: {type(e).__name__}")
    return None

def noticias(n=3):
    """Titulares recientes de Google Noticias: solo título, enlace y fecha."""
    import requests
    import xml.etree.ElementTree as ET
    from email.utils import parsedate_to_datetime
    salida = {}
    consultas = {t: v[0].split(" (")[0] + " acción" for t, v in ACTIVOS.items() if v[2] and t != "BTC-USD"}
    consultas["_mercado"] = "bolsa de valores de Colombia"
    for t, q in consultas.items():
        try:
            r = requests.get("https://news.google.com/rss/search", timeout=30,
                             params={"q": q + " when:14d", "hl": "es-419", "gl": "CO", "ceid": "CO:es-419"})
            r.raise_for_status()
            items = [{"titulo": i.findtext("title"), "url": i.findtext("link"),
                      "fecha": f"{parsedate_to_datetime(i.findtext('pubDate')):%Y-%m-%d}"}
                     for i in ET.fromstring(r.content).iter("item")]
            salida[t] = sorted(items, key=lambda x: x["fecha"], reverse=True)[:n]
        except Exception as e:
            print(f"Sin noticias {t}: {type(e).__name__}")
    print("noticias:", sum(len(v) for v in salida.values()))
    return salida

def datos_web(diarios, ret):
    """Todo lo que la página necesita para graficar y calcular en el navegador."""
    ult = ret.tail(MESES)
    precios = precios_cop(diarios)
    puntos = ranking(ret)
    activos = {}
    for t, p in precios.items():
        if t not in puntos.index:
            continue
        dia = diarios[t].dropna()
        if ACTIVOS[t][1] == "Internacional":
            dia = (dia * diarios["COP=X"].ffill().reindex(dia.index)).dropna()
        anio = dia[dia.index >= dia.index[-1] - pd.DateOffset(years=1)]
        activos[t] = {**p, "mercado": ACTIVOS[t][1], "accion": ACTIVOS[t][2],
                      "puntaje": round(float(puntos.puntaje[t])), "anual": float(puntos.anual[t]),
                      "vol": float(puntos.vol[t]), "caida": float(puntos.caida[t]),
                      "desde_max": float(anio.iloc[-1] / anio.max() - 1),
                      "r": [None if pd.isna(x) else round(float(x), 6) for x in ult[t]]}
    return {"meses": [f"{i:%Y-%m}" for i in ult.index], "activos": activos, "perfiles": PERFILES,
            "cdt": CDT_EA, "comision": COMISION, "inflacion": INFLACION}

def panel(datos):
    plantilla = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "panel.html"), encoding="utf-8").read()
    return plantilla.replace("__DATOS__", json.dumps(datos, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c"))

def informe(ret):
    if PERFIL not in PERFILES:
        raise SystemExit(f"Perfil desconocido: {PERFIL}")
    avisos = []
    validos = [t for t in ACTIVOS if t in ret and ret[t].count() >= 36]
    avisos += [f"Sin datos suficientes: {ACTIVOS[t][0]}" for t in ACTIVOS if t not in validos]

    out = [f"# Informe de inversión ({PERFIL}, {cop(APORTE)}/mes)", "",
           "## Mercados (histórico en COP)", "",
           "| Activo | Mercado | Rent. anual | Volatilidad | Peor caída | Desde |", "|---|---|---|---|---|---|"]
    for t in validos:
        s = ret[t].dropna()
        acum = pd.concat([pd.Series([1.0]), (1 + s).cumprod()])
        anual = acum.iloc[-1] ** (12 / len(s)) - 1
        caida = (acum / acum.cummax() - 1).min()
        out.append(f"| {ACTIVOS[t][0]} | {ACTIVOS[t][1]} | {anual:.1%} | {s.std()*12**.5:.1%} | {caida:.1%} | {s.index[0]:%Y-%m} |")

    pesos = PERFILES[PERFIL]
    faltan = [t for t in pesos if t != "CDT" and t not in validos]
    if faltan:
        avisos.append("Se repartió el peso de lo que no tiene datos: " + ", ".join(faltan))
    pesos = {t: w for t, w in pesos.items() if t not in faltan}
    total = sum(pesos.values())
    pesos = {t: w / total for t, w in pesos.items()}

    out += ["", "## Ranking (últimos 5 años)", "", "Puntaje relativo: 40% rentabilidad, 30% estabilidad, 30% menor caída.", "",
            "| # | Activo | Mercado | Puntaje | Rent. anual |", "|---|---|---|---|---|"]
    for i, (t, f) in enumerate(ranking(ret).iterrows(), 1):
        out.append(f"| {i} | {ACTIVOS[t][0]} | {ACTIVOS[t][1]} | {f.puntaje:.0f} | {f.anual:.1%} |")

    out += ["", "## Cómo repartir el aporte (ejemplo)", "", "| Activo | % | Monto |", "|---|---|---|"]
    for t, w in pesos.items():
        nombre = ACTIVOS[t][0] if t in ACTIVOS else "CDT"
        out.append(f"| {nombre} | {w:.0%} | {cop(w*APORTE)} |")
        if t in ACTIVOS and ACTIVOS[t][2] and w > .20:
            avisos.append(f"Concentración alta en {nombre}")

    r = ret.copy()
    r["CDT"] = (1 + CDT_EA) ** (1/12) - 1
    cartera = r[list(pesos)].dropna()
    if len(cartera) < 36:
        raise SystemExit("Menos de 36 meses en común: no se puede simular.")
    port = cartera @ pd.Series(pesos)
    p10, p50, p90 = np.percentile(simular(port), [10, 50, 90])
    out += ["", "## Escenarios a 5 años", "", f"Pones en total: **{cop(APORTE*MESES)}**", "",
            f"- Malo (percentil 10): {cop(p10)}", f"- Medio: {cop(p50)}", f"- Bueno (percentil 90): {cop(p90)}",
            f"- Medio en plata de hoy (inflación {INFLACION:.1%}): {cop(p50 / (1 + INFLACION) ** 5)}"]

    ult = port.tail(MESES)
    saldo = 0
    for x in ult:
        saldo = (saldo + APORTE * (1 - COMISION)) * (1 + x)
    out += ["", f"## Backtest: aportando los últimos {len(ult)} meses", "",
            f"Puesto {cop(APORTE*len(ult))}, terminaría en **{cop(saldo)}**"]
    if "ICOLCAP.CL" in validos:
        ref = 0
        for x in ret["ICOLCAP.CL"].reindex(ult.index).fillna(0):
            ref = (ref + APORTE * (1 - COMISION)) * (1 + x)
        out.append(f"Solo en iColcap: {cop(ref)}")

    out += ["", "## Avisos", ""] + [f"- {a}" for a in avisos]
    out += [f"- El pasado no garantiza el futuro; no descuenta impuestos. Comisión supuesta: {COMISION:.2%} por compra.",
            f"- CDT a {CDT_EA:.1%} E.A. Esto es para aprender, no es asesoría financiera."]
    return "\n".join(out)

if __name__ == "__main__":
    diarios = descargar()
    ret = retornos_cop(diarios)
    oficial = None if os.getenv("CDT_EA") else tasa_cdt()
    if oficial:
        CDT_EA = oficial[0]
    print("cdt:", round(CDT_EA, 4), oficial[1] if oficial else "supuesto")
    texto = informe(ret)
    open("informe.md", "w", encoding="utf-8").write(texto)
    open("panel.html.out", "w", encoding="utf-8").write(panel({**datos_web(diarios, ret), "fichas": fichas(), "noticias": noticias(), "cdt_fecha": oficial[1] if oficial else None}))
    print(texto)
