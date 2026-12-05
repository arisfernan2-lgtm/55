# ══════════════════════════════════════════════════════════════════════════
# CELDA 21 — CONFIGURACIÓN V4
# ══════════════════════════════════════════════════════════════════════════
import os
from scipy.optimize import minimize, minimize_scalar
from scipy.special import gammaln
from scipy.stats import nbinom

# Más temporadas = mejor ajuste. Si falta alguna, el loader la salta.
FDUK_SEASONS = ["2627", "2526", "2425", "2324", "2223", "2122"]

V4 = {
    "xi": 0.0020,          # decaimiento por día (vida media ≈ 1 año)
    "reg": 2.0,            # contracción de ataque/defensa hacia el promedio (seudo-partidos)
    "shot_w": 0.30,        # peso de los tiros a puerta en el "gol esperado" de entrenamiento
    "pool_a": 0.0,         # peso del modelo propio frente al mercado. Ajustado fuera de muestra:
                           # 0.0 = el mercado ya contiene lo que sabe el modelo (ver evaluate_models_v4)
    "window_days": 1500,   # ventana máxima de histórico
    "refit_days": 14,      # cada cuántos días se reajusta en el backtest
    "min_matches": 120,    # mínimo de partidos por liga para ajustar
    "max_goals": 15,
    "soporte_n0": 100.0,   # tamaño efectivo (Kish, en partidos) que equivale a 100 % de soporte de muestra
    "min_ev_price": 3.0,   # "valor de precio": la MEJOR cuota paga ≥ este % sobre la cuota justa
    "devig": "power",      # método para quitar el margen: "power" o "prop"
}
CORNER_LINES_V4 = [8.5, 9.5, 10.5, 11.5]
CARD_LINES_V4 = [3.5, 4.5, 5.5]
print("✅ Configuración V4 cargada")
