from scipy.stats import poisson
# ══════════════════════════════════════════════════════════════════════════
# CELDA 23 — MATRIZ DE MARCADORES EXACTA Y MERCADOS (sin simulación)
# ══════════════════════════════════════════════════════════════════════════
_G = np.arange(V4["max_goals"] + 1)
_GL = gammaln(_G + 1)
_I, _J = np.meshgrid(_G, _G, indexing="ij")
_MASK = {"L": (_I > _J), "X": (_I == _J), "V": (_I < _J),
         "O05": (_I + _J > 0.5), "O15": (_I + _J > 1.5), "O25": (_I + _J > 2.5),
         "O35": (_I + _J > 3.5), "O45": (_I + _J > 4.5),
         "BTTS": (_I > 0) & (_J > 0)}

def _pmf_rows(l):
    l = np.clip(np.asarray(l, float), 1e-6, None)[:, None]
    return np.exp(-l + _G * np.log(l) - _GL)

def score_matrix_tail_mass(lh, la, max_goals=None):
    """Masa conjunta omitida por truncar ambos marcadores en max_goals."""
    K = int(V4["max_goals"] if max_goals is None else max_goals)
    lh = np.asarray(lh, float); la = np.asarray(la, float)
    return 1.0 - poisson.cdf(K, lh) * poisson.cdf(K, la)

def score_matrices(lh, la, rho):
    """Matriz Dixon–Coles exacta dentro del soporte 0..V4['max_goals']; la cola se trunca y renormaliza."""
    lh = np.asarray(lh, float); la = np.asarray(la, float)
    rho = np.broadcast_to(np.asarray(rho, float), lh.shape)
    M = _pmf_rows(lh)[:, :, None] * _pmf_rows(la)[:, None, :]
    tau = np.stack([1 - lh * la * rho, 1 + lh * rho, 1 + la * rho, 1 - rho], axis=1)
    if (tau <= 0).any() or not np.isfinite(tau).all():
        raise ValueError("Parámetros Dixon–Coles no admisibles: alguna corrección tau <= 0.")
    M[:, 0, 0] *= tau[:, 0]
    M[:, 0, 1] *= tau[:, 1]
    M[:, 1, 0] *= tau[:, 2]
    M[:, 1, 1] *= tau[:, 3]
    z = M.sum(axis=(1, 2), keepdims=True)
    if (z <= 0).any() or not np.isfinite(z).all():
        raise ValueError("Matriz de marcadores inválida: suma no positiva/no finita.")
    M /= z
    return M

def market_probs(M):
    flat = M.reshape(len(M), -1)
    P = {k: flat @ msk.reshape(-1).astype(float) for k, msk in _MASK.items()}
    for k in ("O05", "O15", "O25", "O35", "O45"):
        P["U" + k[1:]] = 1 - P[k]
    P["BTTS_NO"] = 1 - P["BTTS"]
    P["1X"] = P["L"] + P["X"]; P["X2"] = P["X"] + P["V"]; P["12"] = P["L"] + P["V"]
    P["DNB_L"] = P["L"] / np.clip(P["L"] + P["V"], 1e-9, None)
    P["DNB_V"] = P["V"] / np.clip(P["L"] + P["V"], 1e-9, None)
    return P

def top_scores(M_row, k=3):
    flat = M_row.reshape(-1)
    order = np.argsort(flat)[::-1][:k]
    return [(f"{o // M_row.shape[1]}-{o % M_row.shape[1]}", float(flat[o])) for o in order]

print("✅ Matriz de marcadores exacta lista")
