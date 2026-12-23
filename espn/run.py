"""Uso: python espn/run.py [--dias 3] [--datos data/espn_futbol.json] [--resumen data/espn_resumen.json]"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(__file__))
import espn_futbol as E
ap = argparse.ArgumentParser()
ap.add_argument("--dias", type=int, default=3); ap.add_argument("--datos", default="data/espn_futbol.json"); ap.add_argument("--resumen", default="data/espn_resumen.json")
a = ap.parse_args()
n, tot = E.sincronizar(a.datos, dias=a.dias)
o = E.escribir_resumen(a.datos, a.resumen)
print(f"ESPN fútbol: {n} partidos nuevos, {tot} guardados, {len(o['jug'])} jugadores con >=3 partidos ({o['desde']} a {o['hasta']})")
import observacion as O
ob = O.actualizar(a.datos, "data/obs_jugadores.json", "data/obs_resumen.json")
print(f"Observación jugadores: {ob['total']} registros, {ob['cerrados']} cerrados, {ob['pendientes']} pendientes")
