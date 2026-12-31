# Fases E–G · captura del 30 de diciembre de 2026

Se conserva el corte del 29 de diciembre, hora de Nueva York. La jornada incluye partidos del 30 de diciembre al 3 de enero. El informe es una reconstrucción de la captura, con disponibilidad desconocida para toda la plantilla.

|Indicador|A–D|E–G|
|---|---|---|
|Cobertura|525 NBA y 3 adicionales ESPN|528 fichas integradas, 65 carreras certificadas|
|Estimación deportiva|Pilotos independientes|431 estimaciones condicionales y 97 abstenciones|
|Validación numérica|Regresiones sintéticas|1.117 apariciones evaluables en dos ventanas|
|Seguimiento prospectivo|Pendiente|180 registros previos, 146 con probabilidad, sin resultados|

## E · Interpretación

El motor deportivo usa dos o más entre PTS, REB y AST ≥10. El historial de cinco categorías permanece identificado por separado. Las vías históricas ponderadas de joint_pathways se solapan y no se suman. El intervalo beta del 95 % describe la tasa histórica de referencia. No estima la incertidumbre individual del XGBoost. Los grados numéricos se presentan como contexto independiente. Se abstiene el modelo por menos de 20 apariciones (53), identidad o cobertura sin verificar (29) o insumos incompletos (15).

## F · Evaluación retrospectiva

En SQLite se entrenó con 105.356 ejemplos anteriores a julio de 2025, se calibró con 8.052 del segundo semestre, se seleccionó con 14.644 del primer semestre de 2026 y se evaluó con 9.266 posteriores hasta el corte. La selección por Brier eligió XGBoost sigmoide. La recarga de los artefactos reprodujo el Brier. [Resultados y deciles](../models/2026-12-30/evaluation.json) · [Diagrama](../models/2026-12-30/xgboost_sigmoid.svg)

|Brier histórico|Brier seleccionado|Log loss|ROC-AUC|ECE|
|---:|---:|---:|---:|---:|
|0,05507|0,05082|0,17942|0,88338|0,00527|

Entre 70 y 80 % se observaron 58 DD en 76 casos. Entre 80 y 90 % hubo 14 de 16. El último decil quedó vacío. El historial reconstruido, la selección de activos actuales y el solapamiento con periodos estudiados antes impiden considerarlo validación prospectiva.

El Motor 2 se reprodujo para todas las apariciones de expedientes conciliados o certificados del 26 al 29 de noviembre y del 26 al 29 de diciembre. De 1.246 se excluyeron 129 por falta de prefijo deportivo o etiqueta. Hubo 79 DD y 1.038 negativos. Se permutaron etiquetas 999 veces dentro del mismo día y banda de cinco puntos porcentuales del baseline. Ninguna señal superó la corrección de Bonferroni de ocho contrastes. La corrección no cubre todas las expresiones exploradas. La dependencia entre partidos de un jugador limita la inferencia.

El ajuste logístico de noviembre sobre la tasa histórica obtuvo Brier 0,05194 en diciembre. Añadir señales dio 0,05220. No se observó mejora. Esta comparación exploratoria utiliza otra muestra y otro modelo de referencia. [Controles](controls.json)

## G · Operación

Desde la raíz, tras preparar SQLite según el README, ejecutar en orden si se necesita reproducir la jornada.

```bash
python -m engine.universal --model models/2026-12-30 --restore reports/frozen-2026-12-31.jsonl --freeze
```

El registro admite únicamente días posteriores al de ejecución en Nueva York. Guarda la primera observación por jugador y evento. El seguimiento exige aparición con fecha, identidad ESPN, evento, equipo y rival coincidentes. Un DNP, aplazamiento o partido sin etiqueta queda sin resolver. La base local conserva el seguimiento. Actions restaura la primera tanda desde Git y las siguientes dependen de la caché SQLite.

Para una nueva investigación, usar rutas de salida nuevas. El piloto mantiene las fronteras temporales fijas de esta versión.

```bash
python -m sports_probability.release .career/history.sqlite 2026-12-30 informes/nuevo-modelo
python -m engine.replay .career/history.sqlite 2026-12-30 informes/apariciones.jsonl
python -m engine.validation informes/apariciones.jsonl
```

[Índice CSV](jornada-2026-12-30.csv) · [Resumen](EG.json) · [Cobertura anterior](AD.md)
