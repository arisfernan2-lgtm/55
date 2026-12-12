# ══════════════════════════════════════════════════════════════════════════
# CELDA 29 — ACTUALIZAR TODO (un solo clic)
# Baja datos → liquida boletos/CLV/consejos → corre el modelo → registra selecciones → genera el JSON.
# Ejecútala 1-2 veces al día. Cada paso va protegido: si uno falla, los demás siguen y al final ves el resumen.
# ══════════════════════════════════════════════════════════════════════════
COMPARAR = False     # True = recalcula la comparación fuera de muestra (tarda varios minutos; con una vez por semana basta)
SELECCIONES = True  # amistosos y UEFA Nations League (modelo propio). Si falta el calendario, añade partidos en SEL_MANUAL (celda 57)
VALIDAR = True      # validación por mercado (tarda unos minutos la primera vez; luego usa caché de 14 días)
CON_V3 = False       # solo aplica si COMPARAR=True

_estado = []
def _paso(nombre, fn, critico=False):
    try:
        r = fn()
        _estado.append((nombre, "OK", ""))
        return r
    except Exception as e:
        _estado.append((nombre, "FALLÓ", f"{type(e).__name__}: {str(e)[:120]}"))
        print(f"  ⚠ {nombre} falló: {type(e).__name__}: {str(e)[:200]}")
        if critico:
            raise
        return None

_paso("Drive", montar_drive)                       # sin Drive los boletos/CLV no persisten entre sesiones
hist = _paso("Datos históricos", fetch_fduk_history, critico=True)
_hc = _paso("Resultados recientes", lambda: completar_historico(hist))      # lo de ayer, que football-data publica tarde
if _hc is not None: hist = _hc
if SELECCIONES:
    _paso("Datos de selecciones", cargar_selecciones)          # resultados + estadísticas (corners, tarjetas…) con caché en Drive
hist_liq = hist if (not SELECCIONES or SEL_DF is None) else pd.concat([hist, SEL_DF], ignore_index=True)   # para liquidar también partidos de selecciones

# 1) cerrar lo pendiente con los resultados nuevos (antes de registrar lo de hoy)
_paso("Liquidar boletos", lambda: liquidar_boletos(hist_liq))
_paso("Medir CLV", lambda: liquidar_clv(hist_liq))
_paso("Liquidar consejos", lambda: liquidar_consejos(hist_liq))

# 2) modelo y panel
fixtures = _paso("Fixtures y cuotas", lambda: fetch_fixtures_completos(hist), critico=True)
_pm = _paso("Peso modelo-mercado", lambda: ajustar_peso_mercado(hist))      # 0 = solo mercado; sube solo si el modelo aporta fuera de muestra
analisis = _paso("Modelo V4", lambda: run_analysis_v4(history=hist, fixtures=fixtures), critico=True)
if _pm and analisis: analisis["peso_mercado"] = _pm
_pp = _paso("Parámetros validados", lambda: optimizar_parametros(hist))   # k y umbrales probados fuera de muestra (caché 14 días)
if _pp and analisis: analisis["parametros"] = _pp
for _n, _f in [("Champions", agregar_champions), ("Motor 55 (contexto)", agregar_motor55), ("Equipos", agregar_equipos),
               ("Perfil y consejos", agregar_perfil_y_consejos), ("Tendencias", agregar_tendencias), ("Duelo de fortalezas", agregar_duelo), ("Calibración de consejos", calibrar_consejos), ("AH y 1T", agregar_ah_ht)] + ([("Selecciones", agregar_selecciones)] if SELECCIONES else []) + [("Árbitros", agregar_arbitros), ("Casas y movimiento", agregar_casas), ("Últimos 5 partidos", agregar_ultimos5), ("Ranking de equipos", agregar_ranking_equipos), ("Atajadas del portero", agregar_portero)]:
    _a = _paso(_n, lambda f=_f: f(analisis, hist))
    if _a is not None: analisis = _a
_a = _paso("Value Engine", lambda: agregar_value_engine_v52(analisis))
if _a is not None: analisis = _a

_a = _paso("Validación por mercado", lambda: agregar_validacion(analisis, hist)) if VALIDAR else None
if _a is not None: analisis = _a

# 3) registrar selecciones de hoy (alimentan el CLV)
_paso("Registrar consejos", lambda: registrar_consejos(analisis))
_paso("Registrar CLV", lambda: registrar_clv(analisis))
if RECON_CFG["activo"]: _paso("Historial reconstruido", lambda: reconstruir_consejos(hist, hist_liq=hist_liq))   # rellena los jugados de las últimas semanas (solo la 1.ª vez tarda)
_r = _paso("Registro del panel", armar_registro)
if _r is not None: analisis["registro"] = _r
_r = _paso("Resultados recientes", lambda: armar_resultados(hist))
if _r is not None: analisis["resultados"] = _r
analisis["resultados"] = (analisis.get("resultados") or []) + (analisis.get("resultados_sel") or [])

# 4) comparación (opcional) y exportación
if COMPARAR:
    comparacion = _paso("Comparación fuera de muestra", lambda: evaluate_models_v4(hist, with_v3=CON_V3))
elif "comparacion" not in globals():
    comparacion = None
_paso("Exportar JSON", lambda: export_dashboard_v4(analisis, comparacion), critico=True)   # descarga dashboard_v4_data.json
_paso("Auditoría de datos", lambda: auditar(hist))   # deja data/auditoria.json (errores del propio sistema)
_paso("Picks de hoy", lambda: picks_de_hoy(analisis))   # data/picks_hoy.json: ya filtrado, para Hermes/Telegram
_paso("Excel de registro", exportar_excel)   # después del JSON: así el panel nunca depende del Excel (Chrome pide permiso para la 2.ª descarga)

# 5) resumen
print("\n" + "═" * 60 + "\nRESUMEN DE ACTUALIZAR TODO")
for n, e, d in _estado:
    print(f"  {'✔' if e == 'OK' else '✘'} {n}" + (f"  — {d}" if d else ""))
print("═" * 60)
_paso("Resumen CLV", resumen_clv)
if comparacion:
    pd.set_option("display.width", 200)
    print(pd.DataFrame(comparacion["goles"]).T[["logloss_1x2", "rps", "logloss_O25", "logloss_O15", "logloss_O35", "logloss_BTTS"]])
ve = pd.DataFrame([r for m in analisis["matches"] for r in m.get("value_engine", [])])
if len(ve):
    print("\nTOP 10 — VALUE ENGINE (provisionales, no son picks garantizados):")
    cols = [c for c in ["partido", "mercado", "prob_modelo", "prob_justa_mercado", "edge_puntos", "cuota_referencia", "ev_pct", "sd_pts", "decision", "estado"] if c in ve.columns]
    display(ve.sort_values("ev_pct", ascending=False)[cols].head(10))
print("\n➡ Carga dashboard_v4_data.json en el panel. Después de los partidos, vuelve a correr esta misma celda.")
