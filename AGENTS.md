# Instrucciones permanentes de DOUBLE-STAT-MATCHING-ENGINE

## Objetivo y alcance
- Construir un motor de investigación de escenarios futuros de Double Double (DD) NBA, conectando antecedentes deportivos verificables con gematría, fechas y propiedades numéricas. No afirmar capacidad predictiva sin backtesting fuera de muestra.
- Analizar a TODOS los jugadores NBA activos y sus próximos partidos, no solo una selección. Cada jugador identificado por cualquiera de las fuentes debe aparecer en el inventario y en el balance de cobertura; distinguir verificado, pendiente, sin partido, no disponible y sin coincidencias. Las muestras sirven para pruebas, nunca como límite del análisis final. Recuperar su historial desde el debut, con límite inicial 2003 (temporada 2003-04); no construir un catálogo histórico de retirados. Si la cobertura es incompleta, declararlo y no presentar totales parciales como totales de carrera.
- Mantener temporada regular y playoffs separados y permitir una consulta combinada explícita. Excluir pretemporada, All-Star y otras competiciones del alcance por defecto; documentar tratamiento de play-in y partidos especiales antes de incorporarlos.
- DD del proyecto: al menos dos de PTS, REB, AST >= 10; un partido con las tres cuenta como un DD. No analizar puntos, rebotes, asistencias, robos, tapones o TD como mercados o reportes separados. Si se compara contra DD oficial de cinco categorías, distinguir la definición; no mezclar contadores.

## Fuentes y calidad
- NBA CDN (cdn.nba.com) y ESPN son las fuentes operativas acordadas. No introducir peticiones necesarias a stats.nba.com, PlayerGameLogs o CommonPlayerInfo. Catálogos estáticos de nba_api son admisibles si se comprueba su actualidad.
- Preservar IDs NBA y ESPN por separado, con correspondencias verificables; nunca emparejar por aproximación ni inventar IDs, estadísticas o fechas.
- Conservar todos los encuentros disputados (DD=0 y DD=1), incluyendo equipo histórico, rival, localía, fecha del partido, tipo de temporada, arena cuando se verifique, procedencia y corte temporal. DNP no cuenta como partido jugado.
- Debut es el primer partido real verificado, no draft ni primera fecha de una muestra. Reconciliar cobertura y totales independientemente; distinguir ausente, cero, incompleto y desconocido.
- Usar fechas del encuentro en zona horaria NBA explícita (Eastern como convención de calendario del proyecto), con timestamps originales para auditoría y ausencia de fuga de resultados futuros. Cachear y reanudar descargas; respetar límites de fuentes y no sobrecargarlas.

## Motor de escenarios
- Consultas combinables de carrera, temporada, equipo, rival, conferencia, división, local/visitante, día semanal, mes, arena, regular/playoffs; DD, partidos, rachas, último DD/partido de cada subconjunto, nacimiento y debut con aniversarios, último enfrentamiento entre equipos.
- Escenarios distintos: juega y registra DD; juega sin DD; no juega. Incrementar únicamente los contadores aplicables al contexto.
- Ocho cifrados: Ordinal, Reduction, Reverse Ordinal, Reverse Reduction, Sumerian, Satanic, Reverse Satanic, Latin. DOUBLE DOUBLE en ese orden: 118, 46, 206, 62, 708, 538, 626, 562.
- Cruzar nombre completo, nombre/apellido y variantes registradas, nombre + DOUBLE DOUBLE, equipo/rival, ciudad, abreviaturas, arena, fechas, hitos y REVELATION. Sus referencias solicitadas son 121, 59, 1010, 67; los tres primeros se reproducen según los cifrados actuales, 67 es una referencia externa pendiente de documentar.
- Descomponer fecha del partido, intervalos de días, semanas, meses, años, cumpleaños, debut y DD relevantes; primos, índice primo, triangular e índice triangular, transformaciones registradas. Etiquetar concatenaciones y operaciones, sin confundirlas con igualdad directa.
- Priorizar conexiones exactas, cortas, contextualizadas y vinculadas al escenario DD. Grafo con procedencia y operaciones explícitas, referencias simbólicas predefinidas, evitar asociaciones forzadas y evidencia redundante. No usar cuotas ni líneas.
- Backtesting cronológico: información disponible antes del encuentro, hipótesis predefinidas, comparar con frecuencia histórica DD, evaluar falsos positivos y fuera de muestra. Un puntaje de coincidencias no es probabilidad calibrada.

## Flujo de desarrollo
- Usuario trabaja desde iPhone. Entregar archivos completos cuando se soliciten, explicar decisiones y proporcionar enlaces a ramas/ejecuciones.
- Leer versión vigente de main antes de cambios; trabajar en ramas de desarrollo con autorización. No modificar, fusionar ni publicar sobre main sin autorización explícita posterior a revisión y pruebas.
- Avanzar por fases: fuentes y cobertura, historial persistente, consultas DD, gematría/fechas/números, escenarios y grafo, backtesting, reportes diarios.
- Conservar módulos y pruebas funcionales. Ejecutar `python -m unittest discover -s tests -v` y pruebas nuevas relevantes. Distinguir pruebas simuladas, muestras reales y cobertura demostrada; no declarar éxito sin evidencia.
- No introducir secretos ni credenciales. No alterar registros históricos en pruebas de conexión. Mantener permisos de workflows mínimos; usar datos de prueba aislados.
- La fase piloto verifica ESPN individual, reconciliación de partidos y cobertura del inventario activo; no declara una base de carrera completa ni ejecuta matching de producción todavía.
