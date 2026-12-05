# ══════════════════════════════════════════════════════════════════════════
# CELDA 14 — CONFIGURACIÓN V3
# ══════════════════════════════════════════════════════════════════════════
import io, re

FDUK_BASE = "https://www.football-data.co.uk"
FDUK_LEAGUES = {                       # código del CSV -> nombre
    "E0": "Premier League", "E1": "Championship",
    "SP1": "La Liga", "D1": "Bundesliga", "I1": "Serie A",
    "F1": "Ligue 1", "N1": "Eredivisie", "P1": "Primeira Liga",
    "SC0": "Scottish Premiership", "B1": "Pro League (Bélgica)", "T1": "Süper Lig (Turquía)", "G1": "Super League (Grecia)",
    "SP2": "La Liga 2", "I2": "Serie B", "D2": "2. Bundesliga", "F2": "Ligue 2",
}
FDUK_SEASONS = ["2627", "2526", "2425"]     # más reciente primero
CORNER_LINES = [8.5, 9.5, 10.5, 11.5]
CARD_LINES = [3.5, 4.5, 5.5]
SIMS_V3 = 60_000                            # simulaciones para corners/tarjetas
TREND_WINDOW = 10                           # últimos N partidos para tendencias
MIN_GAMES_CORNERS = 12                      # mínimo de partidos del equipo con corners
print("✅ Configuración V3 cargada")
