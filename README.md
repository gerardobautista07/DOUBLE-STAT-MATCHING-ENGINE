# Jornada DD integrada

## Telegram · señales individuales prepartido

[Workflow independiente](.github/workflows/telegram.yml) · [Evidencia y límites](reports/Telegram-DD.md)

Telegram queda autorizado únicamente para notificaciones individuales DD prepartido y una prueba identificada. No hay resumen diario. La hora de envío y el inicio se muestran en America/Mexico_City. Se consulta cada cinco minutos con objetivo de 20 minutos antes del encuentro. GitHub Actions puede retrasar u omitir ejecuciones. Una ventana perdida nunca se recupera tras el inicio.

DD Radar mantiene el universo completo. Para notificar exige identidad verificada, probabilidad válida condicionada a jugar, minutos estimados positivos y partido pendiente. Admite Available, Probable, Questionable y Unknown. Este último no confirma disponibilidad. Excluye Out, Doubtful y grados inferiores a A.

| Grado publicado | Menos de 40 % | Desde 40 % hasta menos de 70 % | Desde 70 % |
|---|---:|---:|---:|
| S | 3 | 4 | 5 |
| A+ | 2 | 3 | 4 |
| A | 1 | 2 | 3 |

El orden global es estrellas, grado, probabilidad sin redondear e ID ESPN numérico ascendente. El porcentaje se redondea a dos decimales solo en pantalla. Se eligen hasta 14 señales con dos o más estrellas. Una estrella únicamente completa el objetivo de siete si hay suficientes candidatos válidos. La gematría describe coincidencias sin valor predictivo demostrado.

Cada jornada NBA (fecha Eastern) conserva su orden inicial, reservas, bajas, sustituciones y cupos comprometidos en `reports/notifications/day-AAAA-MM-DD.json`. Se prepara antes del primer partido, automáticamente desde 105 minutos antes o mediante `prepare`. Ante una jornada ya iniciada sin plan completo se suspende la selección. La hora visible es de Ciudad de México. El envío requiere confirmación de ESPN dentro de los últimos 22 minutos y 30 segundos y antes del salto. Se vuelven a consultar los partes NBA y ESPN. Una baja Out o Doubtful solo permite sustituir por una reserva elegible dentro de su propia ventana. Los fallos parciales y reintentos nunca liberan cupos. Cada pareja jugador y partido cuenta una vez para todos los chats y fragmentos.

El formato de 5210802 muestra el grado original, estrellas, recinto y estado. Se presentan primero DD +1, luego partidos +1 e intervalos, con un máximo de cinco datos y seis correspondencias. Se priorizan DD directos con DOUBLE DOUBLE, jugador + DOUBLE DOUBLE o rival, fechas directas, primos y triangulares y contexto personal o de sede. Las expresiones temáticas solo refuerzan cruces respaldados por evidencia. No se recalculan grados ni probabilidades.

**Validación del 2 de enero de 2027.** La [simulación sin envío](https://github.com/gerardobautista07/DOUBLE-STAT-MATCHING-ENGINE/actions/runs/53291516008) leyó 528 fichas, identificó 85 elegibles y conservó los hashes del archivo de entrada y del ledger. El cuerpo de Deni Avdija coincidió con los 447 caracteres de la prueba sin pie. La [preparación](https://github.com/gerardobautista07/DOUBLE-STAT-MATCHING-ENGINE/actions/runs/53291614544) guardó [14 seleccionados y 71 reservas](https://github.com/gerardobautista07/DOUBLE-STAT-MATCHING-ENGINE/blob/a2e3b10/reports/notifications/day-2027-01-02.json) sin consumir señales. La primera simulación se detuvo ante un vínculo temático aislado en la presentación. El formato corregido exige que dicho vínculo refuerce un hito y una fecha coincidentes. [Pruebas completas](https://github.com/gerardobautista07/DOUBLE-STAT-MATCHING-ENGINE/actions/runs/53291515846).

### Destinatarios privados autorizados

1. En GitHub abre **Settings → Secrets and variables → Actions → Repository secrets**. Conserva `TELEGRAM_BOT_TOKEN` y el ID privado principal en `TELEGRAM_CHAT_ID`.
2. Para añadir chats, crea o actualiza `TELEGRAM_EXTRA_CHAT_IDS` con la lista completa de IDs adicionales autorizados. Puedes separarlos por comas, espacios o saltos de línea. Se ignoran los campos vacíos y se eliminan duplicados, incluido el principal.
3. Para retirar un destinatario, elimina su ID de la lista y guarda el secreto. Para volver al principal únicamente, elimina el secreto adicional. Si cambias el principal, comprueba que el anterior no figure en la lista adicional. Los trabajos ya en cola pueden conservar la configuración anterior. Cancélalos antes de una retirada inmediata.

Solo se aceptan IDs numéricos privados positivos de hasta 52 bits. Un principal inválido impide el envío. Los adicionales inválidos se omiten con un aviso sin datos personales. Verifica manualmente la titularidad de cada chat. No hay altas por `/start`, suscripciones públicas, webhooks ni servidores externos. Solo el paso de entrega recibe los secretos. Nunca incluir valores en archivos ni logs.

En Actions, Telegram DD prepartido ofrece `audit` para simular la selección sin enviar, `prepare` para guardar el plan sin enviar, `live` para respetar la ventana del cron y `test` para la única PRUEBA ya consumida. Para detener los envíos desactiva únicamente este workflow.

Cada señal se reserva antes de enviarse en `reports/notifications/<game_id>.json` por jugador ESPN, destinatario y parte numerada desde 1 en el orden de `part_status`. Las claves de destinatario son alias HMAC estables mientras se conserve el token. Al rotarlo cambian los alias, pero no se reabren reservas. Cada jugador conserva la lista fijada al reservar. Las entradas antiguas también bloquean reenvíos. Las altas solo reciben nuevas señales.

Un fallo individual detiene las partes restantes de ese chat y permite continuar con los demás. El workflow informa de la entrega incompleta al finalizar. CONFIRMED indica aceptación por la API, sin acreditar lectura. Ante RESERVED persistente, INCOMPLETE, UNCERTAIN, CHECK_FAILED, STOPPED o REJECTED, revisar el run y el chat. NOT_SENT marca las partes que no se intentaron. Si la ejecución se interrumpe antes de guardar resultados, la reserva bloquea duplicados. No hay reenvío automático. Nunca borrar ni reiniciar reservas.

**Validación multidestinatario.** [2d7325c](https://github.com/gerardobautista07/DOUBLE-STAT-MATCHING-ENGINE/commit/2d7325c) actualizó `.github/workflows/telegram.yml`, `data/telegram_dd.py` y `tests/test_telegram_dd.py`. Se ejecutaron 302 pruebas de unittest y 314 de pytest sin fallos. Las entregas múltiples, el fallo parcial y el reinicio con altas posteriores se probaron con transporte simulado. [CI](https://github.com/gerardobautista07/DOUBLE-STAT-MATCHING-ENGINE/actions/runs/53096918841) · [Auditoría sin entrega](https://github.com/gerardobautista07/DOUBLE-STAT-MATCHING-ENGINE/actions/runs/53096923300).

## H.2.4.2 · Operación y vigilancia

[Enmienda publicada](reports/H2.4.2-amendment.md) · [Vigilancia operativa](.github/workflows/watchdog.yml) · [Validación](reports/H2.4.2.md)

Vigilancia operativa DD consulta ESPN, restaura el ledger dos veces en memoria y revisa GitHub Actions al minuto 12 de cada hora UTC, al finalizar Jornada NBA y Seguimiento prospectivo DD, o por lanzamiento manual. Un único issue **DD · Incidencias operativas** conserva cambios de estado. Una repetición idéntica no escribe nada. Los huecos de captura se investigan sin crear pronósticos retroactivos.

Se comprueban hoy y tres fechas previas de Nueva York, además de pendientes más antiguos del ledger. Una abstención prepartido cuenta como captura. El reloj de 36 horas exige inicio efectivo comprobado. Un DNP es un resultado. Aplazamientos y cancelaciones confirmados se separan. Se revisan las últimas 48 horas de programación con dos horas de margen. Un cron horario completado sin ventana para analizar es legítimo. Los huecos que salen de la ventana quedan en el historial. Si GitHub Actions entero está inactivo, el monitor tampoco podrá ejecutarse hasta la recuperación del servicio.

La publicación admite tres intentos sin forzar Git. Si solo cambian rutas independientes conserva ambas publicaciones. Ante cambios en entradas protegidas, detenerse, revisar los commits y relanzar desde main actualizado. Nunca reemplazar lotes. Consultar el artefacto ledger-recovery de Jornada cuando corresponda.

### Cierre manual de temporada

Desde el 1 de abril de 2027 en Nueva York se recuerda revisar el calendario oficial. Antes de crear `reports/weekly/season_close.json`, comprobar en NBA.com el último partido regular 2026-27, incluyendo aplazados, y contrastar todas las actas e incidencias. Guardar un objeto JSON con `season` numérico 2027, `phase` igual a `REGULAR`, `source` igual a la URL exacta de la evidencia en https://www.nba.com/ y `last_day` igual a la fecha final real YYYY-MM-DD en Nueva York. Conservar en el commit la evidencia revisada. No crear el archivo si faltan pruebas.

Ejecutar `python -m data.weekly --refresh --commit "$(git rev-parse HEAD)"` tras el cierre de ese día local y revisar las exclusiones y pendientes. Versionar solo el justificante de cierre y lanzar el workflow semanal desde main para publicar el informe. La validación de formato y fechas no acredita por sí sola la fuente. El monitor nunca certifica la temporada. Sin cierre válido o con menos de 80 jornadas el resultado es inconcluso.

## H.2.4.1-B · Evaluación prospectiva

[Informe semanal](reports/weekly/weekly.md) · [Datos y cobertura](reports/weekly/weekly.json) · [Prerregistro](reports/H2.4.1-B-protocol.md) · [Verificación técnica](reports/H2.4.1-B.md) · [Cierre de H.2.2](reports/H2.2-cierre.md)

El workflow **Seguimiento prospectivo DD** se ejecuta los lunes a las 11:23 UTC y admite ejecución manual en main. Compara el original congelado con (DD + 1) / (partidos + 2) sobre las mismas participaciones, con una evaluación secundaria de la última captura anterior al inicio efectivo. La métrica principal es Log Loss. Se publican Brier, calibración, rangos e intervalos por jornada. Los DNP se registran sin puntuarlos. La información numerológica se muestra por separado.

La evaluación final exige el cierre verificado de la fase regular 2026-27, al menos 80 jornadas prospectivas según la [enmienda definitiva](reports/H2.4.2-amendment.md) del 1 de enero de 2027, mejora absoluta de 0,001 en Log Loss e intervalos favorables por fecha y por bloques. Las 90 jornadas originales se informan solo como referencia. La reserva experimental de H.2 para nuevas variables es independiente. La muestra anterior al registro se presenta aparte. Para reproducir una publicación sin consultar servicios externos, usa su commit y ejecuta `python -m data.weekly`. La comprobación de [paridad de A](reports/H2.4.1-A.md) es independiente de la evaluación predictiva.

## H.2.4.1-A · Recuperación de la jornada

La jornada conserva los lotes originales del ledger y añade lotes JSONL comprimidos con XZ. Las fichas y el CSV se publican sin pérdida con tamaño y SHA-256 en [el manifiesto](reports/operation/archive.json). Para obtener los originales de esta revisión, ejecuta desde la raíz del repositorio

```sh
python -m data.operation_report --restore informes/consulta
```

El destino debe estar vacío o contener la misma captura. Los ejemplos de informes anteriores que leen el JSONL sin comprimir se pueden ejecutar sobre `informes/consulta/jugadores.jsonl`. Cada commit anterior conserva sus archivos en el formato de la época. La publicación distingue una jornada sin próximos encuentros de una con proyecciones. En ambas se conserva el seguimiento prospectivo.

## H.2.4 · Rotaciones y minutos prepartido

[Consulta y validación](reports/H2.4.md) · [Jornada CSV](reports/operation/jornada.csv.xz) · [Fichas JSONL](reports/operation/jugadores.jsonl.xz) · [Cobertura](reports/operation/resumen.json)

El bloque `rotation` muestra historial y variación de minutos, roles, compañeros Out, días de descanso y carga previa. `minutos_si_juega` es la mediana ponderada y `min_p10` y `min_p90` delimitan la dispersión histórica. Un rol inferido no acredita una alineación. La disponibilidad permanece separada de la probabilidad DD. Las fechas sin acta y las duraciones desconocidas se identifican en la ficha. Las nuevas variables son descriptivas y el modelo permanece congelado.

## H.2.3 · Matchup y defensa posicional

[Guía y validación](reports/H2.3.md) · [CSV por jugador](reports/operation/jornada.csv.xz) · [Datos y fuentes](reports/operation/jugadores.jsonl.xz) · [Cobertura](reports/operation/resumen.json)

La jornada añade al informe el contexto del rival después de calcular ambos motores. La columna `grupo` separa disponibles, estados sin confirmar y descartados. La probabilidad se mantiene condicionada a participar. En el CSV, `overall_dd_10` cuenta DD deportivos concedidos en los últimos diez encuentros observados, `overall_games_10` indica cuántos tienen acta utilizable y `estimated_pts_per100_10` mide la eficiencia estimada en `efficiency_games_10` partidos. Se ofrecen también sufijos 5, 20 y season. Los prefijos position, role y same_location distinguen la posición publicada agrupada, el rol inferido y la localía del defensor. Los valores ausentes permanecen vacíos.

## Lesiones y disponibilidad prepartido

[Validación operativa](reports/Disponibilidad.md) · [Inventario con fuente y horas](reports/operation/jornada.csv.xz) · [Evidencia por jugador y partido](reports/operation/jugadores.jsonl.xz) · [Cobertura de cada fuente](reports/operation/resumen.json)

La jornada conserva las 30 plantillas. En cada ficha, `availability` indica el estado reportado y `probability` estima el DD deportivo **si participa**. La probabilidad de participación permanece nula. Un jugador Out conserva su cálculo condicional si lo tiene y figura como descartado. Una abstención deportiva es independiente del estado de lesiones. Los dos motores calculan sus resultados antes de incorporar el parte.

- Se consulta el [parte oficial NBA](https://www.nba.com/players/injury-report) en PDF mediante `pdftotext` de poppler-utils. Se verifica la hora del encabezado y se vinculan fecha Eastern, equipo, rival, localía y nombre normalizado a una identidad verificada. Se consulta el último cuarto de hora y, si aún no hay PDF, hasta cuatro intervalos anteriores.
- Para ESPN se cruzan [lesiones](https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries) y resumen del encuentro. Se exige igualdad de ID de jugador y equipo, estado y hora, próxima cita programada con los mismos equipos y hora de inicio, y mención explícita de día y rival en el parte. Se limita a 48 horas entre publicación y partido y se descartan entradas con retorno previsto en la fecha del encuentro o antes.
- Se admiten `Available`, `Probable`, `Questionable`, `Doubtful`, `Out`, `Unknown`. Prevalece el parte NBA específico y se guardan ambas evidencias si existen. La falta de datos, un parte ambiguo, una identidad pendiente o la etiqueta genérica Day-To-Day sin estado explícito dejan la disponibilidad en Unknown. Los fallos de proveedor quedan en el resumen sin bloquear los motores.
- Además de las dos capturas diarias, Actions comprueba cada hora al minuto 41 UTC si hay encuentros en los siguientes 105 minutos en el último calendario publicado. En ese caso ejecuta Jornada NBA completa. Los horarios de Actions pueden sufrir retrasos. El registro exige captura anterior al inicio y descarta una actualización tardía. Se puede lanzar manualmente con `verify_only=false`.
- La jornada operativa usa `--ledger reports/ledger --freeze`. Los originales permanecen inmutables. El campo `availability_report` conserva fuente, estado y marcas de publicación y consulta dentro del pronóstico o su revisión. Los registros anteriores a la integración se mantienen en su formato original.

## H.0.2 · Operación y recuperación de la jornada

[Auditoría del cierre](reports/H0.2.md) · [Inventario y pronósticos](reports/operation/jornada.csv.xz) · [Partidos e identificador de ejecución](reports/operation/evidencia.json) · [Seguimiento](reports/operation/resumen.json)

En GitHub Actions ejecutar **Jornada NBA** en `main` con `verify_only=false`. La jornada captura las 30 plantillas y horarios de ESPN, actualiza el histórico hoopR y consulta actas ESPN para cerrar pronósticos. Las fichas NBA y el contraste independiente de NBA CDN pueden faltar. En ese caso se conserva el estado de la fuente. Solo se reutilizan vínculos NBA verificados con el mismo ID ESPN, nombre normalizado, nacimiento y equipo. El archivo de Kaggle sigue disponible para auditorías históricas y deja de ser requisito diario.

El directorio `reports/operation/` se actualiza en cada jornada con resultados de ambos motores. Los escenarios completos se guardan en el artefacto `cobertura`, archivo `universal/jugadores.jsonl.gz`. El CSV incluye abstenciones. Cada probabilidad se refiere al DD deportivo condicionado a participar. La gematría sigue siendo descriptiva. Verificar la conclusión del trabajo completo antes de declarar éxito.

### Restauración en un entorno limpio

Instalar `python -m pip install -r requirements-sports.txt pytest`. Con el repositorio actualizado, la última copia se recupera siguiendo los pasos de `.github/workflows/jornada.yml`. El manifiesto Git `recovery/latest.json` identifica el archivo por SHA-256 en la publicación `dd-history`. El arranque inicial usa la copia versionada `recovery/history.sqlite.xz`. Si se pierde el servicio de publicaciones, se puede recuperar esa base inicial en un directorio limpio y volver a sincronizar hasta el corte vigente.

```bash
python -m data.checkpoint restore recovery
python -m data.history_sync
python -m data.sports_inputs
python -m data.cdn_contrast
python -m engine.daily_scan
python -m engine.universal --model models/2026-12-30 --ledger reports/ledger --freeze
```

La última orden restaura el ledger y añade pronósticos reales si procede. Para inspeccionar sin emitirlos, usar `sync_ledger(db, "reports/ledger", write=False)` tras abrir SQLite con `connect_history`. El restaurador verifica la suma, el tamaño, la integridad, las claves externas y el inventario. Rechaza bases existentes, diarios laterales y copias incompletas. Ante un fallo de verificación, conservar la base y sus diarios, investigar la discrepancia y recuperar otra copia válida por separado. La caché de CSV solo acelera descargas.

## Registro prospectivo

[H.0 y H.1 · Registro, resultados de Reid y López y fuentes](reports/H1.md)

Tras preparar SQLite, la jornada operativa guarda los originales, las revisiones y los resultados en tablas separadas. El flujo de GitHub añade lotes en `reports/ledger`. En encuentros sin cambios se evalúa el primer pronóstico. Los reprogramados se evalúan aparte con el último pronóstico desde el cambio y anterior al inicio efectivo verificado, incluido el original de un jugador incorporado después del cambio. Véase [H.0.1 · Reprogramaciones](reports/H0.1.md).

```bash
python -m engine.universal --model models/2026-12-30 --ledger reports/ledger --freeze
```

Para reproducir las consultas de H.1 con la captura del 30 de diciembre de 2026 y los CSV del archivo NBA, ejecutar `python -m data.h1`. Se requiere acceso a NBA.com cuando faltan actas en la caché. Los resultados quedan en [JSON](reports/H1.json) y [CSV por partido](reports/H1-games.csv).

[Resultados E–G y operación](reports/EG.md) · [Índice de 528 fichas](reports/jornada-2026-12-30.csv) · [Controles](reports/controls.json)

Instalar `pip install -r requirements-sports.txt pytest`. La ejecución programada de Jornada NBA incorpora el informe en `informes/universal`. El modo manual `verify_only` valida los componentes sin descargar archivos de proveedores.

# Consolidación A–D

[Comparativa, pruebas y límites](reports/AD.md) · [Cobertura](reports/cobertura_AD.json) · [Casos individuales](reports/fase2.md)

Dos motores independientes comparten SQLite. La documentación anterior describe también pilotos históricos.
Para reproducir la ampliación desde los archivos locales de la captura, instalar
`pip install -r requirements-sports.txt pytest` y ejecutar, en orden, `python -m data.sports_inputs`,
`python -m data.archive_context` y `python -m engine.daily_scan`. Los dos primeros requieren
`.career/history.sqlite`, `.career/box/*.csv`, `.career/Games.csv` y `.career/PlayerStatistics.csv`.
Los archivos fuente permanecen locales. La jornada publica copias verificadas de la base SQLite. Las consultas deportivas se exponen en
`sports_probability.bulk_model_pilot.shared_dataset(db, snapshot)`. No se deben reutilizar los resultados
de evaluación para seleccionar configuraciones.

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

## Escenarios diarios de DD

Desde la raíz del repositorio, prueba la jornada **simulada** sin red con Python 3.12.

```sh
python examples/demo.py > /tmp/jornada.json
python -m engine.scenarios /tmp/jornada.json > informe.json
```

Para consultar NBA Stats instala las dependencias con `python -m pip install -r requirements.txt`.
Prepara un JSON con la fecha y los participantes confirmados. La siguiente entrada
es ilustrativa y no acredita que el partido esté programado.

```json
{
  "date": "2026-12-29",
  "players": [
    {"player_id": 1628386, "team": "CLE", "opponent": "MIL",
     "location": "HOME", "arena": "Rocket Arena",
     "season_type": "Regular Season", "phrases": ["Mars"]}
  ]
}
```

Usa el mismo comando con la ruta de ese JSON. Cada jugador sin `game_history`
activa la consulta de carrera hasta ayer respecto a la fecha elegida. La consulta
requiere disponibilidad de NBA Stats. No se infieren alineaciones, lesiones ni minutos.
Para trabajar sin red, incluye la biografía y todos los partidos con y sin DD
en el formato de examples/demo.py. El archivo dd_records.json por sí solo es insuficiente.
El primer partido del historial se toma como debut. Un historial incompleto sesga los totales.

- Usa HOME o AWAY y Regular Season o Playoffs. El campo opcional season
  permite indicar una temporada como 2025-26 cuando no aplica el corte de octubre.
  El ámbito total incluye ambas competiciones. La conferencia usa la asignación
  actual salvo que cada partido indique opponent_conference como East o West.
- Puedes aportar full_name, surname, arena, phrases y last_meeting (AAAA-MM-DD).
  El último duelo jugado solo incluye partidos en que participó el jugador.
  Fija las frases antes del análisis para limitar coincidencias casuales.
- La lista se ordena por recent_rate, la fracción de DD en las últimas 20
  apariciones o menos si hay menos historial. sample indica el denominador.
  Esta referencia descriptiva no está calibrada como probabilidad futura.
- stats conserva los conteos, fechas y próximos hitos aplicables. alerts señala
  el paso de 665 a 666 partidos. scenarios agrupa por posible DD +1.
  highlights destaca DOUBLE DOUBLE o una unión de fecha y gematría.
  context muestra coincidencias adicionales, incluso para partidos e índices primos.
  Los grupos solapados no son observaciones independientes.
- Se admiten igualdad y un paso primo o triangular en ambos sentidos.
  Se omiten valores menores de 10 en las coincidencias para limitar ruido.
  dates conserva los valores originales. La barra vertical concatena meses
  o semanas y días restantes sin ceros iniciales. El 29 de febrero se
  conmemora el 28 en años no bisiestos. Los cifrados solo cuentan letras A-Z.
- La numerología es exploratoria. Para medir valor predictivo hay que fijar
  reglas antes de evaluar jornadas posteriores, comparar aciertos con la tasa
  histórica y controlar el número de comparaciones. No se ha validado esa ventaja.

Ejecuta `python -m pytest tests -q` con pytest instalado para comprobar el motor.

## Clasificación automática con ESPN

Ejecuta `python -m engine.daily` con Python 3.12 o abre Actions → Jornada NBA.
El flujo se programa a las 15:17 y 22:17 UTC y admite ejecución manual.
Cada ejecución deja jornada.md en el resumen y ambos informes en el artefacto
jornada. El JSON incluye escenarios, exclusiones y errores. Si falla una consulta
se marca la ejecución incompleta. La hora de captura corresponde al inicio.

Usa el calendario y las plantillas actuales de ESPN, con el registro individual
de la temporada en curso. Excluye Out, pretemporada y resultados desde
medianoche de Nueva York. Un DD requiere al menos dos categorías con diez
o más entre puntos, rebotes, asistencias, robos y tapones. Incluye triples dobles.
El modo diario no extrapola carrera ni debut. Las sedes, recuentos y últimos
eventos solo cubren esa temporada. Las lesiones pueden cambiar.

Se elige el máximo por jugador entre los posibles DD +1. La coincidencia
con DOUBLE DOUBLE vale 4 puntos, otra gematría vale 2 en su lugar.
Se suma 1 por igualdad directa, 1 por fecha y 1 por próximo partido
coincidente. Máximo 7. Los empates se ordenan por frecuencia reciente,
partidos y nombre. Cero indica ausencia de coincidencia admisible.
Es una regla exploratoria sin calibrar. El informe separa partidos pendientes
de los iniciados al consultar ESPN. Ningún resultado en curso alimenta el cálculo.

## Historial de carrera y partidos posteriores

Ejecuta `python -m engine.outlook` o descarga **proyecciones** en Actions →
Jornada NBA. Este trabajo se ejecuta junto al informe de temporada. Consulta
cuatro fechas desde hoy en Nueva York y hasta tres partidos por equipo.
Usa las plantillas actuales. Los traspasos, aplazamientos, rotaciones y cambios
de lesión posteriores a la captura pueden cambiar los escenarios.

### Cobertura

El calendario, las plantillas y los totales individuales proceden de ESPN.
Los [registros históricos de hoopR](https://github.com/sportsdataverse/sportsdataverse-data/releases/tag/espn_nba_player_boxscores)
se leen desde 2003-04. Solo se admiten apariciones de temporada regular y
playoffs anteriores a hoy. Se filtran las exhibiciones, el play-in, los DNP
y las finales de Copa conocidas hasta diciembre de 2026. Actualiza CUP para
las siguientes ediciones. Las franquicias se agrupan por su código actual.
El debut se estima con la primera aparición disponible.

Se comparan los partidos por temporada y fase con ESPN. Si difieren, se intenta
recuperar el registro individual de esa fase. Si la diferencia persiste se
excluye al jugador y se indican [partidos encontrados, partidos esperados]
en excluded. Un total ya actualizado durante la jornada puede causar una
exclusión temporal. La concordancia del número de partidos no garantiza
cada estadística. Los archivos previos quedan en .career/box. La temporada
actual se vuelve a descargar en cada ejecución.

### Lectura de los resultados

- proyecciones.md muestra hasta diez jugadores por fecha y supuesto, sin
  partidos ya iniciados ni jugadores marcados Out. En la sección primer partido
  no hay encuentros previos de ese equipo dentro del horizonte.
- proyecciones.json incluye también los partidos iniciados y las bajas como
  referencias condicionales. Filtra state por STATUS_SCHEDULED y revisa injury.
  El campo prior registra las hipótesis en orden. Cada encuentro previo admite
  ausencia, aparición sin DD o aparición con DD. Se generan 1, 3 y 9 ramas
  respectivamente para el primer, segundo y tercer partido. Los conteos de
  carrera incluyen playoffs. regular los separa. recent solo usa datos observados.
- Cada hito DD +1 se evalúa por separado. Se conserva la mejor evidencia de
  cada familia (DD, jugador, partido, edad, debut, calendario, intervalos y PJ).
  Una igualdad con DOUBLE DOUBLE aporta 4 puntos, con jugador o partido 2,
  y las demás igualdades o relaciones matemáticas 1. Primero se ordena por
  familias distintas, luego por puntos y frecuencia reciente. Las familias
  pueden estar correlacionadas. Las semanas completas se redondean hacia abajo
  y ‖ indica concatenación. Los valores inferiores a 10 se omiten.
- El modelo explora coincidencias. No estima la probabilidad de las ramas
  ni ha demostrado una ventaja predictiva. Una lista hits vacía indica que
  ningún hito superó los filtros.

## Base histórica de referencia

Desde la integración SQLite, el flujo Jornada NBA sincroniza primero las 30
plantillas y usa la misma base para los dos informes. El modo independiente
de ESPN sigue disponible para diagnóstico. Para reproducir el flujo local:

```sh
python -m pip install -r requirements.txt pytest
python -m data.history_sync
python -m engine.daily --sqlite
python -m engine.outlook
python -m unittest discover -s tests
python -m pytest -q
```

La sincronización escribe `.career/history.sqlite` e `informes/`. Se pueden cambiar
con --db y --out. Los dos comandos de jornada esperan la ruta predeterminada.
La caché de Actions puede caducar. Si se pierde, la primera ejecución volverá
a construir la base. Se conservan los CSV por temporada cerrada y un registro
de importación por jugador y año. Una aparición nueva invalida los cortes
afectados. Ante una corrección de origen, revisa dd_issue y el acta antes de
reprocesar. No se sobrescriben partidos conflictivos. La réplica de un mismo
corte vuelve a comprobar referencias y faltantes sin descargar el archivo anual.

### Consulta central

```python
from data.history_store import connect_history
from engine.scenarios import historical_dd

db = connect_history(".career/history.sqlite")
try:
    snapshot = db.execute("SELECT max(snapshot) FROM dd_snapshot").fetchone()[0]
    result = historical_dd(db, "NBA:203999", snapshot, evidence=True)
    print(result["coverage"], result["observed"], result["certified"])
finally:
    db.close()
```

La fecha identifica la captura de plantilla. Se consideran partidos hasta el
día anterior en Nueva York. Para los candidatos sin ID NBA usa ESPN:<id>.
Los contadores se consultan en observed. total combina liga regular y playoffs,
con desgloses separados por fase, rival, sede, equipo, conferencia y día.
Los grupos se solapan. Cada grupo admite fecha del último DD, partidos, DD
y, cuando corresponde, hitos +1 condicionados a participar. Las fechas futuras
y las ramas hipotéticas nunca se insertan en player_games. evidence activa los
cifrados y las referencias fijas del piloto en los estados aptos. La conjunción
de señales sigue siendo exploratoria. Para consultar una intersección de fases
y temporadas explícitas se conserva data.history_queries.query_dd.

### Cómo interpretar la cobertura

- CERTIFIED exige identificación cruzada, coincidencia del primer año NBA,
  recuentos de las fases observadas conciliados y contraste individual de
  **todas** las apariciones con la ficha NBA por fecha, sede, rival, fase y DD.
  Es la certificación interna del motor. Solo aquí se establece debut_date.
- COUNT_RECONCILED significa que coinciden los conteos publicados para los
  bloques recuperados. No demuestra que se haya observado cada partido.
  El campo certified permanece nulo y el debut no se usa como evidencia.
- PARTIAL indica referencias insuficientes o inicio de carrera sin confirmar.
  DISCREPANCY identifica un conflicto. PENDING conserva candidatos sin registros.
  No se generan señales ni hitos para estos tres estados en historical_dd.
  Un campo nulo no significa cero. La columna observed_games de SQLite mide
  filas recuperadas y no sustituye a expected_games.
- Las cifras son observaciones disponibles al ejecutar la captura. Las
  plantillas y los totales externos cambian durante el día. Un conteo publicado
  que ya incluya hoy puede dejar una fase en discrepancia hasta el siguiente
  corte. Las fichas NBA ofrecen solo los encuentros recientes. La ausencia de
  ambos proveedores para una temporada entera no demuestra inactividad.

[Informe agregado del 30 de diciembre de 2026](reports/cobertura-2026-12-30.json).
Los conteos por jugador y el historial binario no se versionan. Los informes
actualizados se generan como artefactos de Actions.

## H.2 · Protocolo obligatorio v1, previo al entrenamiento

Antes de iniciar cada bloque y antes de entrenar, ejecutar `python -m unittest discover -s tests -v` y `python -m pytest tests -q`, incluidas las regresiones prospectivas. Cualquier fallo, prueba omitida o imposibilidad de ejecución bloquea el avance. Versionar en main fuentes, definiciones, disponibilidad, cortes, modelo, hipótesis, métricas y reglas antes de entrenar. Cada modificación exige una versión previa nueva. Cerrar cada bloque con pruebas focalizadas y ambas suites.

### H.2.1 · Minutos estimados y rol

- Referencia congelada en `models/2026-12-30`, XGBoost sigmoide de 27 entradas del Motor 1. Objetivo condicional a jugar, DD en dos de PTS, REB y AST ≥10. Mantener el Motor 2 independiente y el ledger intacto.
- SQLite `sports_dd`, actas ESPN y archivo hoopR mediante `sports_game_stats`. M es la media de minutos de las últimas cinco apariciones del jugador, calculada con segundos divididos por 60. R es la proporción de titularidades de las últimas diez apariciones, un indicador de rol y no una alineación anunciada. Ambas ventanas incluyen cambios de equipo. Exigir ventana completa. Si falta un dato, usar la probabilidad base para esa fila en el brazo afectado y contabilizar el faltante. Ninguna imputación a cero.
- Cerrar datos al final de la víspera en Nueva York. Excluir toda la jornada objetivo de los historiales. Prohibidos minutos efectivos del partido objetivo, alineaciones reconstruidas de ese partido, información posterior o sin disponibilidad prepartido verificable para producción. El archivo histórico permite simulación retrospectiva, sin acreditar por sí solo cuándo se publicó cada dato.
- Reproducir la cohorte conciliada o certificada de la captura 2026-12-30 con prefijo deportivo completo y al menos 20 apariciones previas. Entrenar hasta 2025-06-30, calibrar de julio a diciembre de 2025 y comparar de enero a junio de 2026. Mantener los parámetros de F (250 árboles, profundidad 4, tasa 0,05, semilla 42, sigmoide logística C=1000). No abrir julio–diciembre de 2026 para selección ni reutilizarlo como confirmación.
- Comparar base, base+M, base+R y base+M+R en idénticas claves de fecha, jugador y partido con el mismo corte. Medir también el aporte de cada variable retirándola del conjunto. Publicar cobertura, faltantes, abstenciones de referencia y cambios por brazo. Conservar todas las fichas en operación.
- Métrica principal Log Loss media con probabilidades acotadas a [0,000001, 0,999999]. Secundarias Brier Score y error de calibración esperado (ECE, diez intervalos iguales). Diferencias candidato menos referencia. IC del 95 % por percentiles de 5.000 réplicas bootstrap pareadas por fecha completa, semilla 42. Por dependencia entre jornadas usar además bloques móviles circulares de siete jornadas consecutivas y exigir ambos contrastes.
- Umbrales preestablecidos para desarrollo y confirmación independiente. Exigir Δ Log Loss ≤ −0,001 absoluto y ambos límites superiores del IC por debajo de cero, Brier estrictamente menor, aumento de ECE ≤ 0,002 y ninguna abstención adicional. Para la pareja exigir además el mismo criterio en cada ablación. Entre opciones aptas elegir menor Log Loss, con desempate por menos variables y después M antes que R. Rechazar si incumple alguna regla. Datos insuficientes o de temporalidad incierta impiden promoción.
- Congelar un único candidato antes de iniciar la evaluación final. Reservar las primeras 90 jornadas NBA posteriores a esa congelación con captura prepartido verificable en paralelo y las mismas exclusiones de H.0.1. Una sola evaluación al cierre, sin seleccionar variables, hiperparámetros ni calibradores con ella. Si falla, exigir otra muestra futura para propuestas nuevas. Mantener el modelo operativo congelado hasta demostrar mejora fuera de muestra y publicar el antes y después.
- Ejecutar bloques pequeños. Las demás candidatas (posesiones, pace, defensa, matchup, rotaciones, disponibilidad y fatiga) requieren su propio registro previo antes de estudiarse. La complejidad matemática no justifica incorporar variables.

[Resultado H.2.1 y reproducción](reports/H2.1.md) · [Métricas e intervalos](reports/H2.1.json). Ninguna variante alcanzó el umbral. El comando `python -m sports_probability.h21 .career/history.sqlite` ejecuta ambas suites antes del experimento, lee SQLite sin modificarla y conserva el modelo operativo.

### H.2.2 · Prerregistro de posesiones, pace y exposición

Se mantienen los cortes, los umbrales y las condiciones de H.2 v1. Este bloque es retrospectivo y **no independiente**. H.2.1 y F utilizaron entrenamiento hasta junio de 2025, calibración de julio a diciembre de 2025 y selección de enero a junio de 2026. El piloto de pace usó entrenamiento hasta junio de 2025 y validación desde julio de 2025 hasta junio de 2026. F y los pilotos de pace y eficiencia también examinaron julio a diciembre de 2026 hasta el día 29. Esa última ventana queda excluida por completo del bloque.

- Fuentes de contexto histórico disponibles en la víspera por fecha de juego, sin garantía de hora de publicación en el archivo retrospectivo. Usar actas hoopR/ESPN de 2003-04 a 2025-26 en `.career/box`, solo regular y playoffs, sin DNP. Sumar por equipo, validar con `game_pace` y descartar totales incompletos, duplicados y duraciones incompatibles. Obtener los dos equipos del encuentro objetivo de SQLite. Actualizar historiales únicamente al cerrar la fecha Eastern. El acta objetivo nunca determina la disponibilidad de su propia predicción.
- Tres variables individuales. Q es la media esperada de posesiones del partido incluidas prórrogas históricas. Por encuentro previo promediar FGA + 0,44 × FTA − OREB + TOV de ambos equipos. P es pace esperado, normalizando cada estimación anterior a 48 minutos antes de promediar. Para Q y P promediar las medias de los últimos 20 encuentros válidos anteriores de cada equipo, exigiendo ambas ventanas completas. E es exposición estimada, P × minutos estimados / 48. Reutilizar exclusivamente la media prepartido de las cinco apariciones previas de H.2.1 como insumo experimental. Los minutos siguen fuera del modelo operativo.
- Único grupo PE para estudiar la contribución de la exposición junto al ritmo. Ablaciones PE frente a P y PE frente a E. Sin búsqueda de más combinaciones. Comparar cada uno de los cuatro brazos con el modelo congelado y con un control reentrenado de 27 columnas. Para el control y los candidatos usar la misma función de H.2.1, mismas filas y etiquetas en las tres ventanas, mismos parámetros, semilla 42 y calibración sigmoide. Comprobar la huella de desarrollo de H.2.1. XGBoost conserva los faltantes de ajuste. En desarrollo usar la predicción del control reentrenado si falta la variable y contar cada sustitución.
- Familia de diez diferencias de Log Loss (ocho contra referencias y dos ablaciones). Además de los IC 95 % marginales de las tres métricas, usar bandas simultáneas por máximo absoluto de las diez diferencias bootstrap centradas en su estimación puntual. Aplicar el percentil 97,5 del máximo en cada esquema (Bonferroni entre fecha y bloques de siete jornadas para cobertura familiar mínima nominal del 95 %). Mantener 5.000 réplicas pareadas por esquema, semilla 42. Brier y ECE son salvaguardas descriptivas.
- Exigir frente a ambas referencias y en cada ablación aplicable Δ Log Loss ≤ −0,001, límites superiores marginales y simultáneos negativos en ambos esquemas, mejora estricta de Brier, Δ ECE ≤ 0,002 y cero abstenciones adicionales. Desempatar por menor Log Loss, menor número de variables y orden alfabético. Cualquier selección es provisional hasta las 90 jornadas independientes del protocolo, con predicciones congeladas antes del encuentro. Ningún cambio operativo en este bloque.

[Resultados de H.2.2](reports/H2.2.md) · [Intervalos y cobertura](reports/H2.2.json). Ningún candidato superó el umbral. Se mantiene el modelo operativo.

### H.2.3 · Registro previo de contexto defensivo

Uso descriptivo exclusivamente después de los dos motores. Referencia congelada de H.2, sin entrenamiento, selección ni ajuste de probabilidades. Fuentes prepartido de esta versión inicial: actas hoopR de la fase y temporada del encuentro, eventos de SQLite hasta la víspera Eastern de la captura y posición ESPN de la plantilla de esa captura. Ventanas de los últimos 5, 10, 20 partidos del defensor y temporada observada. Mostrar DD deportivos, REB, AST y PTS concedidos, por localía, posición publicada y rol inferido con titularidades en al menos 6 de las 10 apariciones previas (suplente si menos de 5, empate indeterminado). Eficiencia estimada por 100 posesiones. Sin imputación de faltantes. La fecha del acta no acredita disponibilidad histórica. Una evaluación predictiva posterior requerirá prerregistrar hipótesis y comparaciones, controles y ablaciones conforme a H.2 antes de entrenar. No se abre la muestra reservada.

### H.2.4 · Protocolo descriptivo previo

Referencia congelada de H.2. Ningún entrenamiento, selección, simulación o cambio de probabilidad. Después de ambos motores se cruzan sports_dd de SQLite (actas ESPN de hoopR), calendario ESPN, plantilla, rol de H.2.3 y partes prepartido NBA/ESPN. Se excluye toda la fecha de captura Eastern y cualquier partido desde el día objetivo en adelante. Las cargas de 4 y 7 días usan fechas naturales anteriores al partido y exponen lagunas de calendario. No representan un diagnóstico. La carga individual incluye traspasos.

Para minutos condicionales se toman hasta 20 apariciones de la fase, temporada y equipo actuales. Se exige identidad verificada, al menos cinco apariciones y minutos positivos conocidos en toda la ventana. Mediana y percentiles empíricos ponderados 10 y 90 con semivida de cinco apariciones. Peso doble para actuaciones del rol inferido en H.2.3 cuando se conoce. No se estima participación, no se adjudican minutos vacantes ni se infiere una titularidad por lesión ajena. Out queda fuera de la proyección activa. El rango describe dispersión histórica, sin cobertura probabilística garantizada. Comparar roles de dos bloques consecutivos de diez apariciones. Conservar observaciones conjuntas de minutos, PTS, REB y AST para uso posterior. Cualquier promoción requiere evaluación independiente conforme a H.2.
