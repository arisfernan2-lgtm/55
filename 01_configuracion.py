import os
# ══════════════════════════════════════════════════════════════════════════
# CELDA 1 — CONFIGURACIÓN
# ══════════════════════════════════════════════════════════════════════════
API_KEY_FD = os.environ.get("API_KEY_FD", "")  # se lee de los Secrets de GitHub
API_KEY_ODDS = os.environ.get("API_KEY_ODDS", "")  # se lee de los Secrets de GitHub

LEAGUES = {
    "CL":  {"name": "Champions League", "odds_key": "soccer_uefa_champs_league"},
    "PD":  {"name": "La Liga",          "odds_key": "soccer_spain_la_liga"},
    "PL":  {"name": "Premier League",   "odds_key": "soccer_epl"},
    "SA":  {"name": "Serie A",          "odds_key": "soccer_italy_serie_a"},
    "BL1": {"name": "Bundesliga",       "odds_key": "soccer_germany_bundesliga"},
    "FL1": {"name": "Ligue 1",          "odds_key": "soccer_france_ligue_one"},
    "DED": {"name": "Eredivisie",       "odds_key": "soccer_netherlands_eredivisie"},
}

# ── Modelo ────────────────────────────────────────────────────────────────
SIMS = 150_000
DECAY_ALPHA = 0.003
ELO_K = 32
N_FORM = 20
DC_RHO = -0.08
DAYS_AHEAD = 7
RNG_SEED = None            # pon un entero para resultados reproducibles

# ── Corners: sin fuente de datos real, se desactivan explícitamente ───────
CORNERS_ENABLED = False    # actívalo solo cuando tengas histórico real de corners

# ── Gestión de capital ──────────────────────────────────────────────────
KELLY_F = 0.25
MIN_EV = 3.0
MIN_ODDS = 1.40
MAX_ODDS = 10.0
MAX_KELLY = 5.0

# ── Data engine: caché, reintentos ───────────────────────────────────────
CACHE_TTL_MIN = {"hist": 24 * 60, "sched": 60, "odds": 15}   # minutos
MAX_RETRIES = 3
BACKOFF_BASE_SEC = 5

# ── Normalización de nombres de equipo (alias manuales, se amplía a mano) ─
TEAM_ALIASES = {
    # "nombre_fuente_A": "nombre_canonico"
}
FUZZY_MATCH_THRESHOLD = 0.90   # solo como respaldo si no hay match exacto

# ── Smart Score ───────────────────────────────────────────────────────────
SMART_SCORE_WEIGHTS = {"edge": 0.30, "ev": 0.30, "confianza": 0.20, "calibracion": 0.20}
SMART_SCORE_PENALTIES = {"cuota_alta": 0.30, "baja_confianza": 0.40, "fair_odds_mismatch": 0.20}

# ── Diversificación del Top 5 ─────────────────────────────────────────────
MAX_PICKS_SAME_MATCH = 1
MAX_PICKS_SAME_LEAGUE = 2
TOP_N_PICKS = 5

DB_PATH = "/content/tipster_v2.db"

MARKETS = [
    ("1", "L%", "1X2 Local"), ("X", "X%", "1X2 Empate"), ("2", "V%", "1X2 Visitante"),
    ("over_1.5", "O15", "Over 1.5"), ("under_1.5", "U15", "Under 1.5"),
    ("over_2.5", "O25", "Over 2.5"), ("under_2.5", "U25", "Under 2.5"),
    ("over_3.5", "O35", "Over 3.5"),
    ("btts_yes", "BTTS", "BTTS Sí"), ("btts_no", "BTTS_NO", "BTTS No"),
]
print("✅ Configuración V2 cargada")
