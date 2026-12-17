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

## Plan de mejoras (ChatGPT) — estado
- 2.1 Origen de la probabilidad: campos `fp`/`prob_origen` en cada consejo; el panel lo muestra en Picks.
- 2.2 ROI: el ROI con cuota de cierre promedio se rotula SIMULACIÓN; pendientes, anuladas y pushes no cuentan.
- 2.3 CLV: dos métricas separadas y rotuladas (CLV de precio y EV contra cierre).
- 3.1/3.3 `parse_all_odds`: local+visitante en conjunto, exacto > aproximado, evento ambiguo => sin cuotas; descarta cuotas no numéricas o fuera de 1.01–1000; `_evento` trae id, inicio y última actualización.
- 4 Calibración con validación cronológica (tramo k se predice solo con tramos anteriores).
- 5 Workflow con permisos mínimos por job (el guardado ya usaba `if: always()`); dependencias con rango. Semillas ya existían en la simulación.
- Pendiente: 3.2 (guardar hora de consulta de cada cuota en el registro) y tests de workflow.
