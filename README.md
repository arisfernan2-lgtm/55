# 55 · actualización automática

Cada día, GitHub corre el cuaderno por ti (sin Colab): baja datos, liquida boletos, mide el CLV, registra selecciones nuevas, genera el JSON y publica el panel.

## Puesta en marcha (una sola vez)

1. **Crea un repositorio** en GitHub y sube todo el contenido de esta carpeta (incluida `.github/`).
   - *Público* → puedes publicar el panel gratis con GitHub Pages (cualquiera con el enlace lo vería).
   - *Privado* → no hay Pages gratis; el panel queda como archivo descargable en cada corrida (pestaña Actions → corrida → "panel-55").
2. **Secrets** (Settings → Secrets and variables → Actions → *New repository secret*):
   - `API_KEY_FD` = tu clave de football-data.org
   - `API_KEY_ODDS` = tu clave de the-odds-api.com (opcional)
   Las tomas de tu cuaderno original. **Nunca subas tu cuaderno original al repositorio: trae las claves escritas.** El de `notebook/` ya viene sin ellas.
3. **Publicar con Pages (solo repo público):** Settings → Pages → *Source: GitHub Actions*; luego Settings → Secrets and variables → Actions → pestaña *Variables* → crea `PUBLICAR_PAGES` = `true`.
4. **Primera corrida:** pestaña Actions → "Actualizar 55" → *Run workflow*. La primera tarda más (baja estadísticas de selecciones y calcula validaciones); las siguientes usan caché guardada en `data/`.
5. (Opcional) Si ya tenías historial en Drive, copia tu `boletos.json` a `data/boletos.json` antes de la primera corrida para no perder el registro de consejos y CLV.

## Horarios
- 06:00 Colombia: modelo completo + cuotas de The Odds API.
- 22:00 Colombia: resultados, liquidación y CLV, **sin** gastar créditos de The Odds API (el plan gratis da ~500 créditos al mes; una corrida con cuotas gasta una parte).
- Puedes lanzar una corrida manual cuando quieras (casilla "con_odds" para incluir The Odds API).
Para cambiar horas, edita los `cron` de `.github/workflows/actualizar.yml` (están en UTC; Colombia = UTC−5).

## Qué se guarda en el repo
`data/` guarda tu registro de consejos y CLV (`boletos.json`), validaciones y estadísticas en caché. No contiene claves. En repo público, esa información es visible.

## Mantener el cuaderno
Si cambio el cuaderno, reemplaza `notebook/Tipster_V5_4.ipynb` por la versión nueva **sin claves** (te la entrego así) y `panel/dashboard_tpl.html` por la plantilla nueva.
Tus boletos, banco y cuotas del panel viven en el navegador (no en el repo).


## Ligas sudamericanas (opcional)
Crea un secret `APIFOOTBALL_KEY` (Settings → Secrets → Actions) con tu clave de api-sports.io. Sin él, Brasil/Argentina/Colombia simplemente no se cargan.


## Estructura del código (cómo se mantiene)
- `src/` — **fuente de verdad**: un archivo `.py` por celda del cuaderno, en orden (`00_…`, `01_…`). `55_actualizar_todo.py` es la celda "Actualizar todo".
- `tipster_loader.py` — carga todos los módulos de `src/` en un mismo espacio de nombres (igual que correr las celdas una tras otra). Lo usa `run_actualizar.py`.
- `build_notebook.py` — genera el cuaderno de Colab desde `src/`:  `python build_notebook.py` (sin claves) o `python build_notebook.py --credenciales MI_CUADERNO.ipynb` (copia tu celda de configuración y tu clave de API-Football).
- `tests/` — pruebas automáticas con datos sintéticos (sin red): `pip install pytest && python -m pytest -q`. Se ejecutan en cada cambio (workflow *Pruebas*) y comprueban, entre otras cosas, que cada paso de "Actualizar todo" apunte a una función que existe.
- Para cambiar algo: edita el archivo de `src/`, corre las pruebas y, si usas Colab, vuelve a generar el cuaderno.


## Excel de registro
`exportar_excel()` (src/54) genera `registro_55.xlsx` (Resumen, Consejos del sistema, Boletos, Líneas de boletos, Mis análisis). Se ejecuta dentro de "Actualizar todo"; el veredicto GANÓ/PERDIÓ lo pone `liquidar_consejos` / `liquidar_boletos`.

## Historial reconstruido
`reconstruir_consejos(hist)` (src/53_zz) crea consejos de partidos ya jugados de los últimos 21 días usando solo datos anteriores a cada bloque de 7 días (origen "Reconstruido"). Corre dentro de "Actualizar todo".

## Excel rápido en Colab
La celda "Excel actualizado sin correr todo el modelo" (src/54_zzz, marcada # SOLO_COLAB, que el cargador omite) trae a Drive lo que calculó GitHub y regenera registro_55.xlsx.
