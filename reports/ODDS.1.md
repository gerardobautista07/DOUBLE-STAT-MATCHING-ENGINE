# ODDS.1 · Certificación de PropLine para DD Radar

**Dictamen — parcialmente apta.** PropLine permite observar el mercado NBA de doble doble y enlazarlo por identidad. La cobertura de jugadores es limitada y FanDuel solo ofreció el lado afirmativo. No queda certificada la equivalencia de liquidación con la probabilidad deportiva condicionada a jugar.

## Alcance y evidencia

Jornada del 1 de enero de 2027 en Nueva York. Se consultaron los partidos futuros de [ESPN](https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20270101) antes del primer encuentro. La muestra es de madrugada, más de 14 horas antes del primer salto. No mide cobertura a 20 minutos ni disponibilidad durante toda la temporada.

| GitHub Actions | Hora UTC del 1 de enero | Peticiones PropLine | Resultado |
|---|---|---:|---|
| [Autenticación 53108576563](https://github.com/gerardobautista07/DOUBLE-STAT-MATCHING-ENGINE/actions/runs/53108576563) | 07:44:12 | 1 | HTTP 200, 1.262 selecciones |
| [Contraste 53108720628](https://github.com/gerardobautista07/DOUBLE-STAT-MATCHING-ENGINE/actions/runs/53108720628) | 07:45:38 y 07:46:43 | 3 | HTTP 200, listado de 56 eventos próximos y dos capturas de 1.264 y 1.282 selecciones |
| [Detalle 53108911423](https://github.com/gerardobautista07/DOUBLE-STAT-MATCHING-ENGINE/actions/runs/53108911423) | 07:47:40 | 1 | HTTP 200, 1.282 selecciones, 26 fuentes |

El listado de 56 incluye otras fechas. El denominador independiente de esta jornada es seis. Se exigió coincidencia de equipos local y visitante, hora exacta y, cuando existe, identificador ESPN. Se restauró en el runner el [checkpoint del 31 de diciembre](https://github.com/gerardobautista07/DOUBLE-STAT-MATCHING-ENGINE/blob/e0a4795/recovery/latest.json), validado por SHA-256 e integridad SQLite y abierto en modo inmutable. Universo de 528 jugadores, 517 identidades verificadas. Cruce por `nba:<personId>` de PropLine, ID NBA verificado y equipo perteneciente al evento. Se contaron 49 filas con diferencias de nombre normalizado, sin sustituir la identidad por similitud textual.

## Cobertura de la última lectura

| Medida | Numerador / denominador | Cobertura |
|---|---:|---:|
| Partidos con mercado DD | 6/6 | 100 % |
| Jugadores con mercado entre las 12 plantillas | 69/212 | 32,55 % |
| Jugadores con mercado entre identidades verificadas de la jornada | 69/208 | 33,17 % |
| IDs publicados conciliados con SQLite y equipo | 69/69 | 100 % |
| Jugadores con YES en alguna fuente | 69/69 | 100 % |
| Jugadores con NO en alguna fuente | 65/69 | 94,20 % |
| Pares jugador y fuente con ambos lados | 315/967 | 32,57 % |
| FanDuel, partidos | 6/6 | 100 % |
| FanDuel, jugadores sobre plantillas | 53/212 | 25 % |
| FanDuel, jugadores sobre los cotizados | 53/69 | 76,81 % |
| FanDuel, NO | 0/53 | 0 % |

De los 212 integrantes, 143 no tuvieron oferta observada, incluidos cuatro sin identidad verificada. La plantilla no equivale a jugadores disponibles ni a señales Telegram. A las 07:46:43 los eventos ESPN 401910235 a 401910240 tuvieron respectivamente 12, 15, 9, 7, 11 y 15 jugadores. En la lectura previa hubo 68 en total.

**Fuentes con mercado.** FanDuel, DraftKings, Fanatics, Bally Bet, bet99, betpoint, dafabet, elabet, eurobet, fliff, lottomatica, novig, playnow, polymarket_us, sevenbet, sportzino, stoiximan, superbet_ro, unibet_ro, betparx, betrivers, unibet, eplay24, hardrock, kalshi y thrillzz. Son claves de proveedor e incluyen bolsas de intercambio. No se presume independencia entre ellas.

## Formatos, ausencias y calidad

- 390 YES y 235 NO explícitos. Según [OpenAPI 1.2.0](https://prop-line.com/openapi.json), una lista individual sin línea en este mercado representa YES. Se identificaron 497 selecciones así. Se admitieron 80 Over y 80 Under únicamente con línea 0,5. Total normalizado de 967 YES y 315 NO. Faltó NO en 652 pares jugador y fuente. No se calculó el lado ausente.
- 1.282/1.282 precios americanos presentes. Decimal exacto de origen en 197/1.282 (15,37 %), de Novig (94), Polymarket US (59) y Kalshi (44). Los 1.085 restantes carecen de decimal nativo. Para precios americanos enteros de magnitud mínima 100, la conversión es 1 + A/100 si A es positivo y 1 + 100/|A| si es negativo. Los extremos de las filas sin alertas fueron −166570 y +6600 (1,000600 y 67,00 convertidos). En FanDuel, −360 y +5000 (1,277778 y 51,00). Son extremos agregados, sin imputación. El extremo global requiere cautela y no se certifica su liquidez.
- Cero duplicados exactos o conflictivos por evento, fuente, ID y lado en el último corte. Tres selecciones suspendidas y con más de 300 segundos de antigüedad, dos en Novig y una en Dafabet. Ambas de Novig también difirieron en más de 0,51 unidades americanas al reconvertir el decimal exacto. Son alertas superpuestas que pueden reflejar redondeo. Quedaron 965 pares con algún lado sin alertas y 312 con ambos. Los 53 de FanDuel pasaron los controles.
- Se usó un umbral operativo local de cinco minutos desde `last_seen_at` y se separaron observaciones anteriores a `last_update`. No es un SLA. Antigüedad final de 15,37 a 664,02 segundos. Solo 154 filas aportaron `book_updated_at`. En 65,37 segundos de observación avanzó la marca de 846/1.257 selecciones comunes sin alertas (67,30 %) y cambió el precio de 70 (5,57 %). FanDuel renovó 53/53 marcas con un salto aproximado de 120 segundos y cero cambios de precio. Eso no establece una frecuencia fija. La [documentación](https://prop-line.com/docs) indica caché de FanDuel de hasta unos 90 segundos sin hora propia por precio.

## Compatibilidad de liquidación

La [NBA, DD2](https://www.nba.com/stats/help/glossary) admite cinco categorías. [El modelo](../data/sports_inputs.py) solo cuenta PTS, REB y AST. En 162.590 apariciones comparables de SQLite hubo una diferencia entre ambos indicadores. El [acta de ESPN del 21/12/2024](https://www.espn.com/nba/boxscore/_/gameId/401704952) confirma que Victor Wembanyama sumó 30 puntos, 7 rebotes, 3 asistencias y 10 tapones. Es DD oficial y negativo para el objetivo deportivo. Esta observación acredita una diferencia de definiciones, no cómo liquidó una casa ese evento.

**Liquidación específica de FanDuel pendiente de verificación.** La [página de reglas](https://www.fanduel.com/fanduel-sportsbook-house-rules) respondió HTTP 403 desde el entorno. PropLine distingue su evaluación con estadísticas oficiales de las reglas de cada operador. Su OpenAPI documenta resultados por evento para Hobby o superior. No se consultó el endpoint de pago. No se acreditaron reglas uniformes de categorías, DNP, prórrogas, anulaciones o correcciones. Hasta disponer de reglas por jurisdicción y una liquidación comprobable, no comparar directamente estos precios con la probabilidad del modelo.

## Consumo, seguridad y reproducibilidad

[Plan gratuito](https://prop-line.com/pricing) y [referencia oficial](https://prop-line.com/docs) con 1.000 peticiones diarias, 5 GB por día, reinicio a las 00:00 UTC, ráfaga de 10, tasa sostenida de 5/s y hasta 20 solicitudes simultáneas por clave. Las cabeceras X-Daily confirmaron 1 a 5 usadas y 995 restantes. Consumo de la fase del 0,50 % diario. Los cuerpos recibidos sumaron 180.624 bytes comprimidos según las lecturas del cliente. No se verificó un contador de ancho de banda facturado.

Ejecutar [ODDS.1 PropLine](../.github/workflows/propline.yml) manualmente en main con partidos próximos en la fecha Eastern. Por defecto consume una llamada a `/v1/sports/basketball_nba/odds?markets=player_double_double`. Para medir renovación, activar `repeat` (listado y dos capturas, tres llamadas). Solo el último paso recibe PROPLINE_API_KEY, enviada por cabecera X-API-Key al dominio oficial, sin redirecciones. No se conserva la respuesta ni se generan archivos de cuotas. Las lecturas futuras cambiarán con el mercado.

[Script](../data/propline_audit.py) y [regresiones](../tests/test_propline_audit.py). Commits 2fcf52e, f8107d0, 1a63cfa y c4eaefa. [CI](https://github.com/gerardobautista07/DOUBLE-STAT-MATCHING-ENGINE/actions/runs/53108911983). Localmente 307 unittest y 319 pytest satisfactorios. Aviso de obsolescencia CallSpec2 de anyio. Sin cambios en ambos motores, modelos, calibradores, ledger, Telegram o suscripciones. No se inició H.2.5.
