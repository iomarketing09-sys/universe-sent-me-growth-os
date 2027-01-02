# CGO — Growth Intelligence Integrity

**Tenant:** Universe Sent Me
**Corte:** 2027-01-01
**Estado:** auditoría y propuesta; fuentes canónicas preservadas.
**Modo:** read-only sobre ledgers de publicaciones, métricas, experimentos y canon.

## Dictamen ejecutivo

Growth OS ya cuenta con captura, snapshots, baseline, coverage, experiment review y una memoria compuesta. No está listo todavía para convertir automáticamente todo su historial en decisiones editoriales. Las principales restricciones son conflictos de identidad/métricas, cobertura incompleta de contexto editorial, inconsistencias entre capas del Experiment Log y validadores que no comprueban la misma semántica de ventanas que usan los consumidores.

No se ejecutó deduplicación ni migración del ledger de snapshots. No se modificaron publication log, Experiment Log, hypothesis bank, perfil canónico, Biblia, timers ni publicaciones.

## 1. Integridad de identidad y snapshots

### 1.1 Ledger actual

- `tenants/universe/metrics/metrics_snapshot_log.csv`: 1,296 filas.
- Grupos por plataforma + identidad normalizada + ventana: 1,095.
- Grupos alias Facebook corto/compuesto: 201; 402 filas implicadas y 201 filas adicionales.
- Estados de los pares: 183 Captured/Captured; 13 No_Data/No_Data; 5 mixtos (4 Captured/Pending y 1 No_Data/Pending).
- Conflictos entre alias: `total_interactions` 140; `reactions` 134; `comments` 97; `shares` 85.
- El detalle de snapshots del expediente previo coincide con los registros actuales inspeccionados en ID, plataforma, ventana, estado, tiempos y métricas; el manifiesto de fuentes, no obstante, está desactualizado y requiere regenerarse cuando se prepare la siguiente versión.

### 1.2 Cruce con publication log

- 67 IDs cortos de Facebook identificados en los candidatos.
- 66 tienen coincidencia por sufijo en `publication_log_week2.csv`; uno sin coincidencia: `122180221281072582`.
- 43 publicaciones tienen más de un registro por ID normalizado: 41 pares `scheduled/published` y 2 pares `published/published`.
- 2 de los 43 casos presentan diferencias entre fecha/hora de slot y el registro de Meta; se deben inspeccionar como discrepancias temporales, no fusionarlas automáticamente.
- En los pares donde ambos registros conservan los mismos valores temporales de slot, el compuesto publicado aporta `published_at` y suele carecer del nombre de asset que conserva el ID corto programado. Ambos registros contienen piezas complementarias de procedencia.

### 1.3 Recomendación

No aplicar `dedupe_snapshot_log()` a producción con la prioridad actual. No es seguro escoger simplemente la captura más antigua, más nueva ni la de ID compuesto: hay métricas contradictorias y diferencias de estado. Preparar una reconciliación nueva con tres resultados posibles por publicación/ventana: coincidencia corroborada, conflicto cuantitativo, o identidad/ventana dudosa. Preservar las dos filas originales y proponer un registro derivado con fuente, fecha y criterio explícitos; no reemplazar los registros fuente hasta aprobación separada.

## 2. Calidad de medición y contrato de ventanas

### 2.1 Estado y validación

`validate_snapshot_ledger('universe')` devuelve FAIL: 1,296 snapshots; 1,172 Captured; 103 No_Data; 21 Pending; cero Failed; 44 IDs literales incompletos según la implementación actual.

El validador agrupa por ID literal y acepta cualquier combinación de tres ventanas como completa. No filtra la tríada estándar E0/E24/E72. Un recálculo independiente por plataforma + identidad normalizada identifica 73 grupos con al menos una ventana estándar ausente (69 faltantes E0, 47 E24, 22 E72; los grupos pueden faltar más de una ventana). Los valores `E8h`, `E50h`, etc. y `LIFETIME_BACKFILL` no deben contar como E0/E24/E72.

### 2.2 Coverage

El módulo `measurement_coverage` informa:
- 1,296 snapshots y 382 publicaciones: 1,290 snapshots de Facebook, 6 de Instagram.
- Facebook: 1,105 filas de `total_interactions`, 336 publicaciones y 140 conflictos.
- Instagram: seis snapshots para dos publicaciones.
- 921 ventanas capturadas, 16 pendientes, 29 fallidas o No_Data según la fachada de Growth Memory (esta última cuenta usa un estado agrupado distinto y debe reconciliarse con el reporte por pares antes de convertirse en KPI público).

### 2.3 Riesgo de concurrencia y escritura

Dos timers activos ejecutan rutas de captura: Intelligence cada 30 minutos y el servicio IG cada 15 minutos. `run_ig_scheduler.py` sincroniza el publication log, ejecuta `run_all_tenants_cycle()` y luego el scheduler; el scheduler puede realizar una segunda captura post-publicación solo para tenants que publicaron, cambio ya implementado y probado.

`upsert_snapshot()` realiza lectura-modificación-escritura sin bloqueo compartido. Es un riesgo de lost update si procesos se solapan; no hay evidencia en esta auditoría de pérdida material causada por concurrencia. `record_scheduled_publication()` reescribe `publication_log_week2.csv` directamente, mientras el sincronizador de Meta usa archivo temporal + `os.replace()`. Recomendación: unificar escritores mediante helper atómico y lock por tenant; instrumentar PID/ciclo/row counts y comprobar los límites de solapamiento. No cambiar timers ni writers en este expediente.

## 3. Memoria de crecimiento y contexto editorial

La función read-only `build_growth_memory_snapshot('universe', '.')` devuelve corte 2027-01-01:

- 467 publicaciones publicadas reconocidas por la fachada.
- 238 con contexto completo asset + meme text (50.96%).
- 139 con contexto parcial (29.76%).
- 90 sin contexto (19.27%).
- Identidad asset + personaje: 297 publicaciones (63.60%).
- Contexto editorial (meme text o caption): 371 (79.44%).
- Contexto incompleto total: 229 publicaciones (parcial + ausente).
- 1,296 snapshots; 418 observaciones en el Experiment Log operativo.

La cobertura de Instagram es un hueco claro en el contexto compuesto: 52 publicaciones, seis assets, cero personajes, cero meme text y cero captions registrados en los contextos consultados. Debe comprobarse si la integración de Instagram necesita resolver alias/captions desde su publicación nativa, sin inferirlos.

La memoria compuesta informa además 1,121 publicaciones históricas validadas en una reconstrucción de versión `validated_2026-12-16`, 412 vínculos asset-publicación y 406 publicaciones únicas vinculadas. Esa fuente permanece separada de snapshots E24/E72, lifetime y métricas operativas; no mezclar familias de evidencia.

El perfil de conocimiento indica `VERIFIED` y enumera 90 documentos con autoridad canónica, aunque 81 están marcados CANON, seis PENDIENTE y tres UNKNOWN. No debe interpretarse `VERIFIED` como que cada documento listado tenga estado CANON. Permisos explícitos: lectura de metadatos canónicos automática; refrescar proyecciones requiere aprobación; escribir el repo canónico o promover pendientes a canon está prohibido.

## 4. Experimentos e hipótesis

- `experiment_log.csv` operativo: 418 filas; 416 Facebook, una Instagram y una TikTok.
- 417 filas no tienen `hypothesis_id`; solo una está vinculada a `HB-UNI-PLAT-001`.
- El banco `tenants/universe/experiments/hypothesis_bank.csv` contiene cinco hipótesis. `HB-UNI-001` y `HB-UNI-002` hacen referencia a OBS-UNI-001/002/003, que están presentes en los logs históricos `data/experiment_log.csv` y `experiments/experiment_log.csv`, no en el log operativo de 418 filas. No fusionar automáticamente esos registros.
- `experiment_review` para `HB-UNI-PLAT-001`: una observación válida de TikTok, Elara, Grupo A, 740 views, 36 likes, 0 shares; tasa (likes+shares)/views = 4.86% en snapshot acumulado observado cerca de siete días. No es una ventana analítica nativa de TikTok. No hay Grupo B ni muestra mínima de seis por grupo; no hay ganador.
- Esa única observación se incorporó después de publicar (`pre_registered=false`). Debe quedar señal descriptiva L0; no cumple el preregistro.

## 5. Aprendizaje multiplataforma que sí puede comunicarse

Los informes existentes de 21–22 diciembre son descriptivos, no causales:
- TikTok: cinco publicaciones clasificadas como relatable mostraron una señal, muy influida por un caso de alta interacción proporcional; requiere cohorte prospectiva comparable.
- YouTube Shorts: tres piezas de humor cotidiano tuvieron señales de retención, pero grupos pequeños y ventanas no balanceadas impiden generalizar.
- Instagram: inventario de 22 Reels con cobertura desigual; no existe evidencia suficiente para convertir cute/romántico en regla de asignación.
- Facebook: 33 Reels en el inventario, pero shares/comments del ledger antiguo pueden ser ceros no consultados y las clasificaciones heurísticas requieren revisión humana. No lanzar todavía la prueba de humor fuerte/albur.

## 6. Recomendaciones por prioridad

### P0 — Resolver integridad antes de optimizar
1. Crear expediente versionado v2 para los 201 grupos alias; revisar por publicación/ventana, cruzando `publication_log_week2.csv`, `publication_contexts.json`, snapshots, baseline y cobertura. Mantener filas fuente inmutables.
2. Investigar el ID corto sin cruce `122180221281072582` y los dos pares con fecha/hora discordantes.
3. Corregir el contrato del validador para tríada estándar E0/E24/E72, identidad normalizada y plataforma. El resultado debería separar incompleto, pendiente futuro, No_Data, conflicto y ventanas ad hoc.
4. Añadir escritura atómica + lock común para snapshots y publication log; probar concurrencia y fallos interrumpidos en entorno temporal.

### P1 — Cerrar trazabilidad operativa
5. Conciliar las tres capas del Experiment Log y el banco de hipótesis mediante un crosswalk append-only y un dry-run revisable; no copiar/migrar datos sin decisión propia.
6. Mejorar cobertura de contexto de Instagram y clasificar publicaciones antes de publicar; objetivo de la primera iteración: conocer exactitud y faltantes reales, sin inventar textos/personajes.
7. Incorporar al reporte de memoria la procedencia y fecha de captura por métrica, para no mezclar datos actuales, snapshots, ventanas de export y lifetime.

### P2 — Activar aprendizaje
8. Continuar TikTok como primer piloto, seguido por YouTube Shorts, uno a la vez. Mantener seis piezas válidas por grupo como mínimo exploratorio y ocho como objetivo, según el diseño existente.
9. Instagram debe permanecer en preparación editorial; Facebook, bloqueado hasta shares y ventanas de vistas fiables.
10. Recomendaciones permanentes de calendario/personaje/formato requieren L2; reglas replicadas requieren L3. La muestra actual solo sostiene L0/L1.

## 7. Decisiones no ejecutadas

- No deduplicar ni fusionar los 201 grupos.
- No reescribir snapshots, publication log, experiment log o hypothesis bank.
- No cambiar reglas de reutilización ni horarios.
- No activar experimentos ni programar/publicar contenido.
- No actualizar la Biblia ni refrescar proyecciones canónicas.
- No cambiar timers, credenciales, scopes ni configuración.

## 8. Fuentes principales

- `tenants/universe/metrics/metrics_snapshot_log.csv`
- `tenants/universe/publication_log_week2.csv`
- `tenants/universe/reports/historical_intelligence_audit_2026-12-31/`
- `tenants/universe/reports/intelligence_december_reconciliation_2026-12-31/`
- `tenants/universe/reports/video_history_analysis_2026-12-21_v1/`
- `tenants/universe/experiment_log.csv`
- `tenants/universe/data/experiment_log.csv`
- `tenants/universe/experiments/experiment_log.csv`
- `tenants/universe/experiments/hypothesis_bank.csv`
- `tenants/universe/historical/intelligence/`
- `tenants/universe/data/knowledge/tenant_knowledge_profile.json`
- `modules/intelligence/tenant_growth_memory.py`
- `modules/intelligence/metrics_snapshot.py`
- `modules/intelligence/measurement_coverage.py`
- `modules/social/meta_publisher.py`
- `tenants/universe/metrics/sync_publication_log.py`
- `docs/DECISION_LEDGER.md`

## 9. Avance P0 — conciliación v2 y validador (2027-01-01)

### 9.1 Conciliación v2 de alias

Se generaron los artefactos derivados:
- `snapshot_alias_reconciliation_v2_2027-01-01.csv` — 201 grupos, una fila por identidad/ventana, con ambos IDs y snapshot IDs, estados, timestamps, métricas principales, conflictos y cruce con publication log.
- `snapshot_alias_reconciliation_v2_summary_2027-01-01.json` — conteos, discrepancias temporales y SHA-256 de fuentes.

Clasificación: 140 grupos con conflicto cuantitativo; cinco con conflicto de estado; 56 con métricas principales coincidentes pero timestamps de captura distintos. Se encontraron cruces con publication log para 198 grupos y tres sin cruce directo. Esto difiere del recuento anterior de 66/67 candidatos porque la v2 cubre todas las combinaciones alias/ventana, no solo la lista de IDs cortos del expediente anterior.

Dos IDs del publication log tienen diferencias de slot de un minuto entre fila corta y compuesta:
- `122185545513072582`: 23-dic, 11:00 scheduled vs 11:01 published.
- `122186002347072582`: 26-dic, 11:00 vs 11:01; ambas filas aparecen published.

No se ha resuelto si el minuto refleja redondeo, zona horaria, modificación del slot o una diferencia real de ejecución. Se conservan ambas filas y no se propone corregirlas automáticamente.

### 9.2 Validador E0/E24/E72

Se corrigió `validate_snapshot_ledger()` para agrupar por plataforma + identidad normalizada, exigir exactamente las ventanas estándar E0/E24/E72 y no contar ventanas ad hoc como sustitutos. El resultado añade `standard_window_audit` con grupos, ventanas faltantes, estados, pendientes futuros, No_Data, Failed, conflictos cuantitativos y ventanas ad hoc. Las filas de alias permanecen intactas; el validador no deduplica ni fusiona datos.

Corte actual del ledger (1,296 snapshots): 382 grupos de publicación; 309 con las tres ventanas presentes y 73 incompletos. En 35 grupos aparece No_Data; 61 grupos presentan al menos una discrepancia entre alias en métricas principales; 12 grupos solo tienen ventanas ad hoc. Las categorías pueden solaparse y no deben sumarse como partición exclusiva. No se identificaron pendientes futuros en este corte.

Pruebas focales: `tests/test_metrics_snapshot.py tests/test_snapshot_log_atomic.py` — 28 passed. Suite completa: **737 passed, 294 warnings, 32.76s**. `py_compile` y `git -c core.whitespace=cr-at-eol diff --check` sobre los dos archivos de código/pruebas: sin errores.

### 9.3 Escritura y concurrencia — inspección, sin patch

Graphify confirma que `save_snapshot_log()` tiene callers en `upsert_snapshot()`, `capture_metrics.py` y `backfill_lifetime.py`. La escritura del snapshot ya usa archivo temporal, `fsync` y `os.replace`; el riesgo pendiente es el read-modify-write sin lock común y que todos los escritores participen del mismo contrato.

`record_scheduled_publication()` lee el CSV, modifica filas en memoria y abre el archivo destino directamente en modo escritura. Sus callers incluyen publicación de calendario y slot individual. Debe migrarse a escritura atómica y lock compartido, pero hacerlo de forma segura requiere coordinar el lock con todos los escritores/lectores concurrentes y cubrir interrupciones. No se aplicó patch parcial ni se cambiaron timers.

### 9.4 Graphify y límites

Tras el cambio del validador: `graphify update . --no-cluster` — 6,853 nodos y 17,818 raw edges. `graphify diagnose multigraph --json`: 0 nodos no verificados, 0 endpoints faltantes/colgantes, 0 edges no objeto; 13 self-loops y 320 pares dirigidos colapsados. Siete SQL continúan sin extracción por falta de `tree_sitter_sql`; no se instaló dependencia.

No se modificaron los ledgers fuente, no se deduplicó, no se migró ni se publicaron piezas. El workspace conserva modificaciones ajenas/preexistentes; no se hizo commit, push ni deploy.

## 10. Avance P0 — bloqueo y escritura atómica de ledgers (2027-01-01)

### 10.1 Contrato común

Se añadió `modules/intelligence/ledger_io.py` con dos primitivas compartidas:
- `exclusive_file_lock(path)`: lock interproceso `flock` sobre un archivo `.lock` estable asociado a la ruta canónica.
- `atomic_write_csv(...)`: escribe en temporal del mismo directorio, hace `flush`/`fsync`, preserva permisos existentes, reemplaza con `os.replace` y sincroniza el directorio. El caller debe mantener el lock durante toda la transacción.

### 10.2 Writers cubiertos

**Metrics Snapshot Log**
- `upsert_snapshot()` ahora mantiene lock durante lectura, modificación y reemplazo; ya no existe ventana de lost-update entre load y save.
- `save_snapshot_log()` serializa el reemplazo atómico.
- `normalize_snapshot_log()`, `backfill_total_interactions()` y `dedupe_snapshot_log()` mantienen lock durante toda la operación de mantenimiento.
- `capture_metrics.py` y `backfill_lifetime.py` dejaron de construir snapshots completos desde una lectura potencialmente obsoleta y ahora hacen upsert transaccional por snapshot.
- Los callers de captura del ciclo normal ya usan `upsert_snapshot()`.

**Publication Log**
- `record_scheduled_publication()` mantiene lock durante read-modify-write y usa reemplazo atómico.
- `sync_publication_log()` obtiene los datos externos antes del lock; después toma lock, vuelve a leer el ledger más reciente, fusiona los datos y reemplaza atómicamente. No escribe desde una copia leída antes de la consulta de red.
- `IgScheduler.save_publication_log()` vuelve a leer el archivo bajo lock y fusiona la caché del scheduler con el contenido actual, preservando filas que otro writer haya añadido y evitando degradar `published` a `scheduled`.
- El helper de fusión preserva publicaciones concurrentes y completa campos vacíos sin borrar valores existentes.

### 10.3 Pruebas

Se añadió `tests/test_ledger_io.py` con:
- ocho procesos concurrentes haciendo upsert al mismo ledger: las ocho filas se conservan;
- fallo simulado de `os.replace`: el archivo anterior permanece íntegro y se limpia el temporal;
- merge de filas que conserva estado `published` y publicaciones concurrentes;
- guardado del scheduler IG que conserva filas nuevas en disco además de su lote local.

Pruebas focales: **79 passed**. Suite completa: **741 passed, 294 warnings, 30.00s**. `py_compile` y `git -c core.whitespace=cr-at-eol diff --check` en archivos de esta intervención: limpios.

### 10.4 Graphify y verificación de fuentes

Graphify actualizado: 6,873 nodos, 17,893 raw edges. Diagnose: 0 unverified nodes, 0 non-object edges, 0 missing/dangling endpoints; 13 self-loops y 322 pares dirigidos colapsados. Siete archivos SQL siguen fuera del grafo por ausencia de `tree_sitter_sql`; no se instaló dependencia.

SHA-256 al cierre, iguales a los del inicio de esta intervención:
- `tenants/universe/metrics/metrics_snapshot_log.csv`: `6e002d566c7709ac33e73491ec9779a3bc27cdb0307860f529fcc98123e808da`
- `tenants/universe/publication_log_week2.csv`: `7fba53f82a407c054db7df5ca96884b1e3efe6a08422f1cf8cf38ff20df5108b`

### 10.5 Límites y riesgo residual

El lock protege la integridad de los archivos frente a escritores cooperantes que usan el nuevo contrato. No impide que un operador/script externo que ignore el lock reescriba los CSV ni coordina automáticamente otros archivos JSON de contexto. Tampoco garantiza exclusión de la acción externa de publicar: dos procesos podrían intentar publicar el mismo slot antes de registrar el resultado; la prevención de doble publicación necesita un lock de job/idempotencia alrededor del flujo de publicación, separado de la integridad del ledger.

No se ejecutaron capturas reales, sincronizaciones contra Meta, backfills ni publicaciones; no se cambiaron timers. Los hashes de ambos ledgers fuente permanecen idénticos. No hubo commit, push ni deploy.

## 11. Avance P0 — crosswalk de Experiment Log e Hypothesis Bank (2027-01-01)

### 11.1 Fuentes y jerarquía observada

Se inspeccionaron tres capas de observaciones:
- `tenants/universe/experiment_log.csv`: 418 filas, ruta que usa `get_experiment_log_path()` y `load_experiment_log()`; es el log activo que consume `sync_observation()`.
- `tenants/universe/data/experiment_log.csv`: 132 filas; fuente histórica/auxiliar no leída por el loader activo.
- `tenants/universe/experiments/experiment_log.csv`: tres observaciones históricas `OBS-UNI-001/002/003`.

Los tres registros de `experiments/experiment_log.csv` también aparecen en `data/experiment_log.csv` con el mismo contenido sustantivo. No aparecen en el log activo y no tienen `meta_id`; representan observaciones editoriales históricas programadas, no publicaciones verificadas. No se deben fusionar con métricas de publicación sin evidencia adicional.

### 11.2 Cruce de observaciones

Artefactos derivados:
- `experiment_log_crosswalk_v1_2027-01-01.csv`: 553 filas de las tres fuentes, con ubicación de fila, IDs, método de cruce, candidatos activos y diferencias de campos.
- `active_experiment_alias_groups_v1_2027-01-01.csv`: 61 grupos duplicados por plataforma + Meta ID normalizado dentro del log activo.
- `experiment_log_crosswalk_v1_summary_2027-01-01.json`: conteos y SHA-256 de fuentes.

Resultados:
- Log activo: 418 IDs de observación únicos; no hay duplicados literales de `observacion_id`.
- Dentro del activo hay 61 grupos con Meta ID normalizado repetido (122 filas). En 55 grupos difieren `interacciones_totales`; en 49 difieren `interacciones_72h`; en 43 difieren `interacciones_24h`. Las categorías de métricas se solapan.
- De las 132 filas en `data/experiment_log.csv`: 26 cruzan con grupos activos ambiguos por alias Facebook; 10 cruzan con un único candidato, pero tienen diferencias de campos; 93 no encuentran candidato activo por identidad normalizada; tres no tienen Meta ID.
- Las tres filas de `experiments/experiment_log.csv` son copias históricas de tres filas de `data/experiment_log.csv`; no cruzan con el activo.

El duplicado activo no se resuelve eligiendo la fila con mayor número de interacciones: el par corto/compuesto puede contener una observación inicial en cero y una captura posterior positiva. Es evidencia de una duplicación de identidad/observación, no permiso para descartar una fila. El `sync_observation()` actual normaliza IDs y selecciona el primer candidato, pero el log activo todavía contiene pares creados antes de esa corrección; la función no consolida retroactivamente esas parejas.

### 11.3 Hypothesis Bank

`tenants/universe/experiments/hypothesis_bank.csv` contiene cinco hipótesis y es la fuente actual leída por `load_hypothesis_bank()`. `hypothesis_bank_v2_proposal_2026-12-16.csv` contiene cuatro filas y es una propuesta, no el banco activo.
- HB-UNI-001 a HB-UNI-004 aparecen en ambas fuentes; los cuatro tienen diferencias de estado entre el banco activo y la propuesta.
- HB-UNI-PLAT-001 aparece solo en el banco activo y no debe perderse por adoptar la propuesta de cuatro filas.
- HB-UNI-001 y HB-UNI-002 enlazan `OBS-UNI-001/002/003`; esas observaciones no están en el log activo.

No se promovió la propuesta v2, no se cambiaron estados ni se reescribieron vínculos.

### 11.4 Próxima decisión requerida

La reconciliación ya permite diseñar una migración por lotes, pero no justifica una fusión automática. Recomendación de secuencia:
1. Resolver 61 grupos alias activos con política explícita de preservación: mantener IDs de observación originales y crear relación de equivalencia auditable; no sumar métricas ni elegir el máximo.
2. Revisar 26 grupos de `data/experiment_log.csv` con candidatos activos múltiples y 10 matches con diferencias; los 93 source-only requieren búsqueda de publicación y no deben importarse como hechos sin evidencia.
3. Decidir si las tres observaciones programadas `OBS-UNI-001/002/003` se anexan una sola vez al log activo; mantener las copias de origen intactas.
4. Resolver el banco de hipótesis por separado: la propuesta v2 no puede reemplazar la fuente activa porque omite HB-UNI-PLAT-001 y cambia estados.

**Estado:** crosswalk de solo lectura completado. No hubo migración, deduplicación, promoción de hipótesis, ni modificación de ninguno de los tres logs o los dos hypothesis banks.

## 12. Dossier individual de los 61 grupos alias del Experiment Log (2027-01-01)

Se preparó un dossier derivado, sin tocar los logs fuente:
- experiment_log_alias_resolution_dossier_v1_2027-01-01.md: fichas individuales con IDs, líneas fuente, valores candidatos de métricas, estados, timestamps, snapshots relacionados y filas del Publication Log.
- experiment_log_alias_resolution_manifest_v1_2027-01-01.csv: manifiesto de propuesta con group_id, identidad normalizada, observaciones originales, líneas fuente, campos en conflicto, valores candidatos, referencias de evidencia, estado y campos de revisión humana vacíos.

Resultados verificados:
- 61 grupos, dos observaciones por grupo; 55 con conflicto en interacciones_totales, 49 en interacciones_72h y 43 en interacciones_24h.
- 366 snapshots relacionados: 334 Captured, 27 No_Data y 5 Pending. Distribución por ventana: E0 122 Captured; E24 108 Captured y 14 No_Data; E72 104 Captured, 13 No_Data y 5 Pending.
- 60 grupos cruzan con 103 filas del Publication Log. EXP-ALIAS-005 (122180221281072582; OBS-84C215F1/OBS-88E850F1) no tiene fila coincidente en el Publication Log actual, aunque sí seis snapshots (E0 Captured en ambas identidades; E24/E72 No_Data). Se marca como evidencia incompleta, no como publicación inexistente.
- Todos los grupos mantienen resolution_status=needs_human_review; no se eligió máximo/mínimo, ID compuesto, estado preferido ni registro más reciente. No se sumaron ni fusionaron métricas.

Validación del manifiesto: 61 IDs de grupo únicos, dos observaciones por grupo, todos los estados en revisión humana y sin reviewer/reviewed_at asignados. git -c core.whitespace=cr-at-eol diff --check sobre ambos artefactos nuevos: limpio.

Graphify se consultó para modules/intelligence/experiment_log.py y modules/intelligence/metrics_snapshot.py; se verificaron conexiones de imports, consumidores y pruebas. Esta fase no cambió código ni estructura, por lo que no requirió reconstruir el mapa.

Fuentes canónicas consultadas en modo lectura: Experiment Log, Metrics Snapshot Log, Publication Log y Hypothesis Bank. No se ejecutó migración, dedupe, backfill, sync con Meta, publicación, ni cambio de hipótesis. Sin commit, push o deploy.

### 12.1 Revisión focal de los 55 conflictos de interacciones_totales

Se compararon los 55 pares con snapshots de su identidad compuesta. En los 55, la observación de ID corto tiene total/E24/E72 en cero. En los 55, el campo E72 de la observación compuesta coincide numéricamente con total_interactions del snapshot E72 relacionado; estados: 49 Captured, dos No_Data y cuatro Pending. El campo E24 compuesto coincide con el snapshot E24 en 45 casos; diez requieren revisión de E24. En 46 pares la diferencia entre created_at de ambas observaciones es <=60 segundos. Hay 95 filas de Publication Log relacionadas con estos 55 grupos.

Se creó experiment_log_total_conflict_review_v1_2027-01-01.csv con clasificación de evidencia, sin decisión de consolidación:
- A, corroboración E24/E72 con snapshots Captured concordantes: 39.
- B, corroboración E72 Captured; E24 requiere revisión: 10.
- C, E72 No_Data: 2.
- D, E72 Pending: 4.

A/B no autorizan a borrar el registro corto ni a reescribir interacciones_totales. Los campos interacciones_totales e interacciones_72h se mantienen diferenciados; no se presume equivalencia semántica. La cola deja decision vacía y todos los grupos en needs_human_review.
