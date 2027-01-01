# Telegram DD · validación de notificaciones prepartido

Corte de la intervención en main desde 55b5418. [Implementación f23053d](https://github.com/gerardobautista07/DOUBLE-STAT-MATCHING-ENGINE/commit/f23053d) y [optimización y pruebas 45cc7e7](https://github.com/gerardobautista07/DOUBLE-STAT-MATCHING-ENGINE/commit/45cc7e7).

| Requisito | Estado | Evidencia |
|---|---|---|
| 1. Ventana individual | CUMPLIDO | [Workflow](../.github/workflows/telegram.yml) cada cinco minutos. [Ejecución live fuera de ventana](https://github.com/gerardobautista07/DOUBLE-STAT-MATCHING-ENGINE/actions/runs/53087034386) sin descarga de ledger, artefacto ni envío |
| 2. Selección | CUMPLIDO | [Auditoría de datos publicados](https://github.com/gerardobautista07/DOUBLE-STAT-MATCHING-ENGINE/actions/runs/53086980074) con 145 candidatos entre 17 encuentros. Orden S, A+, A por partido, estructura directa y familias del grupo principal antes de probabilidad. Sin cupos |
| 3. Formato | CUMPLIDO | [Pruebas](../tests/test_telegram_dd.py) de texto exacto, CDMX, ausencia de probabilidad y reconstrucción Unicode. Se generarían 171 partes para esa captura |
| 4. Evidencia gemátrica | CUMPLIDO | [Lector](../data/telegram_dd.py) de ranked_links, milestone_evidence y temporal_evidence. Solo grupos elegibles, sin recálculo, con expresiones, cifrados, fechas y operaciones guardadas |
| 5. Disponibilidad | CUMPLIDO | Se contrasta con la última captura del ledger. Se conservan Available, Probable, Questionable, Doubtful y Unknown. Se excluyen Out y discrepancias. La probabilidad se muestra condicionada a jugar |
| 6. Duplicados | CUMPLIDO | La API Contents de GitHub exige SHA vigente para actualizar. La creación concurrente sin SHA falla si ya existe. Reservas previas al envío por evento y jugador. Pruebas de carrera, reinicio, dos encuentros simultáneos y respuestas inciertas |
| 7. Seguridad | CUMPLIDO | Secretos exclusivamente en el paso de entrega. Sin redirecciones ni registro de URL, excepciones con credenciales o respuestas. El listado de secretos por la integración local dio 403. Actions pudo utilizarlos |
| 8. Integridad | CUMPLIDO | Sin diferencias desde 55b5418 en engine, sports_probability, models, reports/ledger, data/prospective.py, data/weekly.py, protocolo, enmienda o recovery. SQLite solo en memoria |
| 9. Validación | CUMPLIDO | 297 unittest y 309 pytest, 11 pruebas específicas. [CI](https://github.com/gerardobautista07/DOUBLE-STAT-MATCHING-ENGINE/actions/runs/53086980622) y [PRUEBA real](https://github.com/gerardobautista07/DOUBLE-STAT-MATCHING-ENGINE/actions/runs/53086730693) satisfactorios |

El chat recibió una solicitud de prueba independiente. La API confirmó una parte de una. [Reserva 9ca8d45](https://github.com/gerardobautista07/DOUBLE-STAT-MATCHING-ENGINE/commit/9ca8d45) y [confirmación 782a707](notifications/test-v1.json). No acredita lectura humana. El identificador de prueba no ocupa una señal de producción.

## Procedencia y límites

- [Jornada 53077727595](https://github.com/gerardobautista07/DOUBLE-STAT-MATCHING-ENGINE/actions/runs/53077727595) publicó el artefacto cobertura. La descarga local no estuvo disponible. GitHub Actions lo descargó directamente por el identificador de evidencia. El informe compacto no contiene todas las operaciones. Si falta el artefacto, el workflow falla sin reconstruir conexiones.
- Las dos fuentes de horario son el calendario y la ficha de ESPN, del mismo proveedor. Se comprueban evento, equipos, localía, fecha y estado. Se exige un inicio futuro concordante y ausencia de juego efectivo. Ante cambio de fecha se necesita la nueva publicación y la conciliación del ledger. Un retraso sin nueva hora verificable no amplía la ventana.
- Se abre la ventana 22 minutos y 30 segundos antes, para que el primer control de cinco minutos caiga alrededor de T−20. Los controles tardíos solo pueden actuar antes del inicio. Se verifica cada parte y se espacia el envío. Fechas internas de la NBA en Nueva York, presentación en Ciudad de México.
- La disponibilidad corresponde al pronóstico publicado y puede cambiar después. Los servicios externos pueden sufrir retrasos, errores o límites de frecuencia. La planificación de GitHub no garantiza puntualidad. Ningún partido estaba en ventana durante la validación. No se observaron aún entregas de producción ni se adelantaron señales. Las pruebas de simultaneidad y fallos son regresiones locales.
- La reserva permanece bloqueada tras una interrupción. El estado final se persiste al terminar el lote de cada encuentro. Si se pierde esa actualización, se conserva RESERVED para evitar duplicados. Revisar manualmente cualquier estado distinto de CONFIRMED.
- Pytest avisó de obsolescencia de CallSpec2 en anyio. Actions indicó compatibilidad de Node y un aviso de url.parse en la descarga. Sin fallos de pruebas ni cambios en los motores o el protocolo de 80 jornadas.
