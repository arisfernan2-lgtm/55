# Plan de mejoras técnicas — Sistema de apuestas

**Propósito:** orientar al agente de desarrollo (Claude) para revisar y mejorar el sistema de apuestas de forma gradual, verificable y segura.

**Alcance:** este documento cubre únicamente el sistema de apuestas del repositorio. El módulo o sistema de inversiones es independiente y queda expresamente excluido de esta auditoría y de todas las tareas descritas aquí.

**Regla de trabajo:** no realizar cambios masivos ni modificar varias áreas a la vez. Antes de implementar cada mejora, inspeccionar el código actual, confirmar que el hallazgo sigue vigente y explicar brevemente el cambio propuesto. Mantener compatibilidad con los datos existentes y respaldar cualquier archivo que pueda regenerarse.

---

## Fase 2. Corregir las mediciones y la interpretación de resultados

### 2.1 Separar las probabilidades del modelo y del mercado
- Revisar los campos `prob_modelo_puro`, `prob` y cualquier probabilidad combinada.
- En reportes, tablas y consejos, identificar explícitamente si la probabilidad procede del modelo, del mercado sin margen o de una combinación.
- No etiquetar como «Modelo» una probabilidad que en realidad sea de mercado o combinada.
- Revisar la configuración V4: `pool_a = 0.0` puede hacer que la probabilidad combinada sea igual a la del mercado cuando existen cuotas válidas.
- Conservar los valores originales para poder comparar el modelo puro con el mercado.

**Archivos de referencia:** `src/20_configuracion_v4.py`, `src/26_analisis_en_vivo_v4.py`, `src/34_consejos_por_partido.py`, `src/39_handicap_asiatico_y_primer_tiempo.py`.

### 2.2 Corregir la medición de ROI
- Diferenciar ROI histórico estimado de ROI realmente ejecutable.
- No presentar cuotas promedio o máximas históricas como si fueran las cuotas que efectivamente se pudieron tomar.
- Cuando no exista registro de cuota ejecutada, hora, casa y stake real, etiquetar el resultado como simulación o estimación.
- Documentar claramente la unidad de stake, el tratamiento de pushes, anulaciones, medias ganancias/pérdidas y mercados sin liquidar.
- Comprobar que las apuestas pendientes no entren como pérdidas ni como ganancias.

**Archivos de referencia:** `src/27_evaluacion_comparativa_fuera_de_muestra.py`, `src/37_registro_automatico_de_consejos_y_su_calib.py`, `src/43_validacion_por_mercado.py`.

### 2.3 Aclarar y validar CLV
- Separar la comparación de precio/cuota tomada frente a cuota de cierre de cualquier EV calculado usando probabilidades de cierre.
- Revisar qué representa exactamente `clv_pct` y `clv_precio_pct`.
- Corregir nombres, fórmulas y etiquetas de los resúmenes para que no se confundan métricas diferentes.
- Si no se dispone de cuota tomada y cuota de cierre comparables para el mismo mercado y selección, no reportar CLV como observado.

**Archivos de referencia:** `src/40_clv_la_cuota_que_te_dio_el_sistema_era_mej.py`, `src/37_registro_automatico_de_consejos_y_su_calib.py`.

### Criterios de aceptación de la fase 2
- Cada probabilidad mostrada indica su origen.
- ROI estimado, ROI simulado y ROI real no se mezclan.
- CLV tiene una definición única, documentada y comprobable.
- Los mercados pendientes o anulados se contabilizan correctamente.
- Se incluyen ejemplos o pruebas con casos conocidos antes de dar por terminada la fase.

---

## Fase 3. Mejorar la identificación de partidos y la calidad de las cuotas

### 3.1 Evitar asociaciones ambiguas de eventos
- Revisar `teams_match()` y `parse_all_odds()`.
- Evitar seleccionar simplemente la primera coincidencia aproximada encontrada.
- Normalizar nombres de equipos y alias de forma consistente.
- Evaluar la coincidencia local y visitante en conjunto, no de forma aislada.
- Si hay más de un evento plausible o la similitud no supera un umbral justificado, marcarlo como ambiguo y no utilizar sus cuotas para generar una recomendación automática.
- Mantener un indicador visible cuando la asociación se haya realizado mediante coincidencia aproximada.

**Archivo de referencia:** `src/03_data_engine.py`.

### 3.2 Trazabilidad y vigencia de cuotas
- Registrar, cuando la fuente lo permita, la hora de consulta y la marca temporal de actualización de cada cuota.
- Identificar casa, evento, mercado, selección y cuota.
- Rechazar o marcar cuotas desactualizadas, incompletas o pertenecientes a eventos que no correspondan.
- Comprobar que las cuotas comparadas pertenecen al mismo mercado y periodo.
- No asumir que una cuota histórica promedio o máxima estaba disponible al momento de una predicción.

### 3.3 Control de calidad antes de generar consejos
- Añadir validaciones para cuotas nulas, no numéricas, fuera de rango o con selecciones incompletas.
- Evitar que un partido ambiguo o con datos insuficientes produzca una apuesta.
- Registrar el motivo por el que un evento o mercado fue descartado.

### Criterios de aceptación de la fase 3
- Un evento ambiguo no se asigna silenciosamente.
- Cada cuota utilizada puede rastrearse hasta su evento, mercado, casa y actualización disponible.
- Los datos inválidos o desactualizados se descartan con un motivo registrado.
- Hay pruebas para nombres con alias, diferencias de acentos, orden de palabras y equipos con nombres similares.

---

## Fase 4. Fortalecer la validación estadística y el modelo

### 4.1 Validación temporal sin información futura
- Revisar `_cal_eval()` en `src/52_optimizacion_peso_modelomercado_validado_c.py`.
- Sustituir, si se confirma que mezcla observaciones de distintos momentos, los folds intercalados por una validación cronológica (por ejemplo, ventanas expansivas o walk-forward).
- En cada corte, entrenar y calibrar exclusivamente con datos anteriores al periodo evaluado.
- Ordenar explícitamente por fecha y comprobar el tratamiento de fechas repetidas.

### 4.2 Separar selección de parámetros y evaluación final
- Revisar `ajustar_peso_mercado()`: no seleccionar el mejor peso y medir su mejora definitiva en la misma muestra.
- Utilizar una separación temporal entre calibración/selección y evaluación, o validación anidada walk-forward.
- Considerar el sesgo de selección al probar varios pesos y evitar declarar una mejora solo porque el mejor resultado del conjunto de pruebas supera al baseline.
- Reportar tamaño de muestra e incertidumbre de las diferencias.

### 4.3 Revisar la optimización de parámetros
- Inspeccionar `src/53_parametros_validados.py` y rastrear dónde se llama desde los motores de actualización y predicción.
- Confirmar si los parámetros se optimizan únicamente con información anterior a cada evaluación.
- No asumir que existe fuga de información hasta comprobar el flujo real de llamadas y fechas.
- Verificar el estado de convergencia del optimizador y no aplicar parámetros si la optimización falla o produce valores inválidos.
- Mantener un baseline estable para comparar cualquier cambio.

### 4.4 Reproducibilidad y evaluación por segmentos
- Revisar las semillas aleatorias de las simulaciones Monte Carlo en `src/05_prediction_engine.py`.
- Permitir resultados reproducibles en pruebas y auditorías mediante una semilla configurable, sin eliminar la variabilidad cuando se requiera analizarla.
- Evaluar por liga, mercado, temporada y tamaño de muestra.
- Comparar siempre contra baselines sencillos, incluido el mercado sin margen.
- No desplegar un cambio solo porque mejore una métrica agregada; comprobar que no deteriore segmentos importantes.

### 4.5 Evaluación de modelos de goles y mercados derivados
- Mantener separadas las evaluaciones de 1X2, goles, ambos marcan, hándicaps, córners y tarjetas.
- No extrapolar el rendimiento de un mercado a otro.
- Verificar calibración, log loss, Brier score cuando aplique, cobertura de muestras e intervalos de incertidumbre.
- Tratar las métricas de rentabilidad como evidencia secundaria y exigir muestras suficientes.

**Archivos de referencia:** `src/21_motor_de_ajuste.py`, `src/25_walk_forward_predicciones_fuera_de_muestra.py`, `src/27_evaluacion_comparativa_fuera_de_muestra.py`, `src/43_validacion_por_mercado.py`, `src/52_optimizacion_peso_modelomercado_validado_c.py`, `src/53_parametros_validados.py`.

### Criterios de aceptación de la fase 4
- Ninguna observación futura participa en el entrenamiento o calibración de una predicción pasada.
- La selección de parámetros está separada de la evaluación final.
- Los resultados se pueden reproducir con la misma configuración y semilla.
- Cada mejora se compara con un baseline y se reporta por mercado y segmento.
- Se documentan las limitaciones de tamaño de muestra e incertidumbre.

---

## Fase 5. Robustecer automatización, dependencias y pruebas

### 5.1 Evitar publicar o guardar resultados parciales como si fueran exitosos
- Revisar `.github/workflows/actualizar.yml` y el flujo de ejecución de `run_actualizar.py` / `src/55_actualizar_todo.py`.
- Inspeccionar el uso de condiciones como `if: always()` en pasos de guardado.
- Distinguir entre ejecución exitosa, ejecución parcial y ejecución fallida.
- Si una etapa crítica falla, no reemplazar automáticamente los últimos datos válidos por resultados incompletos.
- Conservar logs y mostrar qué etapa falló.

### 5.2 Dependencias y permisos
- Revisar `requirements.txt` y fijar versiones compatibles de dependencias para que las instalaciones sean reproducibles.
- Revisar las versiones de las acciones de GitHub y preferir referencias seguras y mantenidas.
- Aplicar el principio de mínimo privilegio en los permisos de los workflows.
- No asumir que la rama principal carece de protección; comprobar la configuración disponible antes de recomendar cambios.

### 5.3 Pruebas automatizadas
- Revisar la cobertura existente y añadir pruebas específicas para:
  - asociación de equipos y eventos;
  - cuotas ausentes, antiguas o inválidas;
  - cálculo de probabilidades y eliminación del margen;
  - liquidación de mercados y apuestas pendientes;
  - ROI y CLV;
  - validación temporal y prevención de fuga de información;
  - manejo de errores y conservación de datos previos.
- Asegurar que los cambios en dependencias y módulos críticos activen el workflow de pruebas.
- Las pruebas deben utilizar datos ficticios o anonimizados, no datos personales ni credenciales reales.

### 5.4 Manejo de errores y observabilidad
- Evitar capturar excepciones de forma silenciosa cuando eso pueda ocultar pérdida de datos o fallos.
- Registrar errores con contexto suficiente, sin exponer tokens, claves API ni información sensible.
- Añadir validaciones de integridad antes y después de cada actualización.
- Incorporar un resumen de ejecución: fecha, etapas completadas, registros procesados, descartes y errores.

### Criterios de aceptación de la fase 5
- Un fallo crítico no reemplaza los últimos datos válidos por archivos parciales.
- Las dependencias y workflows son reproducibles y usan permisos mínimos.
- Los módulos críticos cuentan con pruebas automatizadas.
- Los errores quedan registrados sin filtrar secretos.
- El resultado de cada actualización permite identificar claramente éxito, fallo o ejecución parcial.

---

## Instrucciones para el agente Claude

1. Trabajar exclusivamente sobre el sistema de apuestas. **No abrir, modificar, integrar ni auditar el sistema de inversiones.**
2. Antes de cada cambio, volver a leer el archivo y confirmar que el problema descrito sigue existiendo en la versión actual.
3. Presentar primero un diagnóstico breve: archivo, función, problema, riesgo y solución propuesta.
4. Implementar una fase o subapartado a la vez. No hacer refactorizaciones generales que no sean necesarias para el objetivo.
5. No cambiar umbrales, pesos, fórmulas o parámetros estadísticos sin justificarlo con evaluación fuera de muestra.
6. No eliminar datos, registros históricos ni anotaciones manuales. Crear respaldo antes de cualquier migración o regeneración.
7. No incluir secretos, tokens, claves API ni datos personales en código, logs, pruebas o documentación pública.
8. Después de cada cambio, ejecutar las pruebas pertinentes si el entorno lo permite e informar cuáles se ejecutaron y cuáles no.
9. Entregar un resumen de archivos modificados, comportamiento anterior/nuevo, pruebas, resultados y riesgos pendientes.
10. Si una mejora requiere una decisión de negocio o una fuente de datos que no existe, detenerse y solicitar confirmación en vez de inventar supuestos.

**Orden recomendado:** Fase 2 → Fase 3 → Fase 4 → Fase 5. La prioridad es que las mediciones sean correctas y los datos confiables antes de optimizar el modelo.
