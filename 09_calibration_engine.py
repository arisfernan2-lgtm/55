# ══════════════════════════════════════════════════════════════════════════
# CELDA 9 — CALIBRATION ENGINE
# ══════════════════════════════════════════════════════════════════════════
def compute_calibration(records: pd.DataFrame, prob_col: str = "prob_model",
                         outcome_col: str = "outcome", n_buckets: int = 10) -> dict:
    """
    records necesita una fila por predicción cerrada con:
      prob_col   = probabilidad que dio el modelo (0-1)
      outcome_col= 1 si ocurrió, 0 si no.
    Devuelve el reliability diagram (por bucket), Brier Score y Log Loss.
    Sin esto, EV/Kelly se calculan sobre probabilidades de calibración
    desconocida (riesgo #2 de la auditoría).
    """
    if records.empty:
        return {"status": "SIN_DATOS", "mensaje": "Aún no hay predicciones cerradas para calibrar."}
    df = records.copy()
    df["bucket"] = pd.cut(df[prob_col], bins=np.linspace(0, 1, n_buckets + 1), include_lowest=True)
    buckets = []
    for b, g in df.groupby("bucket", observed=True):
        if len(g) == 0:
            continue
        buckets.append({
            "rango": f"{b.left:.1f}-{b.right:.1f}", "n": int(len(g)),
            "predicho_promedio": round(float(g[prob_col].mean()) * 100, 1),
            "real_promedio": round(float(g[outcome_col].mean()) * 100, 1),
        })
    p = df[prob_col].clip(1e-6, 1 - 1e-6)
    y = df[outcome_col]
    brier = float(np.mean((p - y) ** 2))
    logloss = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    return {"status": "OK", "buckets": buckets, "brier_score": round(brier, 4),
            "log_loss": round(logloss, 4), "n_total": int(len(df))}

def fit_isotonic_calibrator(records: pd.DataFrame, prob_col: str = "prob_model",
                             outcome_col: str = "outcome", min_samples: int = 150):
    """Solo se ajusta si hay suficientes muestras — con pocas, un calibrador
    isotónico se sobreajusta a sí mismo."""
    if not HAS_SKLEARN or len(records) < min_samples:
        return None
    iso = IsotonicRegression(out_of_bounds="clip")
    iso.fit(records[prob_col], records[outcome_col])
    return iso

print("✅ Calibration Engine listo")
