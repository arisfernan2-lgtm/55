# ══════════════════════════════════════════════════════════════════════════
# CELDA 0 — INSTALACIÓN
# ══════════════════════════════════════════════════════════════════════════
!pip install requests pandas numpy scipy scikit-learn -q
import requests, pandas as pd, numpy as np, sqlite3, time, json, unicodedata, difflib
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from scipy.stats import poisson
try:
    from sklearn.isotonic import IsotonicRegression
    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False
try:
    from google.colab import data_table
    EN_COLAB = True
except ImportError:
    EN_COLAB = False
print("✅ Librerías cargadas")
