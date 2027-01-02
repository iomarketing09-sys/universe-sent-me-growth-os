# Bitácora de sesión — 2027-01-01

## Universe Sent Me — revisión y publicación de comentarios

- Tenant: `universe` (Facebook).
- Acción autorizada: aprobar y publicar respuestas de los comentarios `122186412729072582_29571501139124948`, `122186608053072582_1207138648444612` y `122186608053072582_2196818321208509`; descartar sin respuesta `122186412729072582_1762731732105692`.
- Estado previo: los cuatro registros estaban sin aprobar y sin `reply_id`; cero respuestas aprobadas pendientes en la cola maestra. Autonomía editorial automática desactivada.
- Respuestas autorizadas: `Con fe pero corriendo.`; `La escoba ya pidió vacaciones.`; `La ofrenda clandestina del Año Nuevo.`
- Siguiente paso: publicar mediante CGO, comprobar `published`/`reply_id` y conciliar `comments_log.csv`.
- Resultado CGO `comments_review --publish`: 3/3 respuestas confirmadas por Meta; gate de track, configuración y token PASS; 0 aprobadas pendientes al terminar. Meta Reply IDs: `122186412729072582_999205163052666`, `122186608053072582_1044463091468414`, `122186608053072582_1073765445755047`.
- Autonomía editorial: EN APRENDIZAJE (1/4); 0 autoaprobaciones. Se mantuvo fuera de publicación el comentario de etiqueta entre usuarios.
- Verificación final: pendiente confirmar en `aprobaciones.json` y `comments_log.csv` los tres `reply_id` y el estado descartado del primer comentario.
- Verificación completada: los tres registros aprobados tienen `published: true` y sus `reply_id` coinciden con Meta; `comments_log.csv` contiene los tres estados `published` con los mismos IDs. El primer comentario conserva `approved: false`, `discarded: true` y no tiene respuesta publicada. Total de aprobadas pendientes: 0.


## Universe Sent Me — corrección preventiva de alias en Intelligence
- Autorización de Fernando: cambios quirúrgicos en `metrics_snapshot.py`, `historical_baseline.py`, `measurement_coverage.py`, `experiment_log.py` y pruebas, preservando cambios locales preexistentes no relacionados.
- Se corrigió el agrupamiento por identidad Facebook + plataforma + ventana; el baseline ahora excluye publicaciones con métricas de score contradictorias y expone conflictos; Coverage excluye solo la métrica/ventana disputada; Experiment Log consolida alias Facebook en una observación y conserva los IDs alternos en `meta_id_aliases`. Instagram permanece sin normalización de alias.
- Pruebas focales: 57 passed.
- Suite completa: resultado pendiente de cierre en el momento de esta anotación.
- Graphify actualizado: 6,841 nodos, 17,792 raw edges. Diagnose: 0 nodos no verificados, 0 endpoints faltantes/colgantes, 13 self-loops y 320 pares dirigidos colapsados. Siete SQL sin analizar por dependencia ausente; no instalada.
- Sin cambios en ledger canónico ni migración/dedupe histórico. Sin commit/push/deploy.
- Cierre de validación: suite completa **732 passed, 294 warnings**; `git -c core.whitespace=cr-at-eol diff --check` focalizado en los ocho archivos de código/pruebas terminó sin errores.

- Incidencia concurrente detectada al cierre: el ledger `tenants/universe/metrics/metrics_snapshot_log.csv` aparece modificado en Git y su mtime es 2027-01-01 13:59:04 -0600; actualmente tiene 1,296 filas. El diff muestra snapshots Pending anteriores pasando a Captured/No_Data y nuevos valores de captura. Esta sesión no ejecutó el ciclo de captura ni dedupe/migración; no se puede atribuir el cambio a este patch. Se preserva el estado encontrado, sin restaurar ni editar el ledger. Investigar el escritor/timer concurrente en una tarea separada antes de cualquier conciliación histórica.

## Universe Sent Me — investigación de escritores del ledger (solo lectura)
- Graphify `callers`/`explain` confirma que `run_capture_cycle()` tiene dos rutas directas: `scripts/run_intelligence_cycle.py` y `modules/social/ig_scheduler.py`; también lo llama `run_all_tenants_cycle()`.
- `growth-os-intelligence.timer` y `growth-os-ig.timer` estaban activos. Últimos triggers observados: 14:05:21 y 14:13:49 CST; ambos servicios terminaron con `Result=success` (14:05:27 y 14:13:58, respectivamente).
- El ledger mantiene mtime 13:59:04.270093285 CST, inode 4866078, 479539 bytes y SHA-256 `6e002d566c7709ac33e73491ec9779a3bc27cdb0307860f529fcc98123e808da`. El mtime antecede a los últimos triggers observados; no prueba cuál ejecución lo escribió.
- `run_ig_scheduler.py` llama `run_all_tenants_cycle()` y después `ig_scheduler.main()`; este último vuelve a invocar `run_capture_cycle()` por tenant salvo `--skip-metrics`. Se identificó una doble ruta de captura dentro del servicio IG que requiere revisión de diseño.
- `journalctl` no devolvió registros dentro del tiempo disponible; no se pudo correlacionar el escritor exacto. No atribuir la escritura a un timer específico.
- No se ejecutó captura, no se tocaron timers, ledger ni datos; no se hizo dedupe/migración ni commit/push/deploy. Próximo paso: recuperar logs y decidir si la doble pasada IG es redundante antes de modificar código.

## Universe Sent Me — atribución confirmada de escritura del ledger
- Se recuperó el journal. `growth-os-ig.service` corrió de 13:58:49 a 13:59:09 CST; el ledger tiene mtime 13:59:04.270 y ctime 13:59:04.331, dentro de esa ejecución.
- El journal registra la pasada previa `_run_all_metrics()` con Universe `scheduled=3`, `captured=2`, `observations=2`, y una segunda pasada post-scheduler con `scheduled=0`, `captured=0`, `observations=0`. El buffering de stdout explica que los `print()` `[metrics]` aparezcan después de los logs del scheduler aunque `_run_all_metrics()` se ejecuta primero.
- Se atribuye la escritura del ledger a `run_capture_cycle()` llamado por `run_all_tenants_cycle()` desde `_run_all_metrics()` en `growth-os-ig.service`. La corrida Intelligence de 14:05:21 terminó con Universe sin capturas y no muestra indicios de haber escrito el ledger.
- Las dos pasadas cumplen roles potencialmente distintos: la primera sincroniza publication log y captura todos los tenants antes del scheduler; la segunda puede capturar E0 tras nuevas publicaciones. En esta corrida el scheduler no publicó nada y la segunda pasada fue no-op. No eliminarla sin condicionar el comportamiento.
- Mejora propuesta para autorización: omitir la segunda captura por tenant cuando `published=0`, conservándola cuando haya publicaciones nuevas. Requiere prueba de regresión y revisión del contrato `run_once()`.
- Sin cambios de código, timers, ledger o configuración; sin captura manual, dedupe/migración ni commit/push/deploy.
- Precisión: `get_pending_snapshots()` incluye `Failed` con `attempts < 3` como reintentables. La segunda pasada puede capturar E0 recién publicado y reintentar fallos de la primera; no debe omitirse solo por `published=0` sin conservar/decidir esa política.


## Coordinación de captura post-publicación IG — 2027-01-01

- Autorización de Fernando: optimizar `modules/social/ig_scheduler.py`, añadir pruebas de regresión y actualizar Graphify; preservar cambios locales preexistentes.
- Cambio acotado en `main()`: la segunda llamada a `run_capture_cycle()` ahora se ejecuta únicamente para los tenants con `published > 0` en el resultado de `IgScheduler.run_once()`. Mantiene la captura E0 inmediata de publicaciones nuevas y evita una segunda pasada vacía para tenants sin publicaciones.
- Política de reintentos: los fallos de captura de la pasada previa no disparan una segunda llamada inmediata; siguen pendientes/reintentables y se procesan en el siguiente ciclo del timer. No se cambió `get_pending_snapshots()`, la política de reintentos ni ningún timer.
- Pruebas nuevas en `tests/test_ig_scheduler_metrics_coordination.py`: sin publicaciones no hay segunda captura; solo se captura el tenant que publicó; `--skip-metrics` sigue suprimiendo la captura. Suite focal: 23 passed. Suite completa: **735 passed, 294 warnings, 41.82s**.
- `python3 -m py_compile` y `git -c core.whitespace=cr-at-eol diff --check -- modules/social/ig_scheduler.py tests/test_ig_scheduler_metrics_coordination.py`: sin errores.
- Graphify actualizado con `graphify update . --no-cluster`: 6,850 nodos, 17,808 raw edges. `graphify diagnose multigraph --json`: 0 unverified nodes, 0 missing/dangling endpoints, 0 non-object edges; 13 self-loops y 320 pares dirigidos colapsados. Siete SQL siguen sin extracción por falta de `tree_sitter_sql`; no se instaló dependencia.
- No se ejecutó el scheduler contra publicaciones reales, no se activaron ni modificaron timers, no se capturó ni editó el ledger, y no se hizo commit/push/deploy.


## Growth Intelligence Integrity — CGO solo lectura y propuesta (2027-01-01)

- Autorización de Fernando: avanzar en orden con la fase Growth Intelligence Integrity; autorización de investigación y preparación de propuestas, sin asumir autorización para dedupe/migración histórica o decisiones editoriales irreversibles.
- Se releyeron skill CGO 1.4.2, handoff de métricas, Decision Ledger y bitácora existente. Se utilizó Graphify para explicar `run_capture_cycle()` y `build_growth_memory_snapshot()` y localizar entrypoints, consumidores y pruebas.
- Snapshot ledger: 1,296 filas; 201 grupos alias Facebook por plataforma/identidad/ventana (402 filas). Estados: 183 Captured/Captured, 13 No_Data/No_Data, 5 mixtos. Conflictos: total_interactions 140; reactions 134; comments 97; shares 85. No se ejecutó dedupe real.
- Publication log: 43 IDs de publicación tienen más de una fila por ID normalizado: 41 combinaciones scheduled/published y dos published/published. Hay dos fechas/horas discrepantes entre registros del mismo ID. 66 de 67 candidatos tienen cruce por sufijo; `122180221281072582` no coincide con publicación actual. Los IDs y las filas originales se preservan.
- La validación del snapshot ledger devuelve FAIL y 44 IDs literales incompletos, pero la lógica actual no respeta la tríada E0/E24/E72: cuenta cualquier tres ventanas como completa. Reagrupación independiente por plataforma + identidad normalizada: 73 grupos con al menos una ventana E0/E24/E72 faltante. El validador debe corregirse para distinguir ventanas ad hoc, futuras, No_Data y conflictos.
- Coverage: 140 conflictos de total_interactions en Facebook. En la memoria compuesta: 467 publicaciones reconocidas; 238 con contexto completo (50.96%), 139 parciales, 90 sin contexto; identidad asset+personaje 297 (63.60%); contexto editorial 371 (79.44%). Instagram aparece con 52 publicaciones pero solo seis assets y sin personaje/meme_text/caption en los contextos consultados.
- Riesgo arquitectónico: snapshots se actualizan mediante read-modify-write sin lock compartido (`upsert_snapshot`), y `record_scheduled_publication` reescribe publication_log directamente, mientras el sync de Meta usa archivo temporal + os.replace. No hay evidencia material aquí de pérdida por concurrencia; propuesta para una fase de corrección: lock por tenant y escritor atómico, con tests de concurrencia/interrupción en tmp_path.
- Experiment Log operativo: 418 filas, 416 Facebook, una Instagram, una TikTok; 417 sin hypothesis_id. OBS-UNI-001/002/003 se encuentran en los logs históricos pero no en el operational log. No copiar/migrar automáticamente. Hypothesis review HB-UNI-PLAT-001: una observación TikTok Grupo A (740 views, 36 likes, cero shares al snapshot 7d; 4.86% de (likes+shares)/views); sin Grupo B/min_n, incorporada post-publicación (`pre_registered=false`). No declarar ganador.
- Memoria histórica: 55 registros y perfil de conocimiento VERIFIED con 90 fuentes canónicas declaradas; 81 CANON, 6 PENDIENTE, 3 UNKNOWN. Permisos: leer metadatos automáticamente, refrescar proyecciones requiere aprobación, escritura en repo canónico/promoción de pendientes prohibida. Histórico v1 de plataformas es descriptivo y separa métricas de distintas ventanas.
- Se creó informe derivado `tenants/universe/reports/asset_publication_reconciliation_2026/CGO_GROWTH_INTELLIGENCE_INTEGRITY_2027-01-01.md` con hallazgos, trazabilidad, recomendaciones P0/P1/P2 y cambios expresamente no ejecutados.
- Recomendación de ejecución siguiente: P0, crear conciliación v2 revisable de 201 pares, investigar ID sin cruce y dos discrepancias temporales, corregir validador de tríada E0/E24/E72 y diseñar escritura atómica/lock; P1 conciliar fuentes históricas del Experiment Log y cerrar contexto IG; P2 continuar pilotos prospectivos TikTok y YouTube, sin activar hasta autorización específica.
- No se modificaron archivos fuente de snapshots/publications/experiments, hypothesis bank, Biblia ni perfil canónico. No se cambiaron timers/configuración, no se publicaron piezas ni se activaron experimentos. No commit/push/deploy.

## Continuación P0 — conciliación v2 y validador E0/E24/E72
- Autorización de Fernando: continuar el plan P0 de Growth Intelligence Integrity en el orden propuesto, preservando fuentes canónicas y cambios locales ajenos.
- Se creó `snapshot_alias_reconciliation_v2_2027-01-01.csv` (201 grupos) y su resumen JSON. 140 conflictos cuantitativos, cinco conflictos de estado, 56 pares sin discrepancia en métricas principales pero con tiempos de captura distintos; 198 grupos cruzan con publication log y tres no tienen cruce directo.
- Se aislaron dos discrepancias temporales de publication log: `122185545513072582` (23-dic 11:00/11:01) y `122186002347072582` (26-dic 11:00/11:01). Sin corrección automática.
- `validate_snapshot_ledger()` ahora valida E0/E24/E72 por plataforma + identidad normalizada y reporta por separado missing, pending_future, No_Data, Failed, metric_conflict y ad_hoc_only. Corte: 382 grupos, 309 completos, 73 incompletos, 35 con No_Data, 61 con conflicto cuantitativo, 12 solo ad hoc; categorías solapables.
- Pruebas focales 28 passed; suite completa 737 passed, 294 warnings. py_compile y diff-check focalizados limpios.
- Graphify actualizado: 6,853 nodos, 17,818 raw edges; diagnose 0 nodos no verificados, 0 endpoints faltantes/colgantes, 13 self-loops y 320 pares dirigidos colapsados. Siete SQL no extraídos por dependencia ausente; no instalada.
- Revisión de escritores: `save_snapshot_log()` ya es atómico (temp + fsync + os.replace), pero el read-modify-write carece de lock común; `record_scheduled_publication()` aún escribe directamente al CSV. No se aplicó patch parcial: el lock debe cubrir de forma coordinada todos los writers/callers, incluidas rutas auxiliares. Timers intactos.
- Fuentes de snapshots y publicaciones sin cambios; sin dedupe/migración, publicación, commit, push o deploy.

## Continuación P0 — bloqueo común y escritura atómica (2027-01-01)
- Se añadió `modules/intelligence/ledger_io.py`: `exclusive_file_lock()` con `flock` interproceso por archivo y `atomic_write_csv()` con temporal, flush/fsync, preservación de modo, os.replace y fsync de directorio.
- Metrics Snapshot Log: `upsert_snapshot()` ahora bloquea la transacción completa read-modify-write; `save_snapshot_log()` bloquea el reemplazo; normalize/backfill/dedupe mantienen lock durante su operación completa. `capture_metrics.py` y `backfill_lifetime.py` migraron de bulk read/replace a upserts por snapshot para no sobrescribir capturas concurrentes.
- Publication Log: `record_scheduled_publication()` bloquea lectura/modificación/escritura y usa atomic replace; `sync_publication_log()` toma lock después de consultar Meta, vuelve a leer la última versión y fusiona; `IgScheduler.save_publication_log()` vuelve a leer bajo lock y fusiona su caché con el estado actual, preservando publicaciones concurrentes y evitando downgrade de published a scheduled.
- Pruebas añadidas en `tests/test_ledger_io.py`: 8 procesos concurrentes conservan las 8 filas; fallo de replace conserva el archivo previo; merges conservan estado published y filas concurrentes; scheduler IG conserva filas que aparecieron en disco después de cargar su caché.
- Pruebas focales: 79 passed. Suite completa: **741 passed, 294 warnings, 30.00s**. py_compile y diff-check focalizados limpios.
- Graphify actualizado: 6,873 nodos y 17,893 raw edges; diagnose 0 nodos no verificados, 0 endpoints faltantes/colgantes, 0 non-object edges, 13 self-loops y 322 pares dirigidos colapsados. Siete SQL no extraídos por dependencia ausente; no instalada.
- SHA-256 de `metrics/metrics_snapshot_log.csv` y `publication_log_week2.csv` idénticos a los valores previos a esta intervención. No se ejecutaron capturas, sincronizaciones reales, backfills ni publicaciones; timers intactos.
- Límite residual: el lock protege writers cooperantes, no procesos externos que ignoren el contrato; tampoco evita por sí solo doble publicación del mismo slot antes de persistir el resultado. Eso requiere idempotencia/lock de job en el flujo de publicación, fuera de esta intervención.
- No commit, push ni deploy.

## Continuación P0 — crosswalk de Experiment Log e Hypothesis Bank (2027-01-01)
- Se identificaron tres capas: activo `experiment_log.csv` (418 filas), `data/experiment_log.csv` (132) y `experiments/experiment_log.csv` (3). El loader activo usa el primero.
- Se generó `experiment_log_crosswalk_v1_2027-01-01.csv` (553 filas), `active_experiment_alias_groups_v1_2027-01-01.csv` (61 grupos) y `experiment_log_crosswalk_v1_summary_2027-01-01.json`.
- Log activo: 418 observacion_id únicos; 61 grupos Meta ID normalizado repetido (122 filas). Conflictos entre pares: interacciones_totales 55 grupos, interacciones_72h 49, interacciones_24h 43. No elegir automáticamente el mayor valor ni borrar filas.
- Capa data: 26 filas con candidatos activos ambiguos por alias Facebook, 10 matches únicos con diferencias de campos, 93 source-only sin match y 3 sin Meta ID.
- Las tres observaciones `OBS-UNI-001/002/003` del archivo histórico `experiments/experiment_log.csv` también existen en `data/experiment_log.csv`; son observaciones programadas sin Meta ID y no aparecen en el log activo.
- Hypothesis Bank activo: cinco hipótesis, incluida HB-UNI-PLAT-001. Propuesta v2: cuatro; cambia estado de HB-UNI-001 a HB-UNI-004 y omite HB-UNI-PLAT-001. No promover la propuesta ni modificar estados/vínculos.
- La conciliación es read-only. No se migró, deduplicó, promovió ni modificó ninguna fuente. Próximo paso requiere política aprobada para 61 grupos alias y revisión de matches ambiguos/diferencias; después decidir si anexar las tres observaciones históricas programadas.


## Continuación — propuesta de conciliación del Experiment Log (2027-01-01)

- Se releyeron skill CGO 1.4.2, HANDOFF de Universe, Decision Ledger, informe de integridad y código de `experiment_log.py`.
- Graphify consultado para `sync_observation()` y `consolidate_legacy_experiment_log()`; el mapa confirma ambos símbolos en `modules/intelligence/experiment_log.py`.
- Prueba aislada en `/tmp`: dos filas Facebook con alias corto/compuesto causaron que la implementación actual actualizara la primera coincidencia (`OBS-A`) sin detectar la segunda (`OBS-B`). No se tocó el log canónico.
- Simulación `consolidate_legacy_experiment_log(..., dry_run=True)` en copias temporales detectó OBS-UNI-001/002/003 como tres filas importables; el log activo temporal permaneció en 418 filas. No se escribió en archivos canónicos.
- Crosswalk: 61 grupos activos ambiguos; `data/experiment_log.csv` clasifica 26 filas con alias ambiguo, 10 con candidato único y diferencias, 93 sin match y 3 sin Meta ID.
- Banco activo: 5 hipótesis; propuesta v2: 4. HB-UNI-001..004 difieren en estado; HB-UNI-PLAT-001 solo está en el activo. No se cambió ningún estado ni vínculo.
- Se creó `tenants/universe/reports/asset_publication_reconciliation_2026/experiment_log_reconciliation_proposal_v1_2027-01-01.md` con política fail-closed, tratamiento de crosswalk, evaluación de OBS históricos, comparación de bancos y plan de pruebas.
- No se modificó código ni ledgers canónicos; no se ejecutó migración, backfill, publicación, commit, push o deploy.


## Guard preventivo de sync_observation (2027-01-01)

- Antes de editar se revisó `git diff` y se identificaron cambios preexistentes en `modules/intelligence/experiment_log.py`, `tests/test_experiment_log_sync.py` y otros archivos. Se preservaron las modificaciones ajenas y se limitó el patch a la búsqueda de candidatos en `sync_observation()` y nuevas pruebas al final del test file.
- `sync_observation()` ahora reúne todos los candidatos por plataforma + identidad normalizada, incluyendo IDs guardados en `meta_id_aliases`. Si hay más de uno, lanza `AmbiguousObservationError` con IDs candidatos y no escribe el ledger ni enlaza hipótesis. Cero/uno conserva el comportamiento previo.
- El caller de `run_capture_cycle()` ya captura la excepción y registra `observations_error`; no se requirió modificar `metrics_snapshot.py`.
- Pruebas focales `tests/test_experiment_log_sync.py`: 19 passed. Suite completa: 744 passed, 294 warnings, 35.29s. `py_compile`: limpio.
- Graphify update: 6,881 nodos, 17,915 raw edges. Diagnose: 0 unverified nodes, 0 non-object edges, 0 missing/dangling endpoints; 13 self-loops; 322 directed same-endpoint collapsed. 7 SQL no extraídos por dependencia opcional ausente; no se instaló.
- No se ejecutó sync real ni se alteraron ledgers/bancos canónicos. El patch no reconcilia retrospectivamente los 61 grupos existentes. Sin commit, push o deploy.

## Dossier individual de conciliación — 61 grupos Experiment Log (2027-01-01)

- Autorización de Fernando: preparar la resolución individual de los 61 grupos, priorizando conflictos de métricas, con evidencia y trazabilidad; no elegir ni fusionar métricas sin revisión.
- Se releyeron skill CGO 1.4.2, HANDOFF_2026-12-31_UNIVERSE_METRICS_WRITERS.md, Decision Ledger, informe de integridad y propuesta v1. Graphify se consultó para modules/intelligence/experiment_log.py y modules/intelligence/metrics_snapshot.py; se contrastaron dependencias y consumidores con el código disponible.
- Se creó experiment_log_alias_resolution_dossier_v1_2027-01-01.md con fichas de los 61 grupos y experiment_log_alias_resolution_manifest_v1_2027-01-01.csv con dos observaciones fuente por grupo, campos conflictivos, valores candidatos, evidencia enlazada y resolución needs_human_review.
- Recuento: 55 grupos con conflicto en interacciones_totales, 49 en interacciones_72h, 43 en interacciones_24h.
- Se enlazaron 366 snapshots: 334 Captured, 27 No_Data y 5 Pending. Ventanas: E0 122 Captured; E24 108 Captured y 14 No_Data; E72 104 Captured, 13 No_Data y 5 Pending.
- 60 grupos cruzan con 103 filas del Publication Log. EXP-ALIAS-005 (122180221281072582, OBS-84C215F1/OBS-88E850F1) no tiene fila coincidente en el Publication Log actual; conserva seis snapshots (E0 Captured y E24/E72 No_Data en ambas identidades). Se dejó como evidencia incompleta, sin inferir publicación inexistente.
- Se validó que el manifiesto contiene 61 group_id únicos, dos observaciones por grupo, todos en revisión humana y campos reviewer/reviewed_at vacíos. Diff-check de artefactos nuevos limpio.
- No se eligió ningún valor, no se consolidaron ni borraron observaciones, no se modificaron ledgers ni Hypothesis Bank. No migración, dedupe, backfill, sync con Meta, publicación, commit, push ni deploy.

## Revisión de evidencia de 55 conflictos en interacciones_totales (2027-01-01)

- Se compararon los 55 pares contra snapshots E24/E72 de la identidad compuesta. En todos, la observación de ID corto tiene total/E24/E72 en cero.
- En los 55, el campo E72 de la observación compuesta coincide numéricamente con total_interactions del snapshot E72 relacionado: 49 Captured, dos No_Data y cuatro Pending.
- E24 compuesto coincide con snapshot E24 en 45 casos; diez requieren revisión. En 46 pares, la diferencia entre created_at de ambas filas es <=60 segundos. Los 55 grupos cruzan con 95 filas del Publication Log.
- Se generó experiment_log_total_conflict_review_v1_2027-01-01.csv, con valores y estado de snapshots, coincidencias, diferencia temporal, evidencia y decisión vacía.
- Clasificación de evidencia: A (E24/E72 Captured concordantes) 39; B (E72 Captured concordante, E24 por revisar) 10; C (E72 No_Data) 2; D (E72 Pending) 4.
- La clasificación no autoriza borrar ni fusionar observaciones. interacciones_totales se mantiene separado de E72; no se asumió equivalencia semántica. Todos los casos siguen en needs_human_review.
- Sin cambios en fuentes canónicas, migración, dedupe, backfill, sync, publicación, commit, push o deploy.


## Seguimiento de 61 grupos de alias — revisión E24/E72 y grupos sin conflicto (2027-01-01)

- Revisados los diez grupos donde `interacciones_24h` de la observación compuesta no coincide con el snapshot E24 `Captured`; E72 sí coincide en los diez. Se documentó la discrepancia sin copiar valores ni resolver observaciones.
- Revisados seis grupos con E72 `No_Data` (2) o `Pending` (4); los ceros de esos estados no se consideran métricas válidas.
- Revisados los seis grupos restantes sin conflicto en `interacciones_totales`: cuatro con E24/E72 No_Data, uno con capturas en cero y uno con E72 mixto No_Data/Pending. Ninguno se resolvió.
- Artefacto: `tenants/universe/reports/asset_publication_reconciliation_2026/experiment_log_followup_review_v1_2027-01-01.md`. Fuentes canónicas preservadas; sin dedupe, backfill, sync Meta, publicación, commit, push o deploy.


## Investigación de la brecha E24 → Experiment Log (2027-01-01)

- Graphify `callers`/`explain` confirmó `run_capture_cycle()` como caller de `sync_observation()` y sus relaciones con pruebas.
- Código: `sync_observation()` solo se invoca dentro del bucle de snapshots pendientes; `get_pending_snapshots()` excluye una ventana completa cuando cualquier alias está Captured/No_Data. No existe reconciliación posterior de snapshots terminales ya presentes.
- Los diez casos E24 muestran snapshots compuestos Captured con valores distintos de cero y observaciones compuestas E24=0; E72 sí coincide. La secuencia temporal es compatible con falta de re-sincronización, pero no prueba qué proceso capturó cada fila.
- Historia Git: `sync_observation()` y su llamada desde `run_capture_cycle()` ya estaban en `b0b36ad` (2026-11-05), antes de las capturas E24; por ello la fecha de introducción no explica por sí sola la brecha.
- Diagnóstico: brecha estructural confirmada de reconciliación; causa operativa histórica específica no demostrada. Recomendado preparar dry-run que compare snapshots terminales contra observaciones antes de proponer reparación.
- Sin cambios en código, pruebas, datos canónicos ni configuración; sin captura/sync Meta, commit, push o deploy.


## Reconciliador dry-run de snapshots ↔ Experiment Log (2027-01-01)

- Se releyeron skill CGO 1.4.2, HANDOFF_2026-12-31_UNIVERSE_METRICS_WRITERS.md, modules/intelligence/README.md y docs/DECISION_LEDGER.md. Graphify se consultó para get_pending_snapshots, sync_observation, upsert_snapshot, save_experiment_log y run_capture_cycle; se contrastó con implementaciones y pruebas.
- Se creó reconcile_snapshot_observations_dry_run.py en modo estrictamente read-only. Compara E0/E24/E72 por plataforma + identidad normalizada (alias corto/compuesto solo Facebook), conservando snapshot IDs, alias, observation IDs, estados y timestamps. E0 se clasifica solo por presencia; E24/E72 comparan únicamente Captured con su campo de ventana correspondiente. No_Data/Pending/Failed no se convierten en cero.
- Dry-run: 1,296 snapshots y 418 observaciones leídas; 1,008 grupos estándar: 382 match, 2 metric_mismatch, 183 ambiguous_observations, 155 missing_observation, 54 no_data, 16 pending y 216 presence_only. No hubo grupos Failed.
- Dos discrepancias únicas E24: Facebook 122180408325072582 (snapshot 51 vs OBS-7EEC0D72=0) y 122180435619072582 (snapshot 24 vs OBS-14359750=0). Los snapshots son anteriores al updated_at de las observaciones. No se determinó causa operativa ni se repararon.
- Los 183 grupos ambiguos incluyen identidades con más de una observación candidata, repetidas por ventana. No se comparan ni resuelven; esto explica que solo dos de los diez casos E24 del seguimiento previo sean comparables con observación única en esta pasada.
- Artefactos: snapshot_observation_dry_run_v1_2027-01-01.csv, snapshot_observation_dry_run_v1_2027-01-01_summary.json, snapshot_observation_dry_run_v1_2027-01-01.md y el constructor reconcile_snapshot_observations_dry_run.py. Pruebas nuevas: 3 passed; py_compile limpio.
- Graphify actualizado: 6,895 nodos, 17,954 raw edges. Diagnose: 0 unverified nodes, 0 missing/dangling endpoints, 0 non-object edges; 13 self-loops, 322 directed same-endpoint collapsed. Siete SQL sin extraer por dependencia opcional ausente; no instalada.
- SHA-256 sin cambios: metrics_snapshot_log.csv 6e002d566c7709ac33e73491ec9779a3bc27cdb0307860f529fcc98123e808da; experiment_log.csv 30e415b3a1997788843d55fff07e8fed4d7f270270f495045ab581fb9bb0d232.
- No se ejecutó sync, backfill, dedupe, migración ni reparación. No se modificaron ledgers canónicos, timers, configuración ni datos de publicación. Sin commit, push o deploy.
- Siguiente gate: diseñar la reparación idempotente/auditable de los dos mismatches únicos y la política para las 183 identidades ambiguas. Requiere decisión de Fernando sobre el mecanismo (capa append-only de reconciliación vs actualización directa del Experiment Log) antes de tocar fuentes canónicas.


## Comparación técnica de estrategias de reparación (2027-01-01)

- Fernando pidió comparar capa append-only vs actualización directa sin modificar ledgers canónicos. Se consultó Graphify para callers de save_experiment_log/load_experiment_log y explain sync_observation; se contrastó con código.
- Informe creado: tenants/universe/reports/asset_publication_reconciliation_2026/repair_strategy_comparison_v1_2027-01-01.md.
- A (append-only): máxima preservación y reversibilidad; permite dejar 183 grupos ambiguos sin resolver, pero requiere esquema de eventos, IDs idempotentes, lock y política explícita para no afectar consumidores hasta aprobación.
- B (actualización directa): los consumidores existentes verían la corrección, pero modifica el ledger canónico y eleva riesgo de pérdida concurrente/contaminación. save_experiment_log() se observó reescribiendo CSV directamente; antes de B se necesita lock + reread + escritura atómica para todos sus callers. sync_observation() aplica max() en E24/E72, por lo que una reparación también debe distinguirse de la sincronización normal para evitar regresión o bloqueo incorrecto.
- Recomendación: A como primera capa aislada; no convertirla en overlay automático. Casos aprobados podrían materializarse individualmente mediante B con compare-and-swap, auditoría before/after y validación de hashes.
- Aplicación actual: dos mismatches únicos E24 requieren revisión individual; 183 ambiguos no son aptos para actualización directa; 155 sin observación no autorizan creación automática; No_Data/Pending no se convierten en cero.
- No se implementó ninguna estrategia, no se modificaron ledgers ni consumidores, no se ejecutaron reparaciones/backfills/syncs, sin commit/push/deploy. Graphify no se reconstruyó porque no hubo cambios de código estructural.


## Capa append-only de reconciliación — 2027-01-01

**Autorización:** Fernando autorizó implementar la alternativa A de forma aislada, sin alterar ledgers canónicos ni conectar consumidores.

### Implementación
- Nuevo módulo: `modules/intelligence/reconciliation_ledger.py`.
- Nuevo contrato: `tenants/universe/reports/asset_publication_reconciliation_2026/append_only_ledger_contract_v1_2027-01-01.md`.
- Nuevas pruebas: `tests/test_reconciliation_ledger.py`.
- Ruta futura por tenant: `tenants/<tenant>/reconciliation/snapshot_observation_events.jsonl`; no se creó archivo de datos real ni se insertaron hallazgos del dry-run.
- Eventos separados: `finding`, `decision`, `application`; estados validados. Los hallazgos nacen `unreviewed`; una aplicación solo puede registrarse con estado explícito `applied`.
- Idempotencia por hash determinístico del contenido estable; lock interproceso compartido, append `O_APPEND`, flush/fsync. Ledger corrupto falla cerrado.
- No se importó el módulo desde lectores/escritores canónicos, no se activó overlay y no se materializaron discrepancias reales.

### Verificación
- Pruebas focales: **7 passed**.
- Suite completa: **754 passed, 294 warnings, 32.31s**.
- `py_compile`: limpio.
- Diff-check focal de los tres archivos nuevos: limpio.
- Graphify actualizado: **6,919 nodos, 18,034 raw edges**.
- `graphify diagnose multigraph --json`: 0 unverified nodes, 0 non-object edges, 0 missing endpoints, 0 dangling endpoints; 13 self-loops y 322 pares dirigidos colapsados.
- Siete SQL siguen sin extracción por falta de `tree_sitter_sql`; no se instaló dependencia.
- Diff-check global continúa reportando trailing whitespace en archivos ajenos/preexistentes (bitácoras antiguas, skill/references y comments_log.csv); no se tocaron.

### Integridad de fuentes
Hashes observados al cierre:
- `experiment_log.csv`: `c8613e82e6e4bcb256749b8647ec8ca0929dc5999d20e862fc1b8d3e3850a92f`.
- `metrics_snapshot_log.csv`: `6e002d566c7709ac33e73491ec9779a3bc27cdb0307860f529fcc98123e808da`.
- `hypothesis_bank.csv`: `d8ab2b2fb25938a33a21e0ed0fac80fe26d05b33cc866fef83a75ce5a8e379d7`.
- `publication_log_week2.csv`: `7fba53f82a407c054db7df5ca96884b1e3efe6a08422f1cf8cf38ff20df5108b`.

Los tres últimos coinciden con el checkpoint previo. El hash actual de `experiment_log.csv` difiere del checkpoint anterior registrado en esta bitácora de conversación; esta ejecución no escribió ese archivo y no se investigó la diferencia. Se deja explícita, sin atribuir causa.

Sin backfill, reconciliación de hallazgos, reparación, sync, publicación, commit, push ni deploy.


## Carga inicial de hallazgos en la capa append-only — 2027-01-01

- Fernando autorizó incorporar los hallazgos del reconciliador dry-run a la capa append-only, manteniendo fuentes canónicas intactas y sin activar overlay.
- Antes de cargar, se reejecutó `reconcile_snapshot_observations_dry_run.py` con salida temporal. El CSV nuevo fue byte a byte idéntico al artefacto existente: 1,008 grupos y los mismos conteos. Así se verificó que el artefacto corresponde a las fuentes actuales.
- Se incorporaron **1,008 eventos finding** a `tenants/universe/reconciliation/snapshot_observation_events.jsonl`, uno por plataforma + identidad normalizada + ventana. Cada evento conserva IDs de snapshots/publicación/observación, estados, valores, timestamps, motivo y hashes SHA-256 de CSV de reconciliación, snapshots, Experiment Log y summary.
- Distribución: 382 match; 2 mismatch; 183 ambiguous; 155 missing_observation; 54 no_data; 16 pending; 216 presence_only.
- Validación de lectura: 1,008 eventos; 1,008 event_id únicos; 1,008 reconciliation_id únicos; todos `decision_status=unreviewed`; cero eventos `decision` y cero `application`. Ledger SHA-256: `55a01cd8a4a61d7c23d46e2d2824f724765fc53e17433fdb2f62ec95974c8f3a`.
- Hashes de fuentes canónicas al cierre: experiment_log.csv `c8613e82e6e4bcb256749b8647ec8ca0929dc5999d20e862fc1b8d3e3850a92f`; metrics_snapshot_log.csv `6e002d566c7709ac33e73491ec9779a3bc27cdb0307860f529fcc98123e808da`; hypothesis_bank.csv `d8ab2b2fb25938a33a21e0ed0fac80fe26d05b33cc866fef83a75ce5a8e379d7`; publication_log_week2.csv `7fba53f82a407c054db7df5ca96884b1e3efe6a08422f1cf8cf38ff20df5108b`. Coinciden con los hashes inmediatamente anteriores a la carga; no se escribieron.
- El hash actual de `experiment_log.csv` sigue siendo distinto del checkpoint antiguo `30e415...` anotado en la sesión previa. El archivo está untracked (no existe en HEAD); el dry-run fresco sí reproduce exactamente el CSV de conciliación. Se conserva la discrepancia histórica como nota, sin inferir causa.
- No hubo decisión ni reparación de los dos mismatches; los 183 grupos ambiguos continúan en revisión. No se modificaron consumidores, ledgers canónicos, hypothesis bank ni publication log. No commit/push/deploy. Graphify no se actualizó porque esta fase solo añadió datos a JSONL y documentación, sin cambio de código.


## Cierre de revisión de reconciliación y reparación E24 (2027-01-01)

- Con autorización expresa de Fernando se repararon dos observaciones E24: OBS-7EEC0D72 de 0 a 51 (snapshot SNAP-748B9742) y OBS-14359750 de 0 a 24 (snapshot SNAP-8C2F2AE6). En ambos casos el snapshot era Captured, la identidad Meta coincidía y el valor E72 se preservó (57 y 30).
- La escritura usó lock interproceso, compare-and-swap con hash de origen, backup y atomic replace. Backup: `tenants/universe/experiment_log.pre_e24_repair_20270101T222320Z.csv`. Hash Experiment Log antes `c8613e82e6e4bcb256749b8647ec8ca0929dc5999d20e862fc1b8d3e3850a92f`; después `0f787eb4b0f628158478534dc7a22595b5baae07de15b64a9c9cc3a380d60217`. Relectura posterior PASS.
- Dry-run posterior: 1,296 snapshots, 418 observaciones, 1,008 grupos; 384 match, 0 mismatch, 183 ambiguous, 155 missing_observation, 54 no_data, 16 pending y 216 presence_only.
- Se añadieron decisiones para los 1,008 findings existentes en el ledger append-only. Resultado: 600 approved (382 coincidencias originales, 2 mismatches reparados y 216 presence_only clasificados) y 408 deferred (183 ambiguous, 155 missing_observation, 54 no_data y 16 pending). Dos eventos application documentan únicamente las dos reparaciones E24.
- Los 183 ambiguos son 61 identidades Facebook con dos observaciones y tres ventanas; 60 identidades cruzan con 103 filas del Publication Log y una no tiene cruce. No se fusionaron ni borraron observaciones.
- Los 155 missing corresponden a 76 identidades; 58 cruzan con una fila del Publication Log. No se crearon observaciones retrospectivas.
- Ledger append-only: 2,018 eventos (1,008 finding, 1,008 decision, 2 application), SHA-256 `791de720de2ce5e8e0c4d10eaf018a436d9711bcd84f69b90bac25bf7f0e548e`.
- Pruebas focales: 29 passed. Diff-check focal limpio. No dedupe, backfill, sync Meta, overlay, conexión a consumidores, cambios de Publication Log/Hypothesis Bank, commit, push ni deploy.
- Informe de cierre: `tenants/universe/reports/asset_publication_reconciliation_2026/closure_review_2027-01-01.md`.
- Los 408 casos deferred no se consideran reparados: requieren evidencia adicional o revisión individual. La capa append-only continúa aislada.


## Inventario inicial del backlog Growth OS — 2027-01-01

- Fernando autorizó avanzar con el trabajo que no requiere aprobación adicional, incluyendo uso sistemático de Graphify.
- Se incorporó a `skills/growth-cgo/references/governance.md` la política de cambios, commits incrementales y push rutinario; `skills/growth-cgo/SKILL.md` enlaza la referencia. Los dos hunks propios se separaron de cambios preexistentes mediante staging selectivo. Commit `282f9ab` (`docs(cgo): define incremental commit governance`) empujado a `origin/feat/social-stories-scheduler`; HEAD y upstream verificados idénticos.
- Inventario Git observado: 130 rutas modificadas, 714 no rastreadas y 12 eliminadas. Hay cambios mezclados y artefactos de varios tenants; no se limpió, restauró ni añadió en bloque ningún archivo.
- Documento de Social de noviembre está desactualizado: Fases 2–5 no son todas pendientes ni están cerradas. El código muestra estado/idempotencia IG, Stories de imagen, carruseles/álbumes, TikTok Inbox y dead-letter; quedan brechas de estado unificado FB/IG, cobertura de formatos, R2/S3 y observabilidad integral.
- Pruebas focales Social ejecutadas: 63 passed en 2.85s. No se hicieron publicaciones reales ni pruebas de red.
- Graphify 0.9.138: diagnóstico 6,919 nodos, 18,034 raw edges, 0 unverified nodes, 0 missing/dangling endpoints, 0 non-object edges; 13 self-loops y 322 pares dirigidos colapsados. Se consultaron callers de publicación; `run_once` requiere desambiguación por dos definiciones.
- Informe inicial: `reports/GROWTH_OS_BACKLOG_INVENTORY_2027-01-01.md`. Es diagnóstico preliminar, no auditoría exhaustiva ni permiso para alterar datos o decisiones.
- Próximo paso: inventariar rutas por procedencia/unidad, revisar por separado las 12 eliminaciones y clasificar cambios mezclados antes de decidir qué puede cerrarse.


### Profundización de riesgos Social — 2027-01-01

- `PublishJobStore` usa escritura temporal y replace atómico, pero no lock interproceso en read-modify-write y ante JSON corrupto/formato inválido `_load()` devuelve estado vacío. Riesgo: pérdida/ocultamiento de estado y reintento de un job existente.
- Instagram persiste `published` después de la llamada externa; un crash entre aceptación remota y escritura local puede dejar un job sin publication_id. Facebook `publish_meta_import_slots()` también registra después del POST y se apoya en Publication Log para saltar slots. No se encontró reserva durable previa al POST ni reconciliación de respuesta perdida.
- `PublishJobStore` solo gobierna scheduler IG; no hay estado común FB/IG por slot. Se registra como unidad técnica prioritaria, sin patch todavía porque requiere contrato de idempotencia/recovery, inventario de writers y pruebas de crash para ambos publishers.
- `docs/PENDIENTES_GROWTH_20261012.md` es snapshot histórico declarado, no backlog vigente. `docs/PENDIENTES_SOCIAL_2026-11-02.md` sí necesita reconciliación con implementación.
- No se modificaron código, datos, timers ni publicaciones en esta profundización.


### Validación global de la suite — 2027-01-01

- Se ejecutó `python3 -m pytest -q` sobre el workspace actual: **754 passed, 294 warnings, 32.48s**.
- Los warnings son deprecaciones de adaptadores/conversores de fecha SQLite en `core/growthos-core/growthos/storage/database.py` bajo Python 3.12+. No se modificó ese módulo.
- La suite completa pasa en el estado actual del workspace; no implica validación de publicaciones o integraciones reales ni atribuye todos los cambios locales a esta sesión.


### Revisión de eliminaciones y reorganización de Universe — 2027-01-01

- Se inspeccionaron las 12 rutas eliminadas de `tenants/universe/` frente a posibles reemplazos en `data/` y `tools/`. `config.json` tiene copia idéntica en `data/config.json`; ocho utilidades tienen copias idénticas bajo `tools/`; `harvest_comments.py` y `reconcile_contexts.py` tienen ajustes de raíz/ruta; `assets_meme_text.csv` fue ampliado y contiene diferencias de transcripción en `data/assets_meme_text.csv`.
- La evidencia sugiere una reorganización de rutas, pero no se hizo `git mv`, restore ni staging de esos cambios. Siguiente paso: buscar referencias activas a las rutas antiguas en Python, shell, systemd, cron y documentación; verificar callers y pruebas con Graphify antes de declarar la migración cerrada.


### Corrección de resolución del índice de memes — 2027-01-01

- La búsqueda de referencias confirmó que `scripts/import_meme_context.py::_asset_text_index()` aún leía solo `tenants/<tenant>/assets_meme_text.csv`, mientras la ruta canónica ya es `data/assets_meme_text.csv`.
- Se corrigió para preferir `data/` y conservar fallback legacy. Se añadieron pruebas para ambas rutas. `tests/test_import_meme_context.py`: **5 passed**; `py_compile` y diff-check focal limpio.
- Graphify actualizado: 6,922 nodos, 18,041 raw edges. Diagnose: 0 unverified, 0 missing/dangling endpoints, 0 non-object edges; 13 self-loops, 322 pares dirigidos colapsados. Siete SQL no extraídos por falta de `tree_sitter_sql`; no se instaló dependencia.
- No se ejecutó backfill ni se modificó `publication_contexts.json`.


### Suite completa posterior a la corrección de ruta — 2027-01-01

- Se reejecutó `python3 -m pytest -q` después del fix de `import_meme_context`: **756 passed, 294 warnings, 33.32s**. No se introdujeron fallos.


### Verificación de configuración y scripts movidos — 2027-01-01

- Se verificó que `resolve_config_path()` está conectado a `TenantRegistry`, comentarios y CGO tracks; Revenue, Leads, Monetization y `run_monetization_sync.py` admiten las dos ubicaciones. Universe no conserva config legacy. Las configuraciones `whatsapp/config.json` son independientes.
- La búsqueda literal de rutas antiguas de los diez scripts movidos no encontró referencias en Operations, scripts, modules, tests ni .github. Graphify confirmó scripts y relación de `reconcile_contexts.py` con el importador canónico.
- Regresiones de configuración/consumidores: **152 passed en 39.92s**. `py_compile tenants/universe/tools/*.py` limpio.
- No se ejecutaron entrypoints operativos ni se modificaron timers. Queda pendiente inspeccionar automatizaciones privadas/locales del equipo (cron/systemd/launch agents y comandos fuera del repo); no se declara cerrada esa parte.


### Auditoría de automatizaciones locales y endurecimiento de estado Social — 2027-01-01

- Crontab usuario sin tareas Growth OS. systemd user: weekly-report timer enabled/active; Mica video one-shot timer antiguo enabled/active; rclone GDrive enabled/active. El journal confirma Mica video publicado con éxito el 12-dic-2026 en FB ID `1588073816694658` e IG ID `17885219904663131`; reinicios posteriores solo arrancaron el timer, sin repetir servicio. No se modificaron timers ni servicios.
- Weekly-report timer corre martes 03:00 y ejecuta `scripts/run_canonical_weekly_reporting.sh`; no se ejecutó manualmente. No se detectaron procesos Growth OS activos en la instantánea. No se encontraron LaunchAgents ni referencias locales a scripts antiguos en los directorios inspeccionados.
- `modules/social/publish_state.py`: corrupción/identidad/formato inválido ahora falla cerrado con `PublishStateCorruptionError`; `_upsert()` usa lock compartido y relee estado bajo lock. Se añadieron pruebas de corrupción, aislamiento de tenant y concurrencia de 20 writers.
- Pruebas: `tests/test_social_stabilization.py` **10 passed**; grupo Social ampliado **66 passed en 4.05s**. `py_compile` y diff-check focal limpio.
- Graphify: 6,929 nodos, 18,069 raw edges; diagnose 0 unverified, 0 missing/dangling endpoints, 0 non-object edges; 13 self-loops, 323 pares dirigidos colapsados. Siete SQL no extraídos por falta de `tree_sitter_sql`; no se instaló dependencia.
- Límite: se corrigió integridad del store, no el claim pre-publicación ni la reconciliación de timeouts Meta. No se cambió Facebook publisher. Test multiproceso intentado con ProcessPoolExecutor quedó colgado en el entorno y fue retirado; prueba actual cubre concurrencia con hilos, no certifica ejecución multiproceso.


### Suite completa posterior al endurecimiento de publish_state — 2027-01-01

- `python3 -m pytest -q`: **759 passed, 294 warnings, 47.76s**. Warnings SQLite existentes en `core/growthos-core/growthos/storage/database.py`; sin cambios a ese módulo.


### Claim previo y cuarentena de publicación Instagram — 2027-01-01

- Graphify consultado antes del cambio: `PublishJobStore`, callers/callees de `IgScheduler.process_item`, `publish_meta_import_slots` y `modules/cgo/capabilities/meta_publishing.py`. Se contrastó con `modules/social/README.md`, código y pruebas.
- `PublishJobStore.claim()` implementado con lock interproceso, `publishing`, token de claim y lease 60 min. Un único worker puede reclamar el slot. Lease vencido pasa a `uncertain`; errores dentro del publisher también se ponen en cuarentena sin reintento automático. Éxito tardío exige claim token vigente.
- CLI de estado expone `uncertain_jobs`; no se pueden liberar con los flags actuales de dead/blocked. README y backlog actualizados.
- Pruebas: `tests/test_social_stabilization.py` **13 passed**; grupo Social **69 passed en 7.01s**; py_compile y diff-check focal limpio.
- Límite: claim conectado solo a Instagram. Facebook no tiene claim pre-POST. No hay reconciliación remota automática; uncertain requiere revisión humana en Meta. No se ejecutaron publishers reales, timers ni API calls.

Suite completa posterior al claim previo Instagram: **762 passed, 294 warnings, 59.13s**. Warnings SQLite preexistentes en `core/growthos-core/growthos/storage/database.py`; sin cambios a ese módulo.

### Cierre incremental del claim previo Instagram — 2027-01-01

- Commit: `bd4789f` — `fix(social): claim Instagram slots before publish`.
- Push verificado a `origin/feat/social-stories-scheduler`; HEAD y upstream iguales (`bd4789f49ea994e6a6dd73ccd62a3de4a30a3058`), divergencia `0 0`.
- Suite completa: **762 passed, 294 warnings, 59.13s**. Suite social focal: **69 passed**; tests de store: **13 passed**.
- Graphify actualizado: **6,938 nodos, 18,127 raw edges**; diagnose 0 unverified, 0 non-object, 0 missing/dangling endpoints; 13 self-loops y 323 directed same-endpoint collapsed edges. Siete SQL no extraídos por falta de `tree_sitter_sql`; no se instaló dependencia.
- Workspace conserva cambios ajenos/preexistentes: 131 modificados, 716 no rastreados y 12 eliminados. Se stagearon únicamente los hunks propios del claim, más los archivos nuevos de pruebas y documentación; el resto permanece fuera del commit.


### Claim previo de Facebook — 2027-01-01

- Graphify revisado para `publish_meta_import_slots()`, `publish_schedule_from_dryrun()`, `publish_single_slot()` y `record_scheduled_publication()`; se contrastaron callers con el código y tests.
- Las tres rutas pasan por `_publish_facebook_claimed()` antes del publisher. Identidad de slot `facebook|tenant|fecha_local|hora_local`, sin asset en la clave. Estado por tenant con `platform=Facebook`.
- Éxito durable antes del Publication Log. Fallos preflight/HTTP 4xx definitivo quedan blocked; timeout/transporte/5xx/sin ID quedan uncertain. No hay retry automático de uncertain.
- Tests focales: **61 passed** incluyendo concurrencia de 8 workers con una sola llamada al publisher. No se hicieron publicaciones ni llamadas reales a Meta.

Cierre de Facebook: helper aislado en `modules/social/facebook_claim.py`; suite completa **766 passed, 294 warnings, 33.71s**; py_compile y diff-check focal limpios. Graphify: **6,952 nodos, 18,183 raw edges**; diagnose 0 unverified, 0 non-object, 0 missing/dangling; 13 self-loops, 327 directed same-endpoint collapsed. Siete SQL no extraídos por falta de `tree_sitter_sql`; no se instaló dependencia. Commit `1dcb9b2` (`fix(social): claim Facebook slots before publish`) empujado y verificado en remoto, divergencia 0/0.


### CLI Social y revisión de fases 3–5 — 2027-01-01

- Corregido bug en `PublishJobStore` CLI: `uncertain_jobs` se mostraba en texto pero faltaba en payload; ahora está en texto/JSON y test cubre ambos.
- Suite completa: **767 passed, 294 warnings, 33.21s**. Graphify actualizado: **6,953 nodos, 18,193 raw edges**; diagnose 0 unverified, 0 non-object, 0 missing/dangling; 13 self-loops, 327 directed same-endpoint collapsed.
- Auditoría de fases: Stories imagen y Carousel IG tienen ruta/test; Facebook álbum cubre el equivalente de carrusel. No se certificó Reels IG ni Stories video. ImgBB/Catbox están implementados, Catbox bloqueado por preflight; no existe adaptador R2/S3.
- El watchdog Operations no integra todavía estados dead/blocked/uncertain de Social. No se modificó `ops/services.yaml` ni se habilitaron alertas Telegram porque su activación puede producir notificaciones externas.

### Migración de política Wix a borrador estático — 2027-01-01

- Wix URL recuperada del usuario y consultada directamente; HTTP 200. Página: `Universe Publicaciones`, Meta App ID `26134666266196379`, fecha julio 2026, contacto existente. Incluye sección Meta y menciona Wix como proveedor.
- La cuenta Cloudflare accesible desde el `.env` principal no lista proyecto Pages ni zona de Universe Sent Me. Pages listadas: `micas-christmas-atelier`, `graent-site`, `firma-bordados-staging`; Workers: `flexi-whatsapp-webhook`, `growth-os-external-monitor`. R2 devuelve HTTP 403 por permisos insuficientes. No se revelaron secretos.
- Creado `tenants/universe/legal-site/` con landing, política, términos, instrucciones de borrado, redirects para conservar `/privacypolicyusm`, headers y notas de revisión. Borrador en inglés, actualizado al 1-ene-2027, añade TikTok y YouTube/Google a la política existente.
- Cuatro HTML parsean correctamente. No deployment, DNS, bucket, proyecto Pages ni cambios en Wix o consolas de desarrollador. Se requiere revisión legal/técnica antes de publicar.

## Continuación — trazabilidad directa de los 13 IDs no verificables (2027-01-02)

- Se identificaron los 13 IDs exactos asociados a 27 snapshots Facebook `No_Data` que antes se habían clasificado como `permission`: `122180221281072582`, `122180615187072582`, `122180615241072582`, `122180615283072582`, `122180615337072582`, `122180615499072582`, `122180615553072582`, `122180615649072582`, `122180730141072582`, `122180733585072582`, `122181140847072582`, `122185546965072582` y `122185548171072582`.
- Cruce con el ledger actual: 11 IDs tienen una fila en `publication_log_week2.csv`; dos no (`122180221281072582` y `122180615553072582`). Los 13 tienen E24/E72 `No_Data`; 12 tuvieron E0 `Captured` y uno (`122180615553072582`) tuvo E0 `No_Data`.
- Los dos IDs sin fila actual no son necesariamente IDs inventados: sus snapshots conservan `created_at` histórico (2026-11-05 y 2026-11-08); uno (`122180615553072582`) conserva además contexto en `publication_contexts.json`. La procedencia anterior a la versión actual del ledger no está disponible en los archivos locales revisados. No se puede determinar si las filas se retiraron, se originaron por una ruta legacy o si el ID se capturó mal.
- Se encontraron variaciones de formato en los snapshots: algunos guardan ID corto y otros `page_id_post_id`. El ledger contiene IDs compuestos para la mayoría de los casos con registro; el normalizador de alias actual ya trata ambas formas como la misma identidad Facebook. No se reescribieron snapshots ni IDs.
- Se consultaron individualmente en Meta los 13 IDs en formato corto y compuesto, usando el token ya configurado y sin exponer credenciales. Los 26 GET devolvieron error: los IDs cortos, Graph `100/33`; los compuestos, Graph `10` (mensaje genérico de objeto inexistente/no accesible/no compatible). Los endpoints generales de página y permisos ya habían respondido correctamente; estos resultados no prueban una carencia global de permisos ni permiten distinguir por sí solos entre objeto eliminado y objeto no disponible.
- La ruta actual de creación de snapshots (`ensure_snapshots_for_publications()`) parte del `publication_log_week2.csv` y acepta filas `published` o `scheduled`; crea `snapshot_id` UUID de 8 hex. Los 27 snapshots observados usan ese patrón. Los dos IDs huérfanos pudieron proceder de filas presentes cuando se crearon los snapshots y ausentes del ledger actual, pero no hay respaldo local que lo confirme. No se atribuye su creación a `capture_metrics.py` (su generador determinístico usa 12 hex) ni a un timer concreto.
- El escritor de Facebook (`record_scheduled_publication()`) persiste el ID devuelto por Meta solo tras respuesta exitosa del publisher; también guarda contexto con la hora del slot. Por ello, la existencia de `publication_contexts.json` no equivale a prueba de publicación pública. Los registros `scheduled` requieren confirmación en el feed; no deben promoverse a `published` solo por existir un ID/contexto.
- No se modificaron ledgers, snapshots, contextos, calendarios, estados de publicación ni datos de Meta. Se actualiza esta bitácora únicamente para preservar la trazabilidad de la investigación.

### Estado y siguiente paso

La hipótesis más sólida es `object_unavailable`/ID no verificable, no falta global de permisos. Queda sin resolver la procedencia histórica de los dos IDs huérfanos y el motivo concreto de indisponibilidad de los 13 objetos. Siguiente análisis: revisar respaldos externos/archivos históricos accesibles del ledger y el origen de las filas de noviembre, y contrastar cada uno con los resultados de publicación originales si existe evidencia; no cambiar estados ni reasignar IDs sin esa evidencia.

## Corrección del gate de medición — solo publicaciones confirmadas (2027-01-02)

- La revisión del ledger histórico `tenants/universe/data/publication_log_week2.csv` confirmó que los IDs huérfanos `122180221281072582` y `122180615553072582` existieron como filas `scheduled`. En el primer caso, el mismo sufijo también figura en una fila `published` de otro contenido; en el segundo, el slot del asset Wilfred tiene una publicación confirmada con ID distinto (`1036844829507460_122180615649072582`).
- Graphify y la inspección del código confirmaron que `ensure_snapshots_for_publications()` aceptaba `published` y `scheduled`. Además, al deduplicar por identidad, el primer alias encontrado ganaba; una fila `scheduled` anterior podía provocar snapshots para un ID/slot que no representaba la publicación real. Esto contradice el pipeline CGO, que exige verificar `Meta_Post_ID`, `created_time` e `is_published=true` antes de medición.
- Corrección: `ensure_snapshots_for_publications()` solo crea ventanas E0/E24/E72 para filas `published`. Las reservas `scheduled` esperan confirmación en el Publication Log. Si hay aliases `scheduled` y `published`, se usa el ID compuesto y la hora de la fila confirmada. No se modificaron los snapshots históricos ni el ledger operativo.
- Pruebas nuevas: una fila solo `scheduled` no crea snapshots; una fila `published` prevalece sobre su alias `scheduled` y define el ID/target de E0. Suite focal: 36 passed. Suite completa: **795 passed, 294 warnings**. `py_compile` y `git diff --cached --check` limpios.
- Graphify actualizado: **7,033 nodos, 18,435 raw edges**. Diagnose: 0 nodos no verificados, 0 endpoints faltantes/colgantes, 0 edges no-object; 13 self-loops y 329 pares dirigidos colapsables. Permanecen 443 archivos sin clasificar y 7 SQL sin extracción por falta de `tree_sitter_sql`; no se instalaron dependencias.
- Commit `cdbb8b9 fix(intelligence): measure only confirmed publications` creado y push verificado en `origin/feat/social-stories-scheduler`; HEAD y upstream coinciden. Solo se incluyeron `modules/intelligence/metrics_snapshot.py` (el gate) y `tests/test_metrics_snapshot_published_gate.py`. Se preservaron los demás cambios preexistentes del workspace sin stagearlos.
- No se ejecutó backfill, no se reescribieron IDs ni estados históricos, no se modificó Meta, no se alteraron timers y no hubo deploy.

## Siguiente tramo — reconciliación de estado Facebook y gate de medición (2027-01-02)

- Continuidad CGO retomada desde el HANDOFF existente; no se repitió la auditoría general. Se consultó Graphify para record_scheduled_publication() y publish_facebook_claimed() y se contrastó con modules/social/README.md, el escritor real y las pruebas.
- Hallazgo: MetaPublisher._make_request() devuelve status=scheduled tras el POST que crea/programa el objeto. record_scheduled_publication() conserva ese estado y no escribe published_at; por sí solo, un ID devuelto por el POST no prueba publicación pública. En el código inspeccionado no existía un reconciliador de Facebook que comprobara is_published y created_time antes de promover el estado.
- El cruce de los 13 IDs muestra tres grupos: (a) dos IDs ausentes del ledger principal pero presentes como scheduled en tenants/universe/data/publication_log_week2.csv (122180221281072582, 122180615553072582); (b) nueve IDs que aparecen como published en modificaciones locales no confirmadas de tenants/universe/publication_log_week2.csv; (c) los dos IDs de diciembre ya clasificados unverified. Dos de los nueve tienen discrepancia directa entre ledgers: el principal los muestra published, el archivo bajo data/ los conserva scheduled.
- publication_contexts.json contiene contexto para siete de esos nueve IDs, pero registra la hora local del slot; no es evidencia independiente de is_published=true ni sustituye created_time de Meta. Los nueve registros del ledger principal pertenecen a cambios locales sin commit; no se asumió que su estado esté validado por el código actual.
- Se implementó modules/social/facebook_reconciliation.py como reconciliador explícito y conservador. Por defecto es dry-run; consulta únicamente filas Facebook scheduled con IDs Meta válidos. Solo propone/promueve published si Meta devuelve el mismo ID (permitiendo alias corto/compuesto), is_published=true y un created_time válido. is_published=false, errores, IDs distintos o respuestas incompletas no modifican el ledger. --apply es el único modo que escribe, bajo lock y escritura atómica; actualiza published_at con created_time. No se ejecutó contra Meta ni se aplicó sobre el ledger operativo.
- Pruebas nuevas: dry-run sin escritura, promoción solo con confirmación explícita, respuesta ambigua y error API no mutantes. Pruebas focales combinadas: 56 passed. Suite completa tras la implementación: 799 passed, 294 warnings. py_compile correcto.
- Graphify actualizado después del cambio: 7,064 nodos, 18,519 raw edges; 0 nodos no verificados, 0 endpoints faltantes/colgantes, 0 edges no-object; 13 self-loops y 333 pares dirigidos colapsados. Se mantienen 443 archivos no clasificados y 7 SQL sin extracción por falta de tree_sitter_sql.
- No se modificó ningún ledger, snapshot, contexto ni dato de Meta; no se publicaron ni programaron piezas. Los cambios preexistentes del workspace permanecen intactos y fuera del staging. Esta unidad de código se cierra solo con sus pruebas y commit selectivo; la conciliación histórica de los 13 IDs sigue abierta por falta de evidencia externa suficiente.
