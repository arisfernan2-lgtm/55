# ══════════════════════════════════════════════════════════════════════════
# CELDA 50 — LIQUIDAR: marca cada línea ✔ / ✘ y muestra el historial
# ══════════════════════════════════════════════════════════════════════════
# Ejecútala después de que terminen los partidos (los corners, tarjetas y tiros aparecen en football-data 1-2 días después).
if "hist" not in globals():
    hist = fetch_fduk_history()
liquidar_boletos(hist)
liquidar_clv(hist)       # mide el CLV con las cuotas de cierre de los partidos ya jugados
resumen_clv()
liquidar_consejos(hist)  # también marca los consejos que el sistema registró solo
ver_boletos()           # ver_boletos("PENDIENTE") para ver solo los abiertos
historial_boletos()     # aciertos por tipo de línea, ROI y si el modelo se cumple; también exporta un CSV a tu Drive
calibracion_consejos()  # ¿se cumplen las probabilidades de los consejos del sistema?
if "analisis" in globals():       # regenera el JSON del panel con la pestaña Registro actualizada
    analisis["registro"] = armar_registro()
    analisis["resultados"] = armar_resultados(hist)
    export_dashboard_v4(analisis, comparacion if "comparacion" in globals() else None)
