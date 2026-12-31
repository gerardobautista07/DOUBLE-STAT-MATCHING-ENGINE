# Cierre A–D · captura 2026-12-30 · corte Eastern 2026-12-29

Recuperación en b5e296e, etiqueta recovery-pre-AD. Base local respaldada aparte.

|Bloque|Antes|Resultado|unittest / pytest|
|---|---|---|---|
|A|main con piloto numérico e historial|36 módulos deportivos de 48ad1fe, 16 flujos manuales|176 / 188|
|B|162.485 apariciones históricas, sin etiqueta separada|162.438 etiquetas hoopR más 23 de archivo en D, 24 pendientes|177 / 189|
|C|Calibradores duplicados|Métricas comunes, beta, sigmoid, isotonic y referencia raw para dos modelos y ensemble|179 / 191|
|D|Relaciones simples y ámbitos solapados|34 consultas, equivalencias por partidos, puentes y cadenas acotadas, 528 fichas de 30 equipos|185 / 197|

## Datos y arquitectura

- main conserva history_store, history_sync, history_queries y scenarios. [Casos antes y después de la recuperación](fase2.md). Desde el punto de recuperación permanecen 65 certificados, 434 reconciliados, 8 discrepancias, 10 parciales y 11 pendientes. Siete conflictos de identidad están incluidos en discrepancias. Hay 508 debuts verificados.
- sports_inputs y archive_context añaden datos a la misma base. El historial clásico conserva cinco categorías. sports_dd contiene 19.803 positivos por dos o más de PTS, REB y AST. Quedan sin etiqueta 17 altas NBA y 7 filas ESPN. No se convierten en negativos.
- Motor 1 reutiliza baseline, logistic, bulk_model_pilot, contextual_pilot, dd_pathways, pace, possession_efficiency, positional_matchup y monte_carlo. shared_dataset produjo 137.318 ejemplos retrospectivos de expedientes conciliados o certificados. Exige 20 partidos previos y corta el historial ante la primera etiqueta ausente. La pertenencia a la plantilla actual introduce sesgo de selección.
- calibration centraliza tres pilotos y diez intervalos con tamaños y frecuencias. calibrated_pilot.run acepta artifact_dir nuevo para modelos nativos, parámetros, versiones y SVG. Pruebas sintéticas de las 12 combinaciones. No se entrenó un modelo operativo.
- Motor 2 recupera de dev numbers, dates, symbolic_catalog, temporal_matching, milestone_radar y numerical_bridges. Conserva daily_scan, el adaptador SQLite y la clasificación de main. numerical_relations delega en numbers. El mismo conjunto de apariciones comparte una proyección. Las 34 definiciones incluyen dos consultas equivalentes de rival. Los ocho cifrados se comprobaron en las 528 fichas. Solo 122 admitieron contador por recinto sin lagunas.
- S exige hito DD directo hacia DOUBLE DOUBLE o jugador + DD, fecha directa y contexto. A+ admite fecha o contexto. A recoge otros DD directos, B otros hitos directos y C enlaces derivados. La escala describe confluencias, sin interpretación probabilística.

## Benchmarks de dev conservados

178.832 observaciones repartidas en 142.261, 26.743 y 9.828. Valores del README de 48ad1fe, sin repetir experimentos.

|Ejecución|Modelo|ROC-AUC|Brier|Otra métrica|
|---|---|---:|---:|---|
|52907099671|XGBoost|0,885545|0,051048|Log loss 0,180062|
|52907837152|Ensemble sigmoid|0,885982|0,051024|ECE 0,003330|
|52909107966|XGBoost contextual|0,888599|0,050754|Log loss 0,178579|

El periodo de evaluación se reutilizó. Los flujos manuales dependen de archivos de Actions que pueden caducar. No se comprobó CI remota. Pendientes la cobertura histórica restante, nombres legales y alias fechados, antigüedad documentada, rotaciones, participación, lesiones, roles híbridos, incertidumbre y Optuna. E–G quedan sin iniciar.
