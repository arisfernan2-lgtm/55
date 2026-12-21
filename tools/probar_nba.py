import sys, datetime as dt
sys.path.insert(0, "nba")
import nba_core as N
P = N.bajar_temporadas()
fin = [p for p in P.values() if p["final"]]
print("RESULTADO partidos:", len(P), "finales:", len(fin), "temporadas:", sorted({N.temporada_de(p["fecha"]) for p in P.values()}))
print("RESULTADO ejemplo:", fin[-1] if fin else None)
est, bt = N.construir_estado(list(P.values()))
print("RESULTADO backtest:", {k: v for k, v in N.evaluar_backtest(bt).items() if k != "tramos"})
