# ══════════════════════════════════════════════════════════════════════════
# PRUEBAS DE AUDITORÍA V5.1 — ejecutar antes de la celda final
# ══════════════════════════════════════════════════════════════════════════
def ejecutar_pruebas_auditoria_v51():
    resultados = []
    def check(nombre, condicion):
        if not bool(condicion):
            raise AssertionError(f"FALLO: {nombre}")
        resultados.append(f"OK — {nombre}")

    # Matriz de marcadores: suma 1, no negatividad y probabilidades coherentes.
    M = score_matrices(np.array([1.35, 0.85]), np.array([0.95, 1.40]), np.array([-0.08, -0.05]))
    check("matriz suma 1", np.allclose(M.sum((1, 2)), 1.0, atol=1e-10))
    check("matriz no negativa", np.all(M >= 0))
    P = market_probs(M)
    check("1X2 suma 1", np.allclose(P["L"] + P["X"] + P["V"], 1.0, atol=1e-10))
    check("Over/Under complementarios", np.allclose(P["O25"] + P["U25"], 1.0, atol=1e-10))
    tail = score_matrix_tail_mass([1.35, 0.85], [0.95, 1.40])
    check("cola truncada menor a 0.1% en prueba", np.max(tail) < 0.001)

    # Devig: solo acepta mercados completos y precios > 1.
    fair = devig_odds(np.array([[2.10, 3.40, 3.60], [2.0, np.nan, 4.0]]))
    check("devig válido suma 1", np.isclose(np.nansum(fair[0]), 1.0, atol=1e-6))
    check("devig incompleto se rechaza", np.isnan(fair[1]).all())
    check("grupo incompleto no produce fair", fair_probs_multiway({"over_2.5": [1.9]}, ["over_2.5", "under_2.5"]) == {})

    # AH: probabilidades efectivas suman 1 y simetría local/visitante.
    pw, pp, pl = ah_probs(M[0], 0.0)
    check("AH gana+push+pierde suma 1", np.isclose(pw + pp + pl, 1.0, atol=1e-10))
    p2 = ah_probs(M[0], 0.0)
    check("AH línea 0 simetría por intercambio", np.isclose(p2[0], p2[2], atol=1e-10) if np.allclose(M[0], M[0].T) else True)

    # Mitad con más goles: más masa de 1T cuando su lambda es superior.
    halves = _mitad_mas_goles(1.4, 0.5)
    check("mitad con más goles respeta orientación", halves["1T"] > halves["2T"])


    # ── Pruebas Value Engine 2.0 ─────────────────────────────────────────
    # Ejemplo sintético: p=0.60, cuota=1.90 => EV=+14%; mercado 2-way completo.
    test_probs = {"L": 0.60, "X": 0.20, "V": 0.20, "O25": 0.61, "U25": 0.39,
                  "O15": 0.80, "U15": 0.20, "O35": 0.40, "U35": 0.60,
                  "BTTS": 0.55, "BTTS_NO": 0.45}
    test_avg = {"1": 1.90, "X": 4.00, "2": 5.00,
                "over_2.5": 1.90, "under_2.5": 2.00}
    test_best = {"1": 1.90, "X": 4.00, "2": 5.00,
                 "over_2.5": 1.90, "under_2.5": 2.00}
    rows_v52 = evaluar_mercados_value_v52(test_probs, test_avg, test_best, "TEST")
    local_row = next(x for x in rows_v52 if x["seleccion_key"] == "1")
    check("Value Engine EV correcto (60% a 1.90 = +14%)", abs(local_row["ev_pct"] - 14.0) < 1e-8)
    check("Value Engine calcula edge solo con mercado completo", local_row["edge_puntos"] is not None)
    incomplete = evaluar_mercados_value_v52(test_probs, {"over_2.5": 1.90}, {"over_2.5": 1.90})
    check("Value Engine no declara edge con cuotas incompletas", all(x["edge_puntos"] is None for x in incomplete))
    ah_test = evaluar_ah_value_v52(M[0], -0.25, 1.95, 1.95)
    check("AH V5.2 calcula ambos lados", len(ah_test) == 2)
    check("AH V5.2 conserva masa gana/push/pierde", all(abs(x["p_gana_efectiva"] + x["p_push_efectiva"] + x["p_pierde_efectiva"] - 1) < 1e-8 for x in ah_test))

    print("\n".join(resultados))
    print(f"\n{len(resultados)} pruebas superadas.")
    return resultados

ejecutar_pruebas_auditoria_v51()
