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
