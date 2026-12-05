# ══════════════════════════════════════════════════════════════════════════
# CELDA 4 — TEAM ENGINE (ELO general + local/visitante, forma, calidad rival)
# ══════════════════════════════════════════════════════════════════════════
def elo_update(elo: dict, home: str, away: str, gh: int, ga: int, k: float = ELO_K) -> dict:
    """ELO estilo FIFA con multiplicador de margen (se conserva del V1)."""
    rh, ra = elo.get(home, 1500.0), elo.get(away, 1500.0)
    e_h = 1 / (1 + 10 ** ((ra - rh) / 400))
    s_h = 1.0 if gh > ga else (0.5 if gh == ga else 0.0)
    diff = abs(gh - ga)
    margin = (np.log(diff + 1) * 1.5 + 1.0) if diff > 0 else 1.0
    k_adj = k * margin
    elo[home] = rh + k_adj * (s_h - e_h)
    elo[away] = ra + k_adj * ((1 - s_h) - (1 - e_h))
    return elo

def build_elo_split(df: pd.DataFrame, as_of_date: Optional[pd.Timestamp] = None) -> dict:
    """
    Devuelve {team: {"general": x, "home": y, "away": z}}.
    'general' se actualiza con todos los partidos (para calidad de rival);
    'home'/'away' solo con partidos jugados en ese rol — corrige que el V1
    usaba un único ELO para ambos roles.
    Si as_of_date se pasa, solo usa partidos ANTERIORES a esa fecha (necesario
    para el Backtest Engine, evita fuga de información del futuro).
    """
    d = df if as_of_date is None else df[df["date"] < as_of_date]
    teams = pd.concat([d["home"], d["away"]]).unique() if not d.empty else []
    general = {t: 1500.0 for t in teams}
    home_r = {t: 1500.0 for t in teams}
    away_r = {t: 1500.0 for t in teams}
    for _, r in d.sort_values("date").iterrows():
        general = elo_update(general, r["home"], r["away"], r["goals_h"], r["goals_a"])
        # ratings de rol: solo se actualiza el rating del rol jugado por cada equipo
        home_r[r["home"]] = home_r.get(r["home"], 1500.0)
        away_r[r["away"]] = away_r.get(r["away"], 1500.0)
        tmp = {r["home"]: home_r[r["home"]], r["away"]: 1500.0}
        tmp = elo_update(tmp, r["home"], r["away"], r["goals_h"], r["goals_a"])
        home_r[r["home"]] = tmp[r["home"]]
        tmp2 = {r["home"]: 1500.0, r["away"]: away_r[r["away"]]}
        tmp2 = elo_update(tmp2, r["home"], r["away"], r["goals_h"], r["goals_a"])
        away_r[r["away"]] = tmp2[r["away"]]
    return {t: {"general": general.get(t, 1500.0), "home": home_r.get(t, 1500.0), "away": away_r.get(t, 1500.0)} for t in teams}

def team_confidence(df: pd.DataFrame, team: str, as_of_date: Optional[pd.Timestamp] = None) -> float:
    """% de confianza (0-100) según cuántos partidos reales tenemos del equipo. Se usa
    en Value/Smart Ranking para penalizar equipos con poco histórico (el V1 lo mostraba
    pero no lo usaba en el cálculo)."""
    d = df if as_of_date is None else df[df["date"] < as_of_date]
    n = len(d[(d["home"] == team) | (d["away"] == team)])
    return round(min(100, n / 18 * 100), 1)

def compute_lambdas_v2(df: pd.DataFrame, home: str, away: str, elo_split: dict,
                        as_of_date: Optional[pd.Timestamp] = None) -> Tuple[float, float]:
    """
    Igual que compute_lambdas del V1 (ataque×defensa×liga×home×ELO con time decay)
    más dos ajustes:
      - home_adv por equipo (calculado de su propio histórico de local) en vez del
        HOME_ADV=0.25 global fijo del V1.
      - ajuste de ELO usando el ELO de ROL (home/away), no el general.
    """
    d = df if as_of_date is None else df[df["date"] < as_of_date]
    if d.empty:
        return 1.0, 1.0
    avg_g = max(0.5, (d["goals_h"].mean() + d["goals_a"].mean()) / 2)
    today = as_of_date if as_of_date is not None else pd.Timestamp.now(tz="UTC")

    def team_stats(team: str) -> Tuple[float, float]:
        mask = (d["home"] == team) | (d["away"] == team)
        hist = d[mask].tail(N_FORM).copy()
        if hist.empty:
            return 1.0, 1.0
        hist["days"] = (today - hist["date"]).dt.days.clip(lower=1)
        hist["decay"] = np.exp(-DECAY_ALPHA * hist["days"])
        gf, gc, w = [], [], []
        for _, r in hist.iterrows():
            if r["home"] == team:
                gf.append(r["goals_h"]); gc.append(r["goals_a"])
            else:
                gf.append(r["goals_a"]); gc.append(r["goals_h"])
            w.append(r["decay"])
        w, gf, gc = np.array(w), np.array(gf), np.array(gc)
        sw = w.sum()
        if sw == 0:
            return 1.0, 1.0
        return max(0.2, float(np.dot(gf, w) / sw / avg_g)), max(0.2, float(np.dot(gc, w) / sw / avg_g))

    def team_home_adv(team: str) -> float:
        """Ventaja de local propia del equipo: goles de local vs. goles de visitante,
        acotada para no disparar con muestras chicas."""
        home_games = d[d["home"] == team].tail(N_FORM)
        away_games = d[d["away"] == team].tail(N_FORM)
        if len(home_games) < 5 or len(away_games) < 5:
            return 0.25  # fallback = valor global del V1 si no hay muestra suficiente
        adv = (home_games["goals_h"].mean() - away_games["goals_a"].mean()) / max(0.5, avg_g)
        return float(np.clip(adv, 0.05, 0.45))

    att_h, def_h_suf = team_stats(home)
    att_a, def_a_suf = team_stats(away)
    home_adv = team_home_adv(home)

    l_h = att_h * def_a_suf * avg_g * (1.0 + home_adv)
    l_a = att_a * def_h_suf * avg_g

    elo_h_role = elo_split.get(home, {}).get("home", 1500)
    elo_a_role = elo_split.get(away, {}).get("away", 1500)
    elo_delta = (elo_h_role - elo_a_role) / 1000
    l_h = max(0.10, l_h + elo_delta * 0.25)
    l_a = max(0.10, l_a - elo_delta * 0.25)
    return round(l_h, 4), round(l_a, 4)

print("✅ Team Engine listo")
