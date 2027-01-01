# Disponibilidad prepartido · 31 de diciembre de 2026, Nueva York

## Interpretación

El informe incluye a todos los jugadores, también a quienes están descartados. Available indica que el parte los declaró disponibles y no garantiza que jueguen. Probable, Questionable y Doubtful son categorías publicadas, sin equivalencias porcentuales. Out identifica un descarte explícito. Unknown indica que no hubo confirmación válida. La columna de DD conserva la estimación condicionada a jugar incluso para Out. La probabilidad de participar permanece sin estimar.

La actualización se realiza después de calcular las dos salidas. El procedimiento no modifica el modelo, sus variables, la gematría ni los umbrales. Las actas finales continúan determinando participación y DNP. Un descarte prepartido no se registra como DNP ni como DD negativo.

## Control de fuentes y temporalidad

1. El PDF de la NBA debe tener cabecera compatible con la hora de publicación. Se verifica equipo, fecha del partido, localía y rival antes de vincular un nombre normalizado a una identidad verificada. Los duplicados ambiguos quedan sin confirmar.
2. Para ESPN se consultan [el índice](https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries) y el resumen por ID de evento. La coincidencia de ficha es insuficiente. Se exige que el parte mencione el día y el rival y que se correspondan los identificadores, la hora y el estado. Se excluyen las publicaciones a más de 48 horas del partido y los retornos indicados para esa fecha o antes. Esta regla conservadora puede dejar en Unknown lesiones prolongadas.
3. Se comprueba publicación ≤ consulta ≤ captura < inicio previsto. La NBA tiene precedencia y la discrepancia queda marcada. El ledger conserva identidad, encuentro, estado y evidencias dentro del payload. La hora de consulta de cada fuente se conserva por separado. Ausencias y errores de red no acreditan disponibilidad.
4. Se mantienen las dos ejecuciones diarias y se añade una comprobación horaria del calendario publicado. Se activa una jornada completa cuando hay un inicio dentro de 105 minutos. GitHub puede retrasar una ejecución. Una reprogramación no reflejada aún en el calendario o un cambio de última hora pueden quedar fuera de la captura.

## Comprobación local real

A las 19:07 ET se consultó el [parte oficial de las 19:00 ET](https://ak-static.cms.nba.com/referee/injury/Injury-Report_2026-12-31_07_00PM.pdf). El documento contenía 132 filas con estado. No todas correspondían al próximo encuentro ni a identidades verificadas. Se contrastaron 12 resúmenes de ESPN en la ventana de 48 horas.

Se obtuvieron 64 estados explícitos de la NBA, incluidos ocho Out corroborados por ESPN. Quedaron 453 fichas sin parte aplicable y 11 sin identidad verificada. Se compararon las 528 probabilidades o abstenciones y los grados de ambos motores con la captura de H.0.2 y coincidieron. La ejecución local de contraste no añadió pronósticos al ledger.

El primer intento de Actions (53059665266) se canceló antes de publicar. Se detectó que las fichas de ESPN contra Washington aún mostraban los descartes de Keldon Johnson y Jayden Quaintance contra Charlotte. La validación de día y rival dejó ambos en Unknown para Washington. La regresión cubre los dos tipos de desajuste.

## Jornada de GitHub Actions

[Ejecución completa 53059875383](https://github.com/gerardobautista07/DOUBLE-STAT-MATCHING-ENGINE/actions/runs/53059875383) con `verify_only=false`. [Captura fija de resultados](https://github.com/gerardobautista07/DOUBLE-STAT-MATCHING-ENGINE/tree/0a19584/reports/operation). El 31 de diciembre de 2026 a las 19:10:10 ET se recuperó el parte oficial de las 19:00 ET y se consultaron los resúmenes de 12 partidos dentro de la ventana ESPN. Sin errores de las fuentes de disponibilidad ni discrepancias entre estados explícitos aceptados.

| Estado | Jugadores | Fuente del estado |
|---|---:|---|
| Available | 3 | NBA |
| Probable | 1 | NBA |
| Questionable | 14 | NBA |
| Doubtful | 3 | NBA |
| Out | 43 | 35 NBA y 8 NBA corroborados por ESPN |
| Unknown | 464 | 453 sin parte aplicable y 11 sin identidad verificada |

Son 64 estados explícitos entre 528 jugadores de 30 equipos. Los ocho descartes corroborados por ESPN corresponden a OG Anunoby, Landry Shamet, Zion Williamson, Chet Holmgren, Walker Kessler, Tobi Lawal, Kyrie Irving y Tim Hardaway Jr. Se cuentan una sola vez. El resumen CSV muestra la fuente prioritaria. El JSONL conserva también las fuentes concurrentes, las URL, la hora de publicación y los momentos de consulta.

Por ejemplo, el parte clasificó a Cooper Flagg como Doubtful frente a Houston. El 49,84 % de DD condicionado a que juegue no expresa su probabilidad de participar. Se conservaron las 430 estimaciones y 98 abstenciones. La coincidencia de los 528 grados y probabilidades o abstenciones frente a H.0.2 se verificó por ID ESPN.

## Integridad y pruebas

El [lote de la jornada](ledger/20261231T191044081361.jsonl) contiene 528 revisiones, incluidas las fichas Unknown. La restauración desde la base inicial y los lotes reprodujo las 528 fichas, sus fuentes y las condiciones de tiempo. Los 702 originales y las 466 revisiones previas permanecieron idénticos campo a campo. El total pasó a 994 revisiones.

Se ejecutaron 246 pruebas unittest y 258 pytest, sin omisiones ni errores de importación. Se observó un aviso de obsolescencia de AnyIO. Las regresiones cubren estados ambiguos, equipo, identidad, rival, hora, interrupción de ambos proveedores y conservación de revisiones. No se inició matchup.

La jornada completa terminó correctamente. Se descargó la copia SQLite de [dd-history](https://github.com/gerardobautista07/DOUBLE-STAT-MATCHING-ENGINE/releases/tag/dd-history) con el [manifiesto de la ejecución](https://github.com/gerardobautista07/DOUBLE-STAT-MATCHING-ENGINE/blob/7237f76/recovery/latest.json). Tras restaurarla y sincronizar el ledger, se verificaron de nuevo los 1.168 registros anteriores y las 528 revisiones nuevas.
