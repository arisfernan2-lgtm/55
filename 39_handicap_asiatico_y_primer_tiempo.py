# ═══════════════════════════════════════════════════════════
# CELDA 54 — HÁNDICAP ASIÁTICO Y PRIMER TIEMPO (integración al análisis)
# ═══════════════════════════════════════════════════════════
def agregar_ah_ht(analisis: dict, hist: pd.DataFrame) -> dict:
    """Añade a cada partido su tabla de hándicap asiático ('ah') y su bloque de primer tiempo ('ht')."""
    fr = ht_fracciones(hist); rho_eu = float(analisis.get("modelo_eu", {}).get("rho", 0.0)); n = 0
    for mm in analisis.get("matches", []):
        try:
            lh, la = float(mm["lambda_local"]), float(mm["lambda_visit"]); rho = float(mm.get("rho", rho_eu))
            code = str(mm["id"]).split("_")[0]
            M = score_matrices([lh], [la], rho)[0]
            mm["ah"] = ah_tabla(M)
            mm["ht"] = ht_bloque(lh, la, fr.get(code, fr["_global"]), mm.get("perfil"))
            n += 1
        except Exception as e:
            print(f"  ⚠️ AH/1T omitido en {mm.get('partido')}: {e}")
    analisis["ht_fracciones"] = {k: {kk: round(vv, 3) if isinstance(vv, float) else vv for kk, vv in v.items()} for k, v in fr.items()}
    print(f" ⚖️ Hándicap asiático y primer tiempo para {n} partidos (1T ≈ {fr['_global']['fh'] * 100:.0f}% de goles del local y {fr['_global']['fa'] * 100:.0f}% del visitante)")
    return analisis

print("✅ Integración AH/1T lista")
