"""Une el JSON del modelo con la plantilla del panel y escribe site/index.html (panel con datos ya incrustados)."""
import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parent


def _redondear(x, nd=5):
    if isinstance(x, float):
        return round(x, nd)
    if isinstance(x, list):
        return [_redondear(v, nd) for v in x]
    if isinstance(x, dict):
        return {k: _redondear(v, nd) for k, v in x.items()}
    return x


def main():
    datos = (ROOT / "site" / "dashboard_v4_data.json").read_text(encoding="utf-8")
    obj = json.loads(datos)                                    # valida que sea JSON
    datos = json.dumps(_redondear(obj), ensure_ascii=False, separators=(",", ":"))   # sin espacios y con 5 decimales: el panel pesa bastante menos
    tpl = (ROOT / "panel" / "dashboard_tpl.html").read_text(encoding="utf-8")
    assert "__DATA__" in tpl and "IS_SAMPLE = true" in tpl, "la plantilla no tiene los marcadores esperados"
    html = tpl.replace("__DATA__", datos.replace("</", "<\\/")).replace("IS_SAMPLE = true", "IS_SAMPLE = false", 1)
    (ROOT / "site" / "index.html").write_text(html, encoding="utf-8")
    (ROOT / "site" / ".nojekyll").write_text("", encoding="utf-8")
    # PWA: instalable en el celular desde GitHub Pages (manifest + iconos + service worker que guarda la última versión)
    import shutil, json as _j
    for ic in ("icon-192.png", "icon-512.png"):
        if (ROOT / "panel" / ic).exists():
            shutil.copy(ROOT / "panel" / ic, ROOT / "site" / ic)
    (ROOT / "site" / "manifest.webmanifest").write_text(_j.dumps({"name": "55 · Análisis de fútbol", "short_name": "55", "start_url": "./", "scope": "./", "display": "standalone",
        "background_color": "#070B14", "theme_color": "#070B14", "lang": "es",
        "icons": [{"src": "icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any maskable"}, {"src": "icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"}]}, ensure_ascii=False), encoding="utf-8")
    (ROOT / "site" / "sw.js").write_text("""const C='panel55-v1';
self.addEventListener('install',e=>{self.skipWaiting()});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x!==C).map(x=>caches.delete(x)))).then(()=>self.clients.claim()))});
self.addEventListener('fetch',e=>{if(e.request.method!=='GET')return;
  e.respondWith(fetch(e.request).then(r=>{const c=r.clone();caches.open(C).then(h=>h.put(e.request,c));return r}).catch(()=>caches.match(e.request)))});
""", encoding="utf-8")
    xl = ROOT / "data" / "registro_55.xlsx"                      # el Excel de registro también queda descargable desde el panel publicado
    if xl.exists():
        shutil.copy(xl, ROOT / "site" / "registro_55.xlsx")
    print(f"✅ Panel generado: site/index.html ({len(html)/1e6:.1f} MB)")


if __name__ == "__main__":
    main()
