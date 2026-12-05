# ══════════════════════════════════════════════════════════════════════════
# CELDA 2 — NORMALIZACIÓN DE NOMBRES (parte del Data Engine)
# ══════════════════════════════════════════════════════════════════════════
_SUFFIXES = [" fc", " cf", " sd", " sc", " ac", " afc", " cd", " ud", " calcio"]

def normalize_team_name(name: str) -> str:
    """Minúsculas, sin acentos, sin sufijos de club comunes, sin espacios extra."""
    n = unicodedata.normalize("NFKD", name.lower()).encode("ascii", "ignore").decode()
    n = n.strip()
    for suf in _SUFFIXES:
        if n.endswith(suf):
            n = n[: -len(suf)].strip()
    return TEAM_ALIASES.get(n, n)

def teams_match(a: str, b: str) -> Tuple[bool, bool]:
    """
    Devuelve (match, es_fuzzy). Primero intenta match exacto tras normalizar
    (reemplaza la heurística de substring del V1, que podía confundir
    'Real Madrid' con 'Real Sociedad'). Si no hay match exacto, usa similitud
    de texto como respaldo y marca es_fuzzy=True para que el caller reduzca
    la confianza de ese emparejamiento.
    """
    na, nb = normalize_team_name(a), normalize_team_name(b)
    if na == nb:
        return True, False
    ratio = difflib.SequenceMatcher(None, na, nb).ratio()
    return ratio >= FUZZY_MATCH_THRESHOLD, True

print("✅ Normalización de nombres lista")
