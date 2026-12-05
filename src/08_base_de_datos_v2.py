# ══════════════════════════════════════════════════════════════════════════
# CELDA 8 — BASE DE DATOS V2 (SQLite)
# ══════════════════════════════════════════════════════════════════════════
def init_db_v2(db_path: str = DB_PATH):
    con = sqlite3.connect(db_path)
    con.executescript("""
    CREATE TABLE IF NOT EXISTS matches (
        match_id INTEGER PRIMARY KEY, league TEXT, date TEXT,
        home TEXT, away TEXT, goals_h INTEGER, goals_a INTEGER, status TEXT
    );
    CREATE TABLE IF NOT EXISTS predictions (
        pred_id INTEGER PRIMARY KEY AUTOINCREMENT, match_id INTEGER, created_at TEXT,
        lambda_h REAL, lambda_a REAL, elo_h REAL, elo_a REAL,
        raw_probs_json TEXT, calibrated_probs_json TEXT,
        top_score TEXT, top_score_pct REAL
    );
    CREATE TABLE IF NOT EXISTS odds_snapshots (
        snapshot_id INTEGER PRIMARY KEY AUTOINCREMENT, match_id INTEGER,
        market TEXT, bookmaker_avg_odds REAL, best_odds REAL, fetched_at TEXT
    );
    CREATE TABLE IF NOT EXISTS bets (
        bet_id INTEGER PRIMARY KEY AUTOINCREMENT, pred_id INTEGER, league TEXT, date TEXT,
        match TEXT, market TEXT, prob_model REAL, prob_calibrated REAL, prob_fair REAL,
        edge REAL, odds REAL, ev_pct REAL, kelly_pct REAL, smart_score REAL, risk_label TEXT,
        result TEXT DEFAULT 'PENDING', profit_units REAL, placed_at TEXT
    );
    CREATE TABLE IF NOT EXISTS results (
        result_id INTEGER PRIMARY KEY AUTOINCREMENT, bet_id INTEGER,
        result TEXT, profit_units REAL, updated_at TEXT
    );
    CREATE TABLE IF NOT EXISTS model_metrics (
        run_id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT,
        brier_score REAL, log_loss REAL, roi REAL, winrate REAL, sample_size INTEGER
    );
    CREATE TABLE IF NOT EXISTS calibration (
        bucket_id INTEGER PRIMARY KEY AUTOINCREMENT, computed_at TEXT,
        prob_range TEXT, n_samples INTEGER, avg_predicted REAL, avg_actual REAL
    );
    CREATE TABLE IF NOT EXISTS backtests (
        backtest_id INTEGER PRIMARY KEY AUTOINCREMENT, run_at TEXT, params_json TEXT,
        date_range TEXT, roi REAL, winrate REAL, max_drawdown REAL,
        brier_score REAL, n_bets INTEGER
    );
    """)
    con.commit()
    con.close()

print("✅ Esquema de base de datos V2 listo")
