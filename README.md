# DOUBLE-STAT-MATCHING-ENGINE

## Mandato vigente — 31 de diciembre de 2026

Sistema especializado exclusivamente en proyectar Double Doubles (DD) NBA y detectar correspondencias numéricas asociadas. Dos motores eje, no tres ni cuatro. Esta especificación sustituye cualquier jerarquía anterior. Sports Intelligence es el fundamento predictivo y primera prioridad; Gematria Intelligence es el complemento numérico, con análisis bidireccional. Ninguno invalida al otro. Ambos recorren TODOS los jugadores activos con próximo partido, sin filtros previos por probabilidad o coincidencias. La presentación conjunta no constituye un tercer motor.

## Motor 1 — Sports Predictive Intelligence

Estimar la probabilidad de DD en el próximo partido mediante datos verificables y modelos sofisticados. No garantizar resultados ni maximizar artificialmente porcentajes. DD del proyecto: al menos dos de PTS, REB, AST >=10; distinguir explícitamente del DD oficial de cinco categorías. PTS/REB/AST y demás estadísticas son insumos internos, nunca objetivos o mercados independientes. No cuotas ni odds.

- Historial desde debut, incluyendo juegos sin DD, carrera, temporada, regular/playoffs/combinado, local/visitante, equipo actual, rival, últimos 5/10/20 juegos.
- Minutos estimados y su incertidumbre, titularidad, rotación, descanso, back-to-back, lesiones y disponibilidad prepartido, compañeros presentes/ausentes.
- Pace, posesiones, eficiencia por minuto, oportunidades ofensivas y defensivas.
- Matchup contra rival en las cinco posiciones PG/SG/SF/PF/C y roles híbridos verificables: DD, PTS, REB, AST concedidos, vías PTS+REB, PTS+AST, REB+AST; exposición, tamaño de muestra y ajuste por ritmo. No duplicar DD cuando coincidan varias vías.
- Baseline, regresión logística, XGBoost, LightGBM, ensemble, calibración sigmoid/isotonic; evaluar CatBoost, Optuna, stacking, modelos bayesianos y Monte Carlo contextual si aportan valor. SHAP para explicación cuando proceda.
- Backtesting walk-forward, separación cronológica entrenamiento/calibración/selección/evaluación, sin fuga de información. Comparar Brier, log loss, AUC, calibración y rendimiento por subgrupos. No seleccionar con el test. Reservar una muestra prospectiva nueva.
- Reportar probabilidad condicionada a jugar; incondicional solo con disponibilidad modelada. Separar probabilidad, incertidumbre, calidad de datos y consenso. No inventar porcentajes ni imputar certeza por datos faltantes.
- Gematría no altera la probabilidad deportiva sin evidencia incremental reproducible fuera de muestra. Cualquier investigación de ese valor es una evaluación dentro de los dos motores existentes, no otro motor.

### Vías de consecución del DD

Modelar PTS+REB, PTS+AST y REB+AST, con especial atención a REB y AST como posibles factores limitantes, dado que alcanzar 10 PTS suele ser más frecuente. Verificar esta premisa por jugador, rol, minutos y rival. Aprender ponderaciones de datos históricos, no imponer multiplicadores arbitrarios. Estimar distribución conjunta y dependencia entre las tres categorías, tasas de alcanzar 10, distancia al umbral y matchup específico. La probabilidad total es la unión de las tres vías, no su suma; si las tres categorías alcanzan 10, contar un solo DD. Excluir STL/BLK del objetivo. Validar fuera de muestra cualquier mejora.

## Motor 2 — Gematria & Numerical Intelligence

Detectar conexiones exactas, limpias, multidimensionales, no meras coincidencias aisladas ni relaciones forzadas. Mantener profundidad completa aun cuando la probabilidad deportiva sea baja.

- DD y GP actuales y próximos (+1), carrera, temporada, regular/playoffs/combinado, local/visitante, equipo actual, rival, conferencia, arena; alertar especialmente GP 665 -> 666. Fecha del último DD y récords/hitos verificables.
- Nombre completo, variantes justificadas, jugador + DOUBLE DOUBLE, equipos, rival, arena, DOUBLE DOUBLE, REVELATION y expresiones temáticas documentadas.
- Ocho cifrados: Ordinal, Reduction, Reverse Ordinal, Reverse Reduction, Satanic, Reverse Satanic, Latin, Sumerian. DOUBLE DOUBLE O=118, R=46, OR=206, RR=62. Verificar reglas y valores restantes; no inventarlos.
- Nacimiento, edad exacta, cumpleaños anterior/siguiente, debut y aniversarios, último DD, intervalos calendario, día del año y días restantes. Diferenciar igualdad exacta de concatenación temporal (4m6d -> 46).
- Primos en ambas direcciones (n-ésimo primo e índice de un primo), triangulares y otras relaciones matemáticas demostrables. Estadísticas auxiliares solo como conexiones contextuales hacia DD.
- Mostrar operación, valores, fuente, fecha y tipo de relación. Priorizar convergencia de conexiones independientes y limpias, evitar contar reformulaciones como evidencia independiente. Distinguir igualdad directa, próximo hito, fecha, matemática y secundaria.
- Ejemplo: 117 DD local -> 118 próximo DD = DOUBLE DOUBLE Ordinal 118. Es una correspondencia exacta, no una probabilidad de ocurrencia.

## Convergencia bidireccional y salida diaria

A: señal deportiva -> buscar correspondencias gemátricas. B: señal gemátrica -> consultar fundamento deportivo. Ambos motores analizan el universo completo, no solo la intersección. Orden principal deportivo; permitir también vista ordenada por convergencia gemátrica. Conservar casos sin alerta, con respaldo limitado o datos insuficientes.

Por jugador: identidad, equipo, rival, fecha y localía; probabilidad deportiva y condición de participación, incertidumbre, variables relevantes, cobertura y versión del modelo; hitos DD/GP, conexiones gemátricas con operaciones y fuentes; clasificación descriptiva conjunta (dual fuerte, deportiva fuerte, gemátrica fuerte, señales limitadas o insuficientes). No sumar ambos indicadores como porcentaje ni convertir coincidencias en evidencia causal. Umbrales deportivos deben validarse; no fijar arbitrariamente categorías de confianza. La salida conjunta es una capa de presentación, no otro motor.

## Datos y ejecución para Codex

Usar fuentes múltiples (NBA, ESPN, CDN, SportsDataverse/hoopR y referencias oficiales disponibles). Preservar datos originales, IDs independientes, procedencia, fecha de corte, hashes, auditoría y correcciones. Reconciliar jugador y partido antes de unir proveedores; excluir DNP, preseason, play-in, all-star y cup final no computable; no inferir ausencia de juegos por respuesta vacía. No certificar carrera o temporada sin cobertura demostrada. Usar datos conocidos antes del partido; fechas de juego Eastern y nacimiento civil. Recuperar carreras anteriores a 2019 cuando corresponda. Inventario activo completo, incluso identidades pendientes.

Trabajar en dev/espn-history-pilot, no modificar main sin autorización. Leer código existente antes de duplicarlo. Entregar bloques funcionales con pruebas, ejecutar workflows, inspeccionar logs y artefactos; distinguir implementado, ejecutado, validado y pendiente. Priorizar integración real y resultados reproducibles sobre añadir módulos aislados. No publicar predicciones de producción sin controles de cobertura y validación. Mantener dependencias versionadas, semillas y cortes temporales documentados. Ejecutar python -m unittest discover -s tests -v y workflows específicos.

### Estado comprobado al 31 de diciembre de 2026

- Auditoría masiva: 16 archivos NBA/ESPN, temporadas 2019-20 a 2026-27 hasta 29 diciembre; 401,588 observaciones candidatas entre proveedores, no únicas ni certificadas. Run 52906134388.
- SQLite staging aislado exitoso, run 52906743561, artefacto bulk-history-stage (retención temporal). Conciliación global pendiente.
- bulk_model_pilot.py: entrenamiento 142261, validación 26743, evaluación 9828; XGBoost AUC 0.885545, Brier 0.051048, log loss 0.180062. Run 52907099671.
- calibrated_pilot.py: ensemble sigmoid ganador por Brier de selección; evaluación retrospectiva AUC 0.885982, Brier 0.051024, ECE 0.003330. Run 52907837152.
- contextual_pilot.py: XGBoost V2 con minutos históricos, descanso y rival; AUC 0.888599, Brier 0.050754, log loss 0.178579. Run 52909107966. No equivale a porcentaje de aciertos; periodo final reutilizado, falta prueba prospectiva.
- monte_carlo.py: bootstrap empírico ponderado implementado, no validado. positional_matchup.py: perfiles cinco posiciones y vías DD implementados, falta prueba e integración con posiciones históricas prepartido verificables.
- Siguiente bloque prioritario: probar e integrar posición, pace y minutos; comparar ablations cronológicas, optimizar/calibrar sin reutilizar test para selección; reconciliar historia y preparar inferencia diaria para todos los activos. En paralelo conservar y completar el motor gemátrico. No crear motores adicionales.

## Historial de infraestructura (referencia histórica, no estado actual)

### Piloto de base histórica persistente (rama de desarrollo)

- `data/history_reconciliation.py` registra tres DD de LeBron 2017-18 contrastados manualmente con fichas públicas oficiales de NBA. Los valores originales de ESPN se mantienen en `player_games`; `game_dd_reconciliation` conserva ambos IDs, evidencia y valor revisado. Las consultas usan `effective_player_games`. No se atribuye la revisión a NBA CDN ni se extrapola a otros partidos.
- `data/history_batch.py` recibe una ventana Eastern de hasta siete días completos, descarga cada partido una sola vez y persiste solo observaciones de candidatos del inventario activo congelado (incluyendo DD=0). El cache JSON local permite reintentos; no se publica como artefacto. No observar a alguien no significa DNP. No certifica temporada ni carrera a partir de una jornada.
- Workflow **History Database Pilot**: artefacto privado según los permisos del repositorio `dd-history-database-pilot` (SQLite y reporte JSON, retención 14 días). Nuevas ejecuciones pueden recibir `previous_run_id` de una ejecución anterior del mismo workflow para acumular datos. No se escribe en main ni en el JSON legado. Si expira el artefacto inicial, se reconstruye el piloto.
- La colección histórica masiva sigue pendiente: falta validar globalmente los juegos, excluir partidos especiales según metadatos, reconciliar conteos por temporada, identificar debut y resolver identidades no emparejadas. Un marcador vacío no prueba ausencia de juegos; el conteo externo de nueve encuentros solo corresponde a la jornada piloto 2026-12-29.

El piloto inicial real (run 52849063630) contiene 284 registros jugador-partido: 82 de LeBron y 202 de la jornada 2026-12-29, con 3 correcciones revisadas. El siguiente push de la rama verifica la reanudación desde ese artefacto y agrega 2026-12-22 a 2026-12-28. La retención de artefactos es temporal; falta definir almacenamiento durable y checkpoints de temporada para la carga histórica completa. No considerar estos datos completos de carrera.

### Índice histórico por jugador y temporada
`data/history_index.py` reduce las peticiones de recuperación: primero guarda en un índice separado los IDs de partido del game log ESPN (DD=0/1, rival, localía, fecha y competición); después solicita Box Scores solo de eventos pendientes y conserva exclusivamente observaciones que coincidan en todos los campos. El equipo histórico procede del Box Score, no del roster actual. Los conflictos, respuestas vacías y errores no certifican ningún total. Las muestras de 2003-04, 2017-18 y 2021-22 sirven para comprobar esta estrategia.
El workflow **History Index Pilot** reanuda el artefacto SQLite anterior, recorre por lotes una cola determinista de todo el inventario ESPN al corte y produce `dd-history-index` con auditoría de todos los candidatos. Los candidatos sin ESPN conservan estado pendiente. El índice y las observaciones no se confunden con cobertura reconciliada ni carrera completa. No pretende resolver automáticamente discrepancias como los juegos faltantes de LeBron 2017-18; esos casos requieren calendario y referencias independientes.

El primer índice real (run 52850286062) recuperó 844 candidatos jugador-partido y contrastó los 54 encuentros de Giddey 2021-22; uno de los 30 candidatos actuales devolvió un esquema desconocido. El artefacto se guardó aun con ese error visible. `data/history_certificates.py` comprueba esa temporada de Giddey contra el media guide oficial de OKC (54 GP, 16 DD y debut 2021-10-20); distingue DD oficiales de cinco categorías del conteo proyecto de tres. El siguiente lote reutiliza el artefacto y prueba descargas por ID único de encuentro para múltiples jugadores activos, manteniendo la auditoría de conflictos.

### Fichas biográficas y planificación por carrera

`data/history_profiles.py` recoge los rosters ESPN de los 30 equipos y guarda observaciones de fecha de nacimiento y nombre por ID ESPN del inventario congelado. Los IDs NBA permanecen independientes; un nombre coincidente no verifica por sí mismo la identidad NBA. Las fichas sin correspondencia o fecha válida quedan pendientes. Fecha de nacimiento es civil (no convertida a Eastern).

El selector de temporadas del game log se utiliza como índice de años candidatos, no como prueba de participación ni debut. Se reutiliza la misma respuesta para indexar la temporada actual, y se programan años históricos pendientes de los jugadores activos, desde 2003-04. Una respuesta que contiene solo filtros no equivale a cero partidos. El workflow **History Profiles Pilot** reanuda el SQLite anterior y publica un nuevo checkpoint y balance de todo el inventario.

Primer piloto de perfiles (run 52852445246): 528 fichas con nacimiento de 537 candidatos; nueve sin ID ESPN. 52 candidatos con selector de años reconocido, 418 pares jugador-temporada ofrecidos y 4,922 filas de índice; los dos casos que devuelven solo un filtro de liga se conservan sin declarar cero partidos. Los 2,234 registros jugador-partido anteriores permanecen intactos.

`engine/dates.py` incluye las seis descomposiciones numéricas solicitadas, intervalos calendario exactos, días/semanas y aniversarios (29 de febrero se observa el 28 en años no bisiestos; si la referencia es el aniversario, el intervalo es cero). `data/profile_dates.py` produce contexto para la fecha actual con DOB observado en ESPN y debut oficial solo cuando se identifica el encuentro correspondiente en la base. No utiliza una instantánea de roster posterior al corte ni trata un perfil como identidad NBA reconciliada. El reporte no genera predicciones.


## Motor 2 — especificación ampliada de decodificación (2026-12-31)

Para TODOS los jugadores activos con próximo partido, reconstruir historia completa (incluidos no-DD) y proyectar dos eventos distintos: participación (+1 GP) y participación con DD (+1 DD). No sumar un DD como hecho. Contadores de carrera, temporada, regular/playoffs/combinado, local/visitante, rival, equipo actual y anteriores, conferencia, división, arena, día semanal, mes y combinaciones contextualmente pertinentes (p.ej. visitante vs Este, martes vs rival). Cobertura incompleta no equivale a cero. Alertar explícitamente GP 665 -> 666, distinguiendo competición y alcance. Récords y hitos requieren fuente y corte verificables.

Cruzar los ocho cifrados Ordinal, Reduction, Reverse, Reverse Reduction, Sumerian, Satanic, Reverse Satanic, Latin. DOUBLE DOUBLE = 118,46,206,62,708,538,626,562 respectivamente. Catálogo versionado de nombre completo/legal verificado, variantes oficiales, apellido, jugador + DOUBLE DOUBLE, equipos/ciudades/abreviaturas, arena, conferencia, día semanal y expresiones temáticas (REVELATION, THE MARK OF THE BEAST, SKULL AND CROSSBONES, MARS, SATURN, nombres históricos). No inventar variantes para obtener coincidencias.

Fecha del partido en calendario local definido: día del año, días restantes y seis descomposiciones de engine/dates.py. Distancias a nacimiento, cumpleaños anterior/siguiente, debut y aniversario, último DD general/temporada/rival/localía/día semanal, último encuentro individual y entre equipos, incorporación al equipo. Días, semanas+días, meses+días, años+días, años+meses+días; etiquetar concatenaciones (4m6d -> 46) separadamente de igualdad. Preservar ceros y representación original cuando sea relevante.

Relaciones exactas: primo n-ésimo e índice inverso, triangular e índice inverso, cuadrados/cubos/Fibonacci como extensiones controladas. Ejemplo 151 -> índice primo 36 -> triangular 666; 647 -> índice primo 118 -> DOUBLE DOUBLE ordinal. Priorizar igualdad directa y cadenas cortas, no búsquedas ilimitadas ni operaciones arbitrarias. PTS/REB/AST/3PTM y umbrales históricos solo como contexto hacia DD; escenarios de incrementos auxiliares deben explicitar hipótesis, no mercados independientes. No utilizar cuotas.

Representar evidencia como nodos tipados (contador, fecha, expresión/cifrado, transformación) y aristas reproducibles con fuente, alcance, corte, fórmula y condición. Agrupar convergencias ancladas al mismo jugador/partido/posible DD; distinguir coincidencias independientes de duplicados, alias, transformaciones dependientes y valores compartidos. Clasificación por limpieza, relevancia, diversidad y longitud de cadena, no probabilidad. Registrar universo de búsquedas y evaluar frecuencia de coincidencias por azar mediante controles y validación prospectiva; no afirmar poder predictivo gemátrico sin evidencia. Mantener probabilidad deportiva independiente y cobertura de todos los activos; intercambio de señales no implica modificación automática de probabilidades. Ejemplos del usuario son ilustrativos, no hechos históricos certificados.
