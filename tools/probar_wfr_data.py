"""Sonda de solo lectura: lista los releases de JaseZiv/worldfootballR_data y su fecha de actualizacion."""
import os, requests
H = {"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"} if os.environ.get("GITHUB_TOKEN") else {}
r = requests.get("https://api.github.com/repos/JaseZiv/worldfootballR_data/releases?per_page=100", headers=H, timeout=30)
print("RESULTADO http", r.status_code)
for rel in r.json():
    n = rel.get("assets", [])
    ex = [(a["name"], a["size"], a["updated_at"][:10]) for a in n if any(k in a["name"].lower() for k in ("epl", "eng", "premier", "understat", "1x"))][:3]
    print("RESULTADO", rel["tag_name"], "assets", len(n), "ultimo_update", max([a["updated_at"][:10] for a in n] or ["-"]), ex)
