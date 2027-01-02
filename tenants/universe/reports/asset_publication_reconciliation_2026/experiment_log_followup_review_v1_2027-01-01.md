# Revisión de seguimiento de alias del Experiment Log — 2027-01-01

## Alcance

Revisión focal de los diez grupos con discrepancia E24, seis grupos con E72 no capturado (No_Data/Pending) y seis grupos sin conflicto en `interacciones_totales`. Solo lectura. No se modificaron Experiment Log, snapshots, Publication Log ni Hypothesis Bank.

## A. Diez grupos con discrepancia E24

| Grupo | Meta ID | E24 en observación compuesta | Snapshot E24 | Estado | E72 observado / snapshot |
|---|---|---:|---:|---|---:|
| EXP-ALIAS-001 | `122180220915072582` | 0 | 354 | Captured | 522 / 522 (Captured) |
| EXP-ALIAS-002 | `122180221047072582` | 0 | 8 | Captured | 8 / 8 (Captured) |
| EXP-ALIAS-003 | `122180221125072582` | 0 | 30 | Captured | 44 / 44 (Captured) |
| EXP-ALIAS-004 | `122180221197072582` | 0 | 2 | Captured | 2 / 2 (Captured) |
| EXP-ALIAS-006 | `122180221335072582` | 0 | 1 | Captured | 2 / 2 (Captured) |
| EXP-ALIAS-007 | `122180221401072582` | 0 | 11 | Captured | 16 / 16 (Captured) |
| EXP-ALIAS-008 | `122180221479072582` | 0 | 9 | Captured | 11 / 11 (Captured) |
| EXP-ALIAS-009 | `122180221569072582` | 0 | 14 | Captured | 15 / 15 (Captured) |
| EXP-ALIAS-010 | `122180221659072582` | 0 | 514 | Captured | 3761 / 3761 (Captured) |
| EXP-ALIAS-011 | `122180221743072582` | 0 | 7 | Captured | 13 / 13 (Captured) |

En los diez casos, E72 de la observación compuesta coincide con el snapshot E72 `Captured`; E24 de la observación compuesta está en cero, mientras que el snapshot E24 `Captured` contiene un valor distinto de cero. Esto es una discordancia entre el campo agregado de Experiment Log y el snapshot E24; no autoriza copiar el valor, porque el snapshot es una captura independiente y debe preservarse su procedencia. El dato E24 de la observación requiere reconstrucción de trazabilidad antes de cualquier corrección.

## B. Seis grupos con E72 no capturado

| Grupo | Meta ID | Estado E72 | E24 | Lectura |
|---|---|---|---|---|
| EXP-ALIAS-015 | `122180615187072582` | No_Data | 0 (No_Data) | E72 figura No_Data; no tratar el cero como medición válida ni como corroboración positiva. |
| EXP-ALIAS-016 | `122180615283072582` | No_Data | 0 (No_Data) | E72 figura No_Data; no tratar el cero como medición válida ni como corroboración positiva. |
| EXP-ALIAS-055 | `122185547907072582` | Pending | 4 (Captured) | E72 sigue Pending; evidencia temporal incompleta. |
| EXP-ALIAS-056 | `122185547997072582` | Pending | 13 (Captured) | E72 sigue Pending; evidencia temporal incompleta. |
| EXP-ALIAS-057 | `122185548081072582` | Pending | 1 (Captured) | E72 sigue Pending; evidencia temporal incompleta. |
| EXP-ALIAS-059 | `122185548255072582` | Pending | 2 (Captured) | E72 sigue Pending; evidencia temporal incompleta. |

Los dos `No_Data` corresponden a respuestas de Insights no disponibles por permisos/unavailability; los cuatro `Pending` no tienen captura E72. No tratar los ceros de esos estados como mediciones ni como corroboración. Mantener estos seis grupos separados de los diez casos E24: cuatro grupos `Pending` sí tienen E24 `Captured` concordante; dos `No_Data` carecen de E24 medible.

## C. Seis grupos sin conflicto en `interacciones_totales`

| Grupo | Meta ID | Observaciones | Snapshots | Evaluación |
|---|---|---|---|---|
| EXP-ALIAS-005 | `122180221281072582` | Dos filas con `interacciones_totales=0` | Seis snapshots (E0/E24/E72 por alias) | E24/E72 No_Data en ambos alias; sin base para deduplicar ni declarar métricas verificadas. |
| EXP-ALIAS-017 | `122180615397072582` | Dos filas con `interacciones_totales=0` | Seis snapshots (E0/E24/E72 por alias) | E24/E72 No_Data en ambos alias; sin base para deduplicar ni declarar métricas verificadas. |
| EXP-ALIAS-045 | `122185546965072582` | Dos filas con `interacciones_totales=0` | Seis snapshots (E0/E24/E72 por alias) | E24/E72 No_Data en ambos alias; sin base para deduplicar ni declarar métricas verificadas. |
| EXP-ALIAS-048 | `122185547295072582` | Dos filas con `interacciones_totales=0` | Seis snapshots (E0/E24/E72 por alias) | E24/E72 No_Data en ambos alias; sin base para deduplicar ni declarar métricas verificadas. |
| EXP-ALIAS-052 | `122185547655072582` | Dos filas con `interacciones_totales=0` | Seis snapshots (E0/E24/E72 por alias) | E0/E24/E72 Captured en ambos alias, métricas totales cero; sin base para deduplicar ni declarar métricas verificadas. |
| EXP-ALIAS-058 | `122185548171072582` | Dos filas con `interacciones_totales=0` | Seis snapshots (E0/E24/E72 por alias) | E0/E24 Captured en ambos; E72 short No_Data y composite Pending; sin base para deduplicar ni declarar métricas verificadas. |

## Conclusión y tratamiento

- Los diez casos E24: conservar ambos registros; abrir investigación de procedencia del campo E24 en Experiment Log. No reemplazar el cero automáticamente por el snapshot.
- Los seis casos E72: conservar estado y evidencia; no convertir `No_Data`/`Pending` en cero válido ni forzar backfill.
- Los seis casos sin conflicto de total: no confundir ausencia de conflicto con integridad; mantener en revisión, en especial los cuatro con E24/E72 `No_Data` y el caso mixto `Pending`.
- Ningún grupo queda resuelto. No se cambia `resolution_status`, `decision`, ni se borra o fusiona ninguna fila.
- Próximo paso seguro: rastrear el origen de la escritura/actualización de `interacciones_24h` y `interacciones_72h` en `sync_observation()` y el ciclo de captura, usando Graphify + código + pruebas; preparar Decision Cards solo si emerge una decisión L2/L3. No hacer corrección retroactiva sin aprobación.

## Validación

- Grupos E24 discrepantes: 10 (EXP-ALIAS-001–011, excepto 005).
- E72 no capturado en los grupos con conflicto total: 6 (2 No_Data, 4 Pending).
- Grupos sin conflicto en total: 6 (005, 017, 045, 048, 052, 058).
- Fuentes: `experiment_log_total_conflict_review_v1_2027-01-01.csv`, `experiment_log_alias_resolution_dossier_v1_2027-01-01.md`, `experiment_log.csv`, `metrics/metrics_snapshot_log.csv`.
- Sin escrituras en datos canónicos, sin consultas a Meta, sin commit/push/deploy.


## D. Investigación de la ruta de sincronización E24 → Experiment Log

### Hallazgos confirmados en código

1. `run_capture_cycle()` obtiene snapshots mediante `get_pending_snapshots()`. Solo recorre los que están `Pending` o `Failed` reintentables y cuya ventana ya venció.
2. El llamado a `sync_observation()` está dentro de ese mismo bucle y solo se ejecuta después de procesar una ventana con estado `Captured` o `No_Data`. No existe una pasada independiente que lea snapshots ya terminales y repare/complete las observaciones faltantes.
3. `get_pending_snapshots()` agrupa por plataforma + identidad normalizada + ventana. Si cualquier alias del grupo ya está `Captured` o `No_Data`, la ventana completa queda fuera de la cola. Si hay varios candidatos pendientes, elige el ID más corto de Facebook.
4. `sync_observation()` asigna E24/E72 mediante `max(valor_existente, valor_recibido)`. No reduce métricas ya existentes, pero tampoco puede reparar una ventana si no vuelve a ser invocado con su snapshot.
5. El `publication_log_week2.csv` de los diez casos conserva el ID compuesto de Meta. Los snapshots de ambos alias se encuentran en el ledger, pero las observaciones también quedaron separadas en dos filas.

### Evidencia temporal de los diez casos

En los diez grupos, los snapshots E24 compuestos aparecen como `Captured` con valor distinto de cero, pero las observaciones compuestas conservan E24=0. Las observaciones compuestas fueron actualizadas en el momento de E72, y su E72 coincide con el snapshot E72. Los snapshots E24 fueron capturados antes de esa actualización E72.

Esta secuencia es compatible con que la observación se haya creado/actualizado en una pasada posterior y no se haya reconciliado desde el snapshot E24 terminal ya existente. Sin embargo, no identifica por sí sola qué proceso capturó cada fila ni demuestra que la ruta de `run_capture_cycle()` haya omitido el sync en cada caso.

### Historia de código

- `sync_observation()` y su llamada desde `run_capture_cycle()` ya aparecen en el commit `b0b36ad` del 2026-11-05.
- Los snapshots E24 de los diez casos se capturaron entre el 2026-11-07 y el 2026-11-09.
- Por tanto, la mera fecha de incorporación del código no explica la discrepancia: el mecanismo existía antes de esas capturas. Falta atribuir la ejecución histórica y confirmar si esos snapshots fueron procesados por el mismo entrypoint/versión desplegada.

### Diagnóstico provisional

La brecha estructural confirmada es que la sincronización de observaciones está acoplada al procesamiento de snapshots pendientes, en lugar de ser idempotente/reconciliable desde todos los snapshots terminales existentes. Esto permite que un snapshot `Captured` quede sin reflejar en Experiment Log si se creó o capturó por una ruta que no ejecutó el sync, si el sync falló y no se reintentó, o si la observación se creó después. No se puede seleccionar una de esas causas para los diez casos con la evidencia actual.

### Recomendación técnica, no ejecutada

Diseñar una reconciliación read-only/dry-run que recorra snapshots terminales E0/E24/E72 por identidad y ventana, compare los valores con la observación correspondiente y emita una cola de discrepancias con estado, timestamp, alias, snapshot_id y procedencia. Separar luego un mecanismo de reparación idempotente con auditoría y gate explícito. No ejecutar backfill ni modificar `experiment_log.csv` hasta validar el contrato y aprobar la migración.

No se modificó código, pruebas, ledgers ni configuración. No se ejecutó captura ni sync contra Meta.
