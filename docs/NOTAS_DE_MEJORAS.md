# Notas de mejoras y auditoría

## 2026-12-05
- **Nuevo:** simulador Monte Carlo de meta (pestaña Banca). Repite el plan 5.000 veces: probabilidad de llegar a la meta, de quedarte casi sin plata, mediana y percentiles.
- **Panel:** el detalle de cada partido se dibuja solo al abrirlo (antes 500 mil elementos de golpe → lag en celulares).
- **Pruebas:** arreglada una prueba que dependía de la fecha del día.
- **Auditoría (de memoria de la literatura, sin releer los artículos):**
  - Quitar margen con método *power* (no proporcional): coincide con Štrumbelj (2014) y Shin (1993) → ✔ ya estaba.
  - Mezcla modelo–mercado con peso validado, partiendo del mercado: coherente con Kaunitz et al. (2017) y Hvattum & Arntzen (2010) → ✔.
  - Evaluación con RPS / log-loss fuera de muestra (Constantinou & Fenton, 2012) → ✔.
  - Kelly fraccionado (¼) con tope: Thorp; Baker & McHale (2013) sobre incertidumbre de parámetros → ✔.
  - CLV (cuota que tomaste vs. cierre) como señal más rápida que el ROI → ✔ (necesita 100–200 apuestas).
  - **Pendiente:** intervalos de confianza (bootstrap) del ROI en la hoja de análisis; corrección por pruebas múltiples (FDR) en las tendencias por liga.
- **Tendencias:** corrección por pruebas múltiples (Benjamini-Hochberg, q=10%) sobre todas las ligas y líneas; el panel muestra cuántas pasan.
- **Fechas:** un mismo partido podía entrar dos veces con fechas distintas (football-data vs openfootball) o seguir en la lista ya jugado. Ahora se deduplica por local-visitante (±3 días) y se descartan los ya jugados; los consejos pendientes duplicados se limpian solos.
- **Panel:** nueva sección "Consejos de la liga · jugados y próximos" en Registro (reemplaza mirar el Excel): filtro por mercado y estado, ✔/✘ del sistema, tu cuota y tu marca (se guardan en el dispositivo), ROI con tus cuotas.
