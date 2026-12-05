"""Datos sintéticos para las pruebas (sin red)."""
import numpy as np, pandas as pd


def liga_con_mercado(ruido, motor, seed=3, equipos=16, jornadas=70):
    """Liga con cuotas Avg*: el mercado ve la verdad con `ruido` por partido (ruido bajo = mercado casi perfecto)."""
    rng = np.random.default_rng(seed); att = rng.normal(0, .28, equipos); dfn = rng.normal(0, .28, equipos); rows = []; d0 = pd.Timestamp("2024-08-01", tz="UTC")
    for r in range(jornadas):
        p = rng.permutation(equipos)
        for k in range(0, equipos, 2):
            h, a = p[k], p[k + 1]; lh = np.exp(.25 + att[h] - dfn[a]); la = np.exp(att[a] - dfn[h]); gh, ga = rng.poisson(lh), rng.poisson(la)
            mh, ma = lh * np.exp(rng.normal(0, ruido)), la * np.exp(rng.normal(0, ruido))
            P = motor["market_probs"](motor["score_matrices"](np.array([mh]), np.array([ma]), np.array([0.0])))
            rows.append(dict(date=d0 + pd.Timedelta(days=r * 7 + k % 5), home=f"T{h}", away=f"T{a}", goals_h=gh, goals_a=ga, league_code="X1",
                             AvgH=1 / (P["L"][0] * 1.05), AvgD=1 / (P["X"][0] * 1.05), AvgA=1 / (P["V"][0] * 1.05), **{"Avg>2.5": 1 / (P["O25"][0] * 1.05), "Avg<2.5": 1 / (P["U25"][0] * 1.05)}))
    return pd.DataFrame(rows).sort_values("date").reset_index(drop=True)


def liga_con_stats(efecto=0.0, seed=2, equipos=18, jornadas=75, serie_a=False):
    """Liga con tiros a puerta que dependen de cada equipo (`efecto`); si serie_a=True, pocas tarjetas y Roma remata mucho."""
    rng = np.random.default_rng(seed); fa = rng.normal(0, efecto, equipos); pe = rng.normal(0, efecto, equipos); rows = []; d0 = pd.Timestamp("2023-08-01", tz="UTC")
    for r in range(jornadas):
        p = rng.permutation(equipos)
        for k in range(0, equipos, 2):
            h, a = p[k], p[k + 1]; sh = rng.poisson(4.5 * np.exp(fa[h] + pe[a])); sa = rng.poisson(3.8 * np.exp(fa[a] + pe[h]))
            th, ta = (rng.poisson(2.1), rng.poisson(1.9)) if serie_a else (rng.poisson(2), rng.poisson(2))
            rows.append(dict(date=d0 + pd.Timedelta(days=r * 5 + k % 3), season="2324" if r < 25 else "2425" if r < 50 else "2526", home=f"T{h}", away=f"T{a}",
                             goals_h=rng.poisson(1.5), goals_a=rng.poisson(1.2), HST=sh, AST=sa, HS=sh * 3, AS=sa * 3, HC=rng.poisson(5), AC=rng.poisson(4), HY=th, AY=ta, HR=0, AR=0,
                             HF=rng.poisson(12), AF=rng.poisson(12), league_code="X1"))
    return pd.DataFrame(rows)
