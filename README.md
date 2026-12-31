DOUBLE STAT MATCHING ENGINE

Motor automático especializado exclusivamente en Double Doubles (DD) de la NBA. Su objetivo es recopilar, validar y cruzar estadísticas DD, hitos numéricos, fechas y valores gemátricos para encontrar correspondencias exactas y verificables.

1. Estadísticas DD por jugador

El motor recopilará exclusivamente:

* Double Doubles de carrera.
* Double Doubles de la temporada actual.
* Double Doubles como local.
* Double Doubles como visitante.
* Double Doubles contra el próximo rival.
* Fecha del último Double Double.

No se mostrarán PTS, REB, AST ni otras categorías como resultados independientes.

2. Cálculo automático de hitos

Para cada categoría DD se calculará:

* Total actual.
* Próximo hito (+1).
* Hitos anteriores relevantes.
* Coincidencias exactas con los valores de DOUBLE DOUBLE.
* Coincidencias entre distintas categorías DD.

Ejemplo:

Jugador: 117 DD como local.
Próximo hito: 118.
DOUBLE DOUBLE en Ordinal: 118.
Resultado: coincidencia exacta.

3. Cifrados gemátricos

Calcular el nombre completo del jugador y la frase DOUBLE DOUBLE en ocho sistemas:

1. Ordinal (O).
2. Reduction (R).
3. Reverse Ordinal (OR).
4. Reverse Reduction (RR).
5. Satanic.
6. Reverse Satanic.
7. Latin.
8. Sumerian.

Valores conocidos de DOUBLE DOUBLE:

* Ordinal: 118.
* Reduction: 46.
* Reverse Ordinal: 206.
* Reverse Reduction: 62.

Los otros cuatro sistemas deberán implementarse únicamente después de verificar y documentar sus reglas de conversión. No se inventarán valores.

4. Motor de fechas y cumpleaños

Para cada jugador calcular:

* Fecha de nacimiento.
* Edad exacta.
* Tiempo transcurrido desde el último cumpleaños.
* Días restantes para el próximo cumpleaños.
* Día, mes y año de nacimiento por separado.
* Sumas y combinaciones de componentes de fechas.
* Edad en la fecha de cada Double Double relevante.
* Días entre cumpleaños y fechas de Double Double.
* Fecha de debut.
* Tiempo transcurrido desde el debut.
* Aniversario del debut y días hasta el siguiente aniversario.

5. Motor de coincidencias

Cruzar automáticamente:

* Hitos DD y valores de DOUBLE DOUBLE.
* Hitos DD de carrera, temporada, local, visitante y rival.
* Nombre completo del jugador y sus ocho cifrados.
* Cumpleaños, edad y fechas relevantes.
* Fecha del último DD.
* Días transcurridos entre fechas.
* Aniversarios y componentes numéricos.
* Coincidencias matemáticas verificables, como números primos y triangulares.

6. Clasificación de resultados

* A — Directa: igualdad exacta entre un hito DD y un valor gemátrico.
* B — Próximo hito: el siguiente DD (+1) coincide exactamente.
* C — Fecha: coincidencia exacta relacionada con cumpleaños o fechas.
* D — Matemática: relación matemática verificable.
* E — Secundaria: coincidencia complementaria, claramente identificada.

Las coincidencias directas tendrán prioridad. No se forzarán conexiones ni se presentarán relaciones débiles como si fueran exactas.

7. Validación y fuentes

Cada dato deberá incluir fuente, fecha de consulta y jugador correspondiente. El sistema deberá validar los registros, detectar datos faltantes y evitar duplicados.

No se inventarán estadísticas, fechas ni valores gemátricos. Las coincidencias deberán mostrar sus operaciones y explicar exactamente qué datos las producen.

8. Objetivo

Construir un motor automático, reproducible y ampliable que encuentre conexiones limpias entre los Double Doubles de cada jugador, los hitos siguientes, los ocho sistemas gemátricos y sus fechas personales.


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

## Ampliación del alcance: predicción deportiva independiente de DD

Premisa aprobada el 30 de diciembre de 2026: la gematría genera alertas de hitos y convergencias; el modelo deportivo estima independientemente la probabilidad de alcanzar el DD en el próximo partido. El respaldo deportivo contextualiza la alerta, sin atribuir capacidad predictiva a la gematría sin evidencia.

- Cobertura: todos los jugadores activos con próximo encuentro; conservar también los casos sin alerta gemátrica y los casos con datos insuficientes.
- Reutilizar la infraestructura histórica, identidades, calendarios y registros reconciliados. PTS, REB, AST, minutos y otras variables deportivas son insumos internos, no mercados ni objetivos independientes. Documentar la definición DD del proyecto y distinguirla del DD oficial de cinco categorías.
- Variables candidatas: tasas históricas y recientes, localía, rival, minutos, titularidad, descanso, ritmo, rotaciones y disponibilidad conocida antes del partido. No utilizar cuotas ni odds.
- Desarrollar en paralelo un baseline de frecuencias ajustadas, regresión logística y modelos candidatos de árboles/boosting y simulación; seleccionar por rendimiento fuera de muestra, no por complejidad.
- Validar cronológicamente sin fuga de información; conservar predicciones prepartido, versiones de datos/modelo y resultados posteriores. Medir Brier score, log loss, calibración y discriminación; comparar con baselines. Diferenciar probabilidad condicionada a jugar de probabilidad incondicional cuando existan datos de disponibilidad.
- No incorporar gematría, numerología ni puntuaciones de convergencia como variables del porcentaje deportivo. Reportar alerta, evidencia y probabilidad por separado; estudiar el valor incremental de las alertas mediante comparaciones fuera de muestra entre probabilidades deportivas similares, controlando multiplicidad.
- No publicar porcentajes inventados ni certificar cobertura incompleta. La alta capacidad predictiva es un objetivo sujeto a validación, no una garantía.

Estado: alcance aprobado; implementación, entrenamiento y validación pendientes. Mantener intacta la rama main durante el desarrollo piloto.
