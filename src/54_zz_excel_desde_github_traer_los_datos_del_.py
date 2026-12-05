# ══════════════════════════════════════════════════════════════════════════
# CELDA 66c — TRAER A TU DRIVE LO QUE YA CALCULÓ GITHUB (partidos anteriores, resultados y consejos)
# ══════════════════════════════════════════════════════════════════════════
# GitHub corre solo 2 veces al día y guarda sus consejos (con resultado). Esta función los mezcla con tu registro de Drive
# (sin tocar tus boletos ni tus marcas del Excel) y regenera registro_55.xlsx. Así no tienes que correr todo el modelo en Colab.
GITHUB_CFG = {"repo": "arisfernan2-lgtm/55", "rama": "main"}

def traer_de_github(repo=None, rama=None):
    repo = repo or GITHUB_CFG["repo"]; rama = rama or GITHUB_CFG["rama"]
    r = requests.get(f"https://raw.githubusercontent.com/{repo}/{rama}/data/boletos.json", timeout=90)
    r.raise_for_status(); remoto = r.json()
    db = _cargar(); db.setdefault("consejos", [])
    idx = {(c["match_id"], c["mercado"]): c for c in db["consejos"]}; nuevos = cerrados = 0
    for c in remoto.get("consejos", []):
        k = (c["match_id"], c["mercado"]); loc = idx.get(k)
        if loc is None:
            db["consejos"].append(c); idx[k] = c; nuevos += 1
        elif loc.get("resultado") is None and c.get("resultado") is not None:
            loc["resultado"] = c["resultado"]; loc["detalle"] = c.get("detalle", ""); cerrados += 1
    db["recon_hecho"] = sorted(set(db.get("recon_hecho", [])) | set(remoto.get("recon_hecho", [])))[-RECON_CFG["max_ids"]:]
    _guardar(db)
    print(f" ⬇ GitHub → Drive: {nuevos} consejos nuevos · {cerrados} resultados puestos · total {len(db['consejos'])}")
    return nuevos, cerrados

def excel_desde_github():
    """Un solo paso: monta Drive, trae lo de GitHub y deja registro_55.xlsx actualizado (tus marcas y cuotas se conservan)."""
    montar_drive()
    try:
        traer_de_github()
    except Exception as e:
        print(f" ⚠ No pude traer los datos de GitHub ({type(e).__name__}: {str(e)[:100]}). Se usa lo que ya tienes en Drive.")
    return exportar_excel()

print("✅ Excel desde GitHub listo")
