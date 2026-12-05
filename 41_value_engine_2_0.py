# ══════════════════════════════════════════════════════════════════════════
# CELDA NUEVA — VALUE ENGINE 2.0 (V5.2)
# ══════════════════════════════════════════════════════════════════════════
# Evalúa mercados SOLO cuando hay probabilidad del modelo y cuotas comparables.
# EV para mercados binarios/multiway sin push: p_modelo * cuota - 1.
# Para AH se usa EV = P(ganancia efectiva)*(cuota-1) - P(pérdida efectiva).
# El consenso justo se calcula con las cuotas PROMEDIO de todos los lados.

VALUE_V52_CONFIG = {
    "min_ev_pct": 3.0,             # filtro inicial, NO garantía de rentabilidad
    "min_edge_pts": 1.0,           # diferencia mínima vs prob. justa del mercado (puntos porcentuales)
    "min_odds": 1.30,
    "max_odds": 15.0,
    "max_edge_pts": 8.0,           # un desacuerdo mayor con el mercado suele ser un error del modelo o información que no vemos (lesiones)
    "kelly_fraction": 0.10,        # solo referencia teórica; por defecto 10% Kelly
    "max_kelly_pct": 1.0,          # límite conservador de exposición teórica
    "calibrated_markets": set(),  # añadir aquí mercados validados OOS; vacío = todos provisionales
}

_VALUE_MARKET_MAP_V52 = {
    "1": ("L", "1X2 Local", ["1", "X", "2"]),
    "X": ("X", "1X2 Empate", ["1", "X", "2"]),
    "2": ("V", "1X2 Visitante", ["1", "X", "2"]),
    "over_1.5": ("O15", "Over 1.5", ["over_1.5", "under_1.5"]),
    "under_1.5": ("U15", "Under 1.5", ["over_1.5", "under_1.5"]),
    "over_2.5": ("O25", "Over 2.5", ["over_2.5", "under_2.5"]),
    "under_2.5": ("U25", "Under 2.5", ["over_2.5", "under_2.5"]),
    "over_3.5": ("O35", "Over 3.5", ["over_3.5", "under_3.5"]),
    "under_3.5": ("U35", "Under 3.5", ["over_3.5", "under_3.5"]),
    "btts_yes": ("BTTS", "BTTS Sí", ["btts_yes", "btts_no"]),
    "btts_no": ("BTTS_NO", "BTTS No", ["btts_yes", "btts_no"]),
}

def _v52_valid_price(x):
    try:
        x = float(x)
        return bool(np.isfinite(x) and VALUE_V52_CONFIG["min_odds"] <= x <= VALUE_V52_CONFIG["max_odds"])
    except (TypeError, ValueError):
        return False

def _v52_fair_group(odds_avg, group):
    """Probabilidades de consenso sin margen. Requiere todos los lados del mercado."""
    if not isinstance(odds_avg, dict) or any(k not in odds_avg or not _v52_valid_price(odds_avg[k]) for k in group):
        return {}
    # V4 fixtures guarda un float por selección; el Value Engine V2 legado recibía listas.
    odds_as_lists = {k: [float(odds_avg[k])] for k in group}
    return fair_probs_multiway(odds_as_lists, group)

def _v52_kelly(prob, odds):
    if not (0 < prob < 1) or not _v52_valid_price(odds):
        return 0.0
    b = odds - 1.0
    full = max(0.0, (b * prob - (1.0 - prob)) / b)
    pct = 100.0 * full * VALUE_V52_CONFIG["kelly_fraction"]
    return round(min(pct, VALUE_V52_CONFIG["max_kelly_pct"]), 3)

def evaluar_mercados_value_v52(prob_modelo, odds_avg, odds_best=None, match_name=""):
    """Devuelve una fila por selección. odds_* son diccionarios key -> cuota decimal.
    odds_best se compara contra consenso justo derivado de odds_avg; si falta usa odds_avg.
    """
    odds_avg = odds_avg or {}; odds_best = odds_best or {}
    rows = []
    for key, (pkey, label, group) in _VALUE_MARKET_MAP_V52.items():
        if pkey not in prob_modelo:
            continue
        try:
            p = float(prob_modelo[pkey])
        except (TypeError, ValueError):
            continue
        if not np.isfinite(p) or not 0.0 <= p <= 1.0:
            continue
        price = odds_best.get(key, odds_avg.get(key))
        if not _v52_valid_price(price):
            continue
        price = float(price)
        fair_group = _v52_fair_group(odds_avg, group)
        fair_p = fair_group.get(key)
        ev = (p * price - 1.0) * 100.0
        edge = (p - fair_p) * 100.0 if fair_p is not None else None
        meets_ev = ev >= VALUE_V52_CONFIG["min_ev_pct"]
        meets_edge = edge is not None and edge >= VALUE_V52_CONFIG["min_edge_pts"]
        calibrated = label in VALUE_V52_CONFIG["calibrated_markets"]
        if fair_p is None:
            status = "DATOS INSUFICIENTES: mercado incompleto"
        elif not meets_ev or not meets_edge:
            status = "SIN VALOR SEGÚN LOS FILTROS"
        elif calibrated:
            status = "CANDIDATO: mercado con validación OOS declarada"
        else:
            status = "CANDIDATO PROVISIONAL: falta validar calibración OOS"
        rows.append({
            "partido": match_name, "mercado": label, "seleccion_key": key,
            "prob_modelo": round(p, 4), "prob_justa_mercado": None if fair_p is None else round(float(fair_p), 4),
            "edge_puntos": None if edge is None else round(float(edge), 2),
            "cuota_referencia": round(price, 3),
            "origen_cuota": "mejor_precio_del_feed" if key in odds_best else "cuota_promedio_del_feed",
            "cuota_justa_modelo": round(1.0 / p, 3) if p > 0 else None,
            "ev_pct": round(ev, 2), "kelly_teorico_pct_capado": _v52_kelly(p, price),
            "estado": status, "calibrado_OOS": bool(calibrated),
            "cuotas_promedio_completas": bool(fair_p is not None),
        })
    return sorted(rows, key=lambda r: (r["estado"].startswith("CANDIDATO"), r["ev_pct"]), reverse=True)

def evaluar_ah_value_v52(M, handicap_local, cuota_local, cuota_visitante=None):
    """Evalúa AH local (h) y, opcionalmente, visitante (-h) desde una matriz score.
    ah_probs representa cuartos como fracciones de ganancia/devolución/pérdida.
    """
    out = []
    sides = [("Local", float(handicap_local), cuota_local, M)]
    if cuota_visitante is not None:
        sides.append(("Visitante", -float(handicap_local), cuota_visitante, np.asarray(M).T))
    for side, h, odds, matrix in sides:
        if not _v52_valid_price(odds):
            continue
        pw, pp, pl = ah_probs(matrix, h)
        ev = (pw * (float(odds) - 1.0) - pl) * 100.0
        denom = pw + pl
        fair_odds = (1.0 + pl / pw) if pw > 0 else None
        out.append({"lado": side, "handicap": h, "cuota": float(odds),
                    "p_gana_efectiva": round(pw, 5), "p_push_efectiva": round(pp, 5),
                    "p_pierde_efectiva": round(pl, 5), "cuota_justa": None if fair_odds is None else round(fair_odds, 3),
                    "ev_pct": round(ev, 2), "prob_ganar_condicional_sin_push": None if denom <= 0 else round(pw / denom, 5),
                    "estado": "CANDIDATO PROVISIONAL: requiere cuotas completas y backtest AH" if ev >= VALUE_V52_CONFIG["min_ev_pct"] else "SIN VALOR SEGÚN EV"})
    return out

_VE_SD_KEY = {"L": "local", "X": "empate", "V": "visitante", "O15": "o15", "U15": "o15", "O25": "o25", "U25": "o25",
              "O35": "o35", "U35": "o35", "BTTS": "btts", "BTTS_NO": "btts"}

def agregar_value_engine_v52(analisis):
    """Evalúa cada partido con la probabilidad del MODELO PURO (lm_local/lm_visit), no con los λ ya mezclados con el mercado:
    con pool_a=0 esos λ salen de las cuotas y el 'edge' contra el mercado sería cero por construcción."""
    n_eval = n_prov = n_pasa = n_val = 0; z = _z80()
    for mm in analisis.get("matches", []):
        try:
            if mm.get("lm_local") is not None and mm.get("lm_visit") is not None:
                lh, la, fuente = float(mm["lm_local"]), float(mm["lm_visit"]), "modelo puro"
            else:
                lh, la, fuente = float(mm["lambda_local"]), float(mm["lambda_visit"]), "λ del partido (puede venir del mercado)"
            M = score_matrices([lh], [la], float(mm.get("rho", 0.0)))[0]
            P = market_probs(M[None, ...]); probs = {k: float(v[0]) for k, v in P.items()}
            q = mm.get("cuotas_value_engine", {}); inc = mm.get("incert", {}) or {}
            rows = evaluar_mercados_value_v52(probs, q.get("promedio", {}), q.get("mejor", {}), mm.get("partido", ""))
            conf = float(mm.get("confianza") or 0.0)
            for r in rows:
                pkey = _VALUE_MARKET_MAP_V52[r["seleccion_key"]][0]; sd = inc.get(_VE_SD_KEY.get(pkey, ""))
                r["fuente_prob"] = fuente
                if sd is not None:
                    dec, mot = decidir_v4(conf, float(sd), r["prob_modelo"], r["prob_justa_mercado"])
                    if dec == "APOSTAR" and (r["edge_puntos"] or 0) > VALUE_V52_CONFIG["max_edge_pts"]:
                        dec = "OBSERVAR"; mot = mot + [f"desacuerdo enorme con el mercado (+{r['edge_puntos']:.0f} pts): revisa lesiones o cuotas mal copiadas"]
                    r["sd_pts"] = round(float(sd) * 100, 1); r["decision"] = dec; r["motivos"] = mot
                    r["kelly_conservador_pct"] = _v52_kelly(max(r["prob_modelo"] - z * float(sd), 0.0), r["cuota_referencia"]) if dec == "APOSTAR" else 0.0
                n_eval += 1; n_prov += r["estado"].startswith("CANDIDATO PROVISIONAL"); n_val += r["estado"].startswith("CANDIDATO: mercado")
                n_pasa += (r["estado"].startswith("CANDIDATO") and r.get("decision") == "APOSTAR")
            mm["value_engine"] = rows
            mm["value_engine_nota"] = "Probabilidad del modelo puro frente al consenso sin margen. Provisional hasta validar fuera de muestra."
        except Exception as exc:
            mm["value_engine"] = []; mm["value_engine_error"] = str(exc)
    analisis["value_engine"] = {"n_selecciones_evaluadas": n_eval, "n_candidatos_provisionales": int(n_prov), "n_candidatos_validados": int(n_val),
        "n_pasan_filtro_incertidumbre": int(n_pasa), "config": {k: (sorted(v) if isinstance(v, set) else v) for k, v in VALUE_V52_CONFIG.items()},
        "advertencia": "EV y edge son estimaciones sujetas a calibración, calidad de cuotas y error muestral; no son garantía de beneficio. En las pruebas, el mercado le ganó al modelo en 1X2."}
    print(f" 📈 Value Engine 2.0: {n_eval} selecciones | {n_prov} candidatos provisionales | {n_pasa} pasan además el filtro de incertidumbre | {n_val} validados")
    return analisis

# Prueba manual opcional AH: introduce cuota real de ambos lados y línea local.
def probar_ah_value_v52(lambda_local=1.35, lambda_visitante=1.05, rho=-0.06,
                         handicap_local=-0.25, cuota_local=1.95, cuota_visitante=1.95):
    M = score_matrices([lambda_local], [lambda_visitante], [rho])[0]
    return pd.DataFrame(evaluar_ah_value_v52(M, handicap_local, cuota_local, cuota_visitante))

print("✅ Value Engine 2.0 cargado: 1X2 · O/U goles · BTTS · AH (con cuotas introducidas)")
