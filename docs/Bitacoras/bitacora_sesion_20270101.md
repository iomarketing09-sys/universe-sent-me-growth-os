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


### Resolver compartido de assets por tenant — 2027-01-01

- Se releyeron la skill CGO 1.4.2, el HANDOFF vigente y el README de Social antes del cambio. Graphify se consultó para callers de Planner, preflight y publicadores, y se contrastó el flujo con el código.
- Corrección de diagnóstico: tenants/universe/assets/ ya contenía symlinks a Assets Nuevos, Publicado (Reuse) y USM/Humor existencial; el IgPublisher y el preflight anteriores usaban os.walk(..., followlinks=True). La afirmación previa de que el publicador estaba desconectado de Drive fue incorrecta. No se atribuyen los 146 jobs bloqueados/fallidos a esa ruta.
- Se añadió modules/identity/asset_paths.py como resolver compartido. Lee social.asset_roots desde la configuración del tenant, soporta raíces new, reuse y published, resuelve rutas relativas desde GROWTH_OS_DRIVE_ROOT / GOOGLE_DRIVE_ROOT (default ~/GoogleDrive), conserva tenants/<id>/assets y el campo legacy assets_root, protege contra path traversal y evita indexar dos veces destinos de symlinks.
- Integraciones: Planner (default_assets_dir / default_reuse_dir), IgPublisher / factory multi-tenant, preflight de Instagram y MetaPublisher.find_asset_recursive() consumen el mismo resolver. Se añadieron las raíces de Universe a tenants/universe/data/config.json; README de Social y skill CGO documentan el contrato. Los assets originales y symlinks no se movieron ni modificaron.
- Inventario de meta_import.csv: 104 slots; 102 assets resueltos y dos nombres sin coincidencia exacta (Universe - Existencial 600.png, Universe - Existencial 601.png). Preflight focal de seis slots confirmó dos bloqueos por esos assets y cuatro por proporción 9:16 incompatible con feed PHOTO (tres slots de 2608001 - Wilfred - No vivas del que diran.jpeg y uno de 260578 - Evan+Kiri - no todo es detonar.png). No se alteró el calendario ni se liberó la cola.
- Pruebas focales del resolver/integraciones: 98 passed. Suite completa tras el cambio: 772 passed, 294 warnings; warnings SQLite preexistentes en core/growthos-core/growthos/storage/database.py.
- CGO verify_setup: OK; seis tenants detectados. Planner resolvió sus raíces reales de Universe a GoogleDrive/Universe sent me/Assets/Assets Nuevos y .../Publicado (Reuse).
- Graphify actualizado: 6,977 nodos, 18,283 raw edges. Diagnose: 0 unverified nodes, 0 missing/dangling endpoints, 0 non-object edges, 13 self-loops y 327 directed same-endpoint collapsed edges. Siete SQL siguen sin extracción por falta de tree_sitter_sql; no se instaló dependencia. graphify explain confirmó el nodo del resolver y sus imports desde Planner, Social y tests.
- No se publicaron posts, no se llamó a Meta, no se modificaron publish_state.json, meta_import.csv, credenciales ni timers. Sin commit, push o deploy. El workspace conserva cambios preexistentes; no se hizo limpieza ni reset.


### Continuación del saneamiento de assets e ImgBB — 2027-01-01

- Se retomó la secuencia de CGO después de releer la skill 1.4.2, el HANDOFF vigente de escritores de Metrics Snapshot, el README Social y el Decision Ledger. Se respetó la regla de no inspeccionar visualmente assets creativos.
- Los slots históricos 2026-11-14 10:00 y 2026-11-17 19:00 apuntan a `Universe - Existencial 600.png` y `Universe - Existencial 601.png`. No se localizaron coincidencias exactas en las tres raíces configuradas de Universe (Assets Nuevos, Publicado/Reuse y Publicado 2027), ni en la búsqueda de nombres dentro de la carpeta Universe de Drive.
- Se encontraron archivos distintos con identificadores parecidos (`260600 - pastillas dificiles de tragar.png` y `260601 - Evan.png`). No se consideran sustitutos: el nombre/ID no demuestra identidad de contenido. No se modificó el calendario ni se reasignaron assets.
- Diagnóstico ImgBB: `IMAGE_HOST` no está declarado en `tenants/universe/.env`, por lo que el publisher cae al default `imgbb`. `IMGBB_API_KEY` está presente, pero la clasificación local no sensible detectó texto de tipo placeholder (contiene “your”, no es alfanumérico); no se imprimió ni registró su valor. Esto explica de forma plausible el error HTTP 400 / code 100 “Invalid API v1 key” de los jobs dead.
- No se hizo petición a ImgBB ni se probó la credencial remotamente. No se cambió el .env, no se copió ninguna credencial de otro tenant y no se liberó/reintentó la cola. La reparación requiere una clave ImgBB real proporcionada/confirmada por el responsable o una decisión explícita de migrar a otro host compatible y aprobado.
- Estado: ambos assets continúan pendientes de identificación humana o recuperación desde su fuente; ImgBB tiene causa local altamente probable identificada, pero no corregida por falta de credencial válida/autorización. No se modificaron archivos canónicos de calendario, ledger, cola o métricas; sin publicación, commit, push ni deploy.


### Auditoría de trazabilidad de publicaciones, métricas e hipótesis — 2027-01-01

- Perfil read-only de fuentes canónicas: `publication_log_week2.csv` 512 filas (417 Facebook published, 52 Instagram published, 41 Facebook scheduled, 1 cancelled y 1 deleted); `metrics/metrics_snapshot_log.csv` 1,296 filas (1,290 Facebook y 6 Instagram); `experiment_log.csv` 418 observaciones; `experiments/hypothesis_bank.csv` cinco hipótesis; `data/meta_import.csv` 104 slots.
- El publication log actual tiene 12 columnas y no incluye `hypothesis_id` ni `experiment_id`, aunque el writer actual de Facebook admite 14 columnas. Los 104 slots del meta_import tienen ambas columnas vacías. No hay evidencia de pre-registro para esos slots.
- `sync_observation()` crea `EXP-YYYY-MM-AUTO` cuando no recibe un Experiment ID explícito. Por tanto, los 417 registros Facebook sin `hypothesis_id` son observaciones automáticas agrupadas por mes, no asignaciones demostradas a una hipótesis formal. El comando oficial `experiment_log ... unlinked --json` reportó 417 observaciones sin hipótesis.
- El log legacy `experiments/experiment_log.csv` conserva tres observaciones con hipótesis (OBS-UNI-001/002 para HB-UNI-001 y OBS-UNI-003 para HB-UNI-002), pero sin `meta_id`. La simulación oficial de consolidación reportó 3 importables y 0 omitidas. No se ejecutó la consolidación porque el HANDOFF vigente prohíbe modificar los datos canónicos durante esta investigación.
- La salida previa de `measurement_coverage` mezclaba dos conceptos: disponibilidad de una métrica en el tenant y evidencia realmente vinculada a cada hipótesis. Se corrigió el reporte para separarlos, sin cambiar ledgers: mantiene el indicador de disponibilidad global y añade observaciones declaradas/encontradas, publicaciones vinculadas y publicaciones con la métrica para cada hipótesis. El texto visible ahora identifica expresamente ambos alcances.
- Resultado actual tras la corrección: HB-UNI-001 y HB-UNI-002 tienen disponibilidad de métrica en el tenant, pero sus observaciones declaradas aún no están en el log canónico; HB-UNI-003 no tiene observaciones vinculadas; HB-UNI-004 carece de reach utilizable por los límites de Meta/permiso de Instagram. HB-UNI-PLAT-001 conserva una medición nativa válida, todavía insuficiente (1 frente a 6 por grupo).
- Cobertura de snapshots: el cruce por identidad normalizada encuentra 334/415 publicaciones Facebook y 2/52 Instagram con al menos un ID en el ledger. No debe interpretarse todo faltante como fallo: el sistema evita reconstruir ventanas históricas vencidas; el reporte de ventanas clasifica 179 publicaciones como históricas sin medición y 0 como gaps overdue. Instagram conserva seis snapshots de dos publicaciones; uno es solo conteo público y el otro registra explícitamente `instagram_manage_insights required (App Review)`.
- `publication_contexts.json` contiene 713 claves (540 identidades normalizadas no-test). El cruce encuentra contexto para 369/415 IDs publicados de Facebook y 0/52 de Instagram. Graphify confirma que `record_publication()` tiene callers en IG Scheduler y Meta Publisher. La ausencia histórica de contexto IG no prueba una desconexión actual: falta atribuir si esos posts se publicaron antes del writer o fuera del scheduler.
- Graphify se consultó para `record_publication()`, `sync_observation()` y `build_measurement_coverage()`; se contrastaron sus relaciones con código y pruebas.
- Pruebas focales de Intelligence: **81 passed**. Suite completa: **774 passed, 294 warnings, 33.77s** (warnings SQLite preexistentes). `py_compile` y `git -c core.whitespace=cr-at-eol diff --check` focales sin errores.
- Graphify actualizado: **6,979 nodos, 18,300 raw edges**; diagnose: 0 unverified nodes, 0 missing/dangling endpoints, 0 non-object edges, 13 self-loops y 329 directed same-endpoint collapsed edges. Siete SQL siguen sin extracción por falta de `tree_sitter_sql`; no se instaló dependencia.
- No se escribió en publication log, snapshot ledger, experiment log, hypothesis bank, meta_import ni publication_contexts; no se hizo backfill, consolidación real, captura de métricas ni llamada a Meta/ImgBB. Sin cambios de credenciales, cola, timers, commit, push o deploy.
- Siguiente gate: recuperar una clave ImgBB válida o aprobar un host alternativo; después decidir si se autoriza consolidar las tres observaciones legacy. No asignar retrospectivamente las 417 observaciones automáticas a hipótesis sin evidencia y aprobación.


### Estado de Tenant Growth Memory y Canon — 2027-01-01

- Se confirmó que Tenant Growth Memory ya existe como fachada read-only en `modules/intelligence/tenant_growth_memory.py`; no se creó un almacén paralelo.
- Snapshot actual de Universe: health `partial`; 467 publicaciones, 238 con contexto completo (50.96%), 139 parcial y 90 sin contexto. Cobertura de identidad 63.60% y contexto editorial 79.44%. El gap de contexto suma 229 publicaciones.
- Por plataforma: Facebook 415 publicaciones (238 completas); Instagram 52 (0 completas, 6 con asset, sin personaje/meme_text/caption en la fuente de contexto). Solo 1 de 418 observaciones del Experiment Log está vinculada a hipótesis; 417 siguen sin hipótesis.
- La capa histórica validada está disponible: 1,121 publicaciones de export, 412 relaciones asset–publicación verificadas y 406 publicaciones únicas vinculadas a assets. Hay 46 candidatos de reuse. Las señales por personaje/formato del ledger descriptivo están marcadas como heurísticas/no canónicas y no deben alimentar el canon sin validación.
- El Tenant Knowledge Profile fue generado el 2026-12-29 y `canon_sync` confirmó HEAD CURRENT (repo `iomarketing09-sys/universe-sent-me-1`, commit `cbe8d7a`, 90 documentos: 81 CANON, 6 PENDIENTE, 3 UNKNOWN). No se modificó ni se escribió en el repositorio Canon.
- El TKP contiene 10 proyecciones, todas del dominio `characters`; los dominios identity, strategy, audience, products_services, channels, assets, history, metrics, experiments, decisions y governance no tienen proyecciones. `profile_status=VERIFIED` certifica el manifiesto vigente, no cobertura integral de conocimiento.
- El Canon contiene 7 documentos de ADN, 11 de Filosofía, 6 de Cosmogonía, 49 de personajes, 8 de lugares, 2 historias y 4 documentos pendientes. No se encontró un dominio de audiencia o productos/servicios documentado como tal. La estrategia local `docs/Estrategias/estrategia_base.md` es de 2026-09-06; el informe de Intelligence de 2026-12-16 es una propuesta con límites y decisiones pendientes, no una estrategia activada.
- Se actualizó `skills/growth-cgo/SKILL.md` para documentar el alcance tenant-wide frente a evidencia vinculada por hipótesis y la diferencia entre el manifiesto TKP vigente y cobertura real de dominios.
- Próximo trabajo de arquitectura: proyectar identidad/ADN y estrategia desde fuentes CANON verificadas; incorporar conocimiento operativo con autoridad/procedencia separadas; dejar audiencia/productos/servicios como desconocidos hasta que exista fuente válida. No rellenar vacíos con inferencias.


- Shadow de identidad TKP ↔ Planner ejecutado con freshness CURRENT: 10 proyecciones canónicas; 12 identificadores del Planner, 11 resueltos a 10 sujetos canónicos y 1 operational-only (Chipitillo); 0 sin resolver. Payaso y Fantasma resuelven a El Payaso y El Fantasma; Kiri a El Hada; Silvio aparece como alias canónico de El Payaso. Las asignaciones de pilares siguen marcadas `operational_unverified_by_canon`.
- Mapa inicial de fuentes para completar dominios: identity/ADN desde los siete documentos de `01 ADN`; filosofía desde los once documentos de `03 Filosofía`; characters ya proyectado; strategy de contenido desde el motor narrativo/Principio Creativo y la estrategia operativa local (esta última fechada 2026-09-06); audience y products_services no tienen fuente canónica dedicada identificada. No se fabricaron proyecciones ni se modificó el TKP.


- Nota de formato tras ampliar la skill: se retiró un salto en blanco extra al EOF. `git diff --check` sigue señalando únicamente los dos espacios finales intencionales (hard breaks Markdown) ya presentes en las líneas 275–276 de `skills/growth-cgo/SKILL.md`; se conservaron. Los archivos de código, pruebas y bitácora no presentan whitespace nuevo.

## Tenant Growth Memory — proyecciones de identidad y estrategia (2027-01-01)

- Se verificó `canon_sync`: el manifiesto TKP coincide con HEAD `cbe8d7a147810aa461dab9eb3eb504667c591a7d`; 90 documentos, 81 CANON, 6 PENDIENTE y 3 UNKNOWN.
- Se completó el TKP de Universe con `identity:universe_sent_me` y `strategy:narrative`, ambos con siete referencias CANON verificadas por `source_id`, commit y blob SHA.
- La proyección de identidad reúne herida universal, contradicción motriz, tesis emocional, verdad central, paleta, tono, rol de Universe y anti-tono. La proyección de estrategia cubre mecanismo de valor, principio creativo, motor narrativo, filtro de historias y arquitectura 70/30.
- El perfil contiene ahora 12 proyecciones: 10 personajes, 1 identidad y 1 estrategia narrativa. `domains.audience` y `domains.channels` permanecen vacíos.
- `tenants/universe/docs/Estrategias/estrategia_base.md` (2026-09-06) no se proyectó como estrategia operativa vigente: no acredita revisión actual y contiene horarios, targets e hipótesis que requieren revalidación. Se registró explícitamente como conocimiento no confirmado, sin convertirlo en decisión activa.
- No se modificó Canon, ni se creó almacenamiento paralelo. El cambio se limita al TKP operativo, sus pruebas y la guía CGO.

## Tenant Growth Memory — capa de conocimiento operativo (2027-01-01)

- Se incorporó `operational_knowledge` al TKP como capa separada de las proyecciones CANON. Incluye 15 fuentes con SHA-256 (más una fuente explícitamente `operator_reported`), 8 proyecciones y 6 brechas declaradas. No se creó un ledger ni una base de datos paralela.
- `channels:distribution_presence` registra 417 publicaciones Facebook publicadas, 41 programadas y 52 publicaciones Instagram publicadas en el ledger operativo. El inventario histórico de video añade 25 publicaciones TikTok, 20 YouTube Shorts y 1 video estándar; esto no certifica permisos, conexión o automatización actual.
- `channels:editorial_learning` conserva por separado los aprendizajes reportados por el operador (TikTok: Silvio/música; YouTube: música; Instagram: personajes cute/afectivos/pícaros; Facebook: humor más directo) y las medianas descriptivas históricas. No los convierte en reglas aprobadas ni compara vistas absolutas entre plataformas.
- `metrics:measurement_capabilities` documenta métricas disponibles y límites por plataforma; incluye la captura diaria Meta del 22–28 dic. Se conserva la regla de no mezclar lifetime, ventanas E24/E72 y snapshots, ni convertir métricas no consultadas en cero.
- `audience:verified_profile` queda UNKNOWN: no se halló desglose demográfico verificable en las fuentes revisadas. `strategy:channel_distribution` queda NOT_VERIFIED: `estrategia_base.md` (2026-09-06) sigue siendo histórica/no revalidada.
- `experiments:platform_hypotheses_status` registra HB-UNI-PLAT-001 con una sola observación (OBS-D896FB8D), `pre_registered=false`, sin grupo B; no es evidencia de un experimento válido. Las propuestas de YouTube/Instagram/Facebook siguen sin activar. No se modificaron Hypothesis Bank ni Experiment Log.
- `decisions:approved_channel_decisions` no encuentra aprobación vigente en las tarjetas revisadas: HB-UNI-003 y HB-UNI-004 permanecen `draft` y expiraron en noviembre. `governance:decision_contract` conserva L0/L1 como registro CGO y L2/L3 sujetos a aprobación humana.
- Se añadió `modules/intelligence/operational_knowledge.py`, resolver read-only que valida SHA-256 de fuentes locales, etiqueta por separado fuentes reportadas por el operador y devuelve proyecciones/gaps por dominio. Uso: `python3 -m modules.intelligence.operational_knowledge --tenant universe [--domain <dominio>]`.
- Se amplió `schemas/tenant_knowledge_profile.schema.json` para validar la capa operativa y se actualizó `skills/growth-cgo/SKILL.md` para separar conocimiento operativo de CANON y exigir lectura de estado, nivel de evidencia, limitaciones y gaps.
- Validación: resolver operativo **8 proyecciones, 0 rechazadas**; resolver CANON **12 proyecciones, 0 rechazadas**; `canon_sync` **OK CURRENT**. Pruebas focales: **40 passed**. Suite completa: **781 passed, 294 warnings, 32.19s** (warnings SQLite existentes).
- Graphify consultado antes del cambio y actualizado después: **7,014 nodos, 18,379 raw edges**. Diagnose: 0 unverified nodes, 0 missing/dangling endpoints, 0 non-object edges; 13 self-loops y 329 directed same-endpoint collapsed edges. Siete SQL no se extraen por falta de `tree_sitter_sql`; no se instaló dependencia.
- No se escribió en Canon, publication log, metrics ledger, Hypothesis Bank, Experiment Log, calendario ni fuentes históricas. No se hizo commit, push ni deploy. Se preservaron los cambios preexistentes del workspace.

## Estrategia operativa por canal — propuesta v1 (2027-01-01)

- Revisada la skill CGO: ya contiene el flujo multiplataforma, el contrato de pre-registro, la separación entre propuesta y decisión y la regla de no elevar fuentes `proposal` a estrategia vigente; no fue necesario duplicar instrucciones en la skill.
- Revisado Graphify antes de cambios: `operational_knowledge.py` importa `knowledge_projection.load_profile`, expone `resolve_operational_knowledge()` y es consumido por su prueba; la fachada `tenant_growth_memory.py` se mantiene read-only. No se modificó la arquitectura ni los contratos de esos módulos.
- Creada `tenants/universe/reports/channel_strategy_proposal_2027-01-01_v1/CHANNEL_STRATEGY_PROPOSAL.md`, estado `DRAFT_FOR_OPERATOR_REVIEW`. Propone papeles diferenciados: Facebook (humor compartible/conversación), Instagram (afinidad y personajes), TikTok (identificación/música) y YouTube Shorts (narrativa/retención).
- La propuesta separa objetivos y métricas candidatas por canal; no compara vistas absolutas, no fija frecuencia/horarios ni umbrales, y no convierte aprendizajes reportados por Fernando en resultados medidos.
- Secuencia sugerida: calidad de datos y clasificación; piloto TikTok; piloto YouTube Shorts; preparación de Instagram; Facebook permanece bloqueado hasta corregir shares/comments. Los pilotos existentes siguen siendo propuestas y requieren pre-registro/aprobación.
- TKP incorpora `strategy:channel_distribution_proposal` como `PROVISIONAL` / `proposal`, con hash SHA-256 de la propuesta y referencias de evidencia. La proyección `strategy:channel_distribution` continúa `NOT_VERIFIED`; no hay estrategia de distribución activada.
- Resolver de estrategia: 2 proyecciones, 0 rechazadas. La propuesta declara expresamente `experiments_activated=false` y `calendar_or_cadence_changed=false`.
- Commit escalonado 1/2: `a8d151f feat(knowledge): add verified operational knowledge resolver` (solo módulo resolver, schema y pruebas). No se incluyeron archivos ajenos ni cambios de otros tenants.
- Commit escalonado 2/3: `170cba3 docs(universe): propose channel operating strategy` (solo TKP y documento de propuesta). Commit 3/3: `cf6b6ad test(knowledge): verify proposed channel strategy provenance` (ajuste aislado de prueba). Los tres commits permanecen locales; no se hizo push ni deploy.
- La fuente `tenants/universe/experiment_log.csv` recibió sincronización incremental durante la revisión; se verificó el diff y se actualizó únicamente su SHA-256 en el manifiesto. La observación OBS-D896FB8D mantiene 740 vistas, 36 likes, 0 shares, 0 comments y `pre_registered=false`. El resolver volvió a 9 proyecciones y 0 rechazadas.
- Graphify actualizado después del trabajo: 7,015 nodos y 18,381 raw edges; 0 nodos sin verificar, 0 edges con endpoints faltantes/colgantes, 0 non-object edges, 13 self-loops y 329 pares dirigidos colapsados. Siete SQL siguen fuera por falta de `tree_sitter_sql`.


## Diseño de pilotos por canal — propuesta v1 (2027-01-01)

- Aprobada por Fernando la dirección estratégica de roles por canal; se pasó a diseñar pilotos, sin activar experimentos ni cambiar calendario.
- Releída `skills/growth-cgo/references/governance.md`: commits incrementales por unidad validada, staging selectivo, revisión staged, push rutinario autorizado y verificado; deploy/merge a Canon/operaciones irreversibles siguen bajo autorización específica.
- Corrección de trazabilidad de la sección anterior: los commits `a8d151f`, `170cba3` y `cf6b6ad` sí se empujaron a `origin/feat/social-stories-scheduler` conforme a la política de push rutinario. Verificación posterior: upstream/HEAD `0/0`. No se hizo deploy.
- Creado `tenants/universe/reports/channel_strategy_proposal_2027-01-01_v1/PILOT_DESIGN_PROPOSAL.md` como `DRAFT_FOR_OPERATOR_REVIEW`: TikTok primero, YouTube Shorts segundo y condicionado a cobertura de medición; Instagram solo preparación; Facebook bloqueado por brechas de shares/vistas.
- TikTok: mínimo 6 piezas válidas por grupo, objetivo 8; métrica candidata `(likes + shares) / views` a 7×24 h. YouTube: mínimo 6 por grupo, objetivo 8; `average_view_percentage` a 7×24 h, sujeto a validar extracción/ventana. Los umbrales numéricos quedan pendientes de baseline y aprobación, no se inventan.
- `HB-UNI-PLAT-001` y `OBS-D896FB8D` se conservan sin reescritura; la observación indica `pre_registered=false` y no puede convertirse retrospectivamente en pre-registro del piloto nuevo.
- No se modificaron Hypothesis Bank, Experiment Log, meta_import, publication log, métricas, calendario ni TKP; no se publicó ni programó contenido.
- Verificación documental: 149 líneas, archivo no vacío y `git diff --check` sin errores. La bitácora ya tenía cambios ajenos/preexistentes; este addendum se conserva sin incluir la bitácora en el commit del documento.
- Pendiente: revisión de Fernando del diseño, validación de cobertura/baseline, y autorización separada para producción y publicación.

## Continuidad — calidad de deduplicación de Metrics Snapshot (2027-01-02)

- Se retomó el punto exacto del loop de métricas: los 1,296 snapshots contenían 201 grupos duplicados por plataforma + identidad de publicación + ventana. La política previa elegía la captura `Captured` más temprana, aunque otra captura del mismo post/ventana tuviera métricas reales y la primera registrara ceros.
- Graphify consultado antes del cambio (`affected`, `callers`, `callees`) y contrastado con `metrics_snapshot.py`, `metrics_snapshot` README y pruebas. Se confirmó que `_dedupe_rank()` alimenta `dedupe_snapshot_log()` y que los consumidores agrupan alias de Facebook.
- Se corrigió `_dedupe_rank()` para priorizar estado, disponibilidad de insights, menor número de métricas no disponibles, mayor cantidad de campos con observación y mayor volumen de contadores; la hora más temprana queda como desempate. Se añadió una prueba de regresión aislada para alias corto/compuesto con captura inicial en cero y captura posterior con 3,761 interacciones.
- Pruebas focales: 79 passed. Suite completa: **788 passed, 294 warnings** (warnings SQLite preexistentes). `git diff --cached --check` limpio.
- Graphify actualizado: **7,023 nodos, 18,411 raw edges**. Diagnose: 0 nodos no verificados, 0 endpoints faltantes/colgantes, 0 edges no-object, 13 self-loops y 329 pares dirigidos colapsados. Se mantienen 443 archivos no clasificados y 7 SQL sin extracción por falta de `tree_sitter_sql`; no se instalaron dependencias.
- Commit `f8a393a fix(intelligence): preserve richer duplicate snapshots` creado y push verificado en `origin/feat/social-stories-scheduler`; HEAD/upstream sincronizados 0/0.
- La simulación read-only conserva 1,095 grupos de 1,296 filas y propone retirar 201 duplicados. Se verificó que en muchos grupos el snapshot seleccionado contiene los contadores reales frente a un duplicado en cero. **No se ejecutó la deduplicación real**: el ledger operativo permanece intacto hasta autorización explícita para la eliminación con backup.
- En las publicaciones recientes de Universe, las 13 de los últimos cuatro días tienen E0/E24/E72 presentes; las ventanas E24/E72 pendientes corresponden a objetivos futuros. En las dos publicaciones del 25 y 27 de diciembre, E0 quedó Captured, pero E24/E72 reportaron `No_Data` por permisos de Insights; ese bloqueo de permisos queda separado de la calidad de deduplicación.

## Ejecución autorizada — deduplicación del ledger de snapshots (2027-01-02)

- Fernando autorizó la deduplicación real de las 201 filas redundantes. Antes de escribir, `dedupe_snapshot_log()` creó el respaldo `tenants/universe/metrics/metrics_snapshot_log.pre-dedupe-20270102T062908Z.csv.bak` (480,211 bytes; fuente original: 1,296 filas).
- Ejecución: `python3 -m modules.intelligence.metrics_snapshot universe dedupe`. Resultado: 201 filas retiradas, 1,095 conservadas y 1,095 grupos.
- Verificación independiente contra el respaldo: 1,095 filas actuales, 1,095 grupos identificados, cero grupos duplicados restantes, cero violaciones del ranking de calidad y cero filas sin identidad de publicación preservadas como excepciones.
- `validate` informa `FAIL` por publicaciones históricas con ventanas faltantes (lista de incomplete publications); el total es 1,095 y los estados son 993 `Captured`, 90 `No_Data` y 12 `Pending`. Esta validación no atribuye el resultado a permisos de Meta y no invalida el resultado de deduplicación; la cobertura histórica queda como trabajo separado.
- Corrección de diagnóstico anterior: los estados `No_Data` no prueban por sí mismos ausencia de permisos de Insights. No se ha verificado todavía la causa de esas respuestas; investigar el mecanismo de captura y errores concretos antes de concluir sobre permisos.
- No se modificó código en esta operación, no se ejecutó Graphify (cambio exclusivamente de datos) y no se hizo commit ni push del ledger operativo. El respaldo se conserva.

## Corrección del diagnóstico de Insights — validación directa con Meta (2027-01-02)

- Se verificó el token configurado de Universe sin mostrar ni registrar su valor. `/me/permissions` devolvió `read_insights` y `pages_read_engagement` como `granted`. El endpoint de página, `published_posts` y `page/insights` respondieron HTTP 200; por tanto, no hay evidencia de una carencia global de esos permisos.
- Los snapshots E24/E72 de los IDs `122185546965072582` y `122185548171072582` no apuntan a publicaciones visibles en el feed de Meta de Universe. El feed consultado para 2026-12-24 a 2027-01-02 devolvió 45 publicaciones y no incluyó esos IDs. Para los slots de 19:00 sí aparecen las publicaciones reales: 2026-12-25 → `1036844829507460_122185546719072582`; 2026-12-27 → `1036844829507460_122185547907072582`. Sus snapshots E24/E72 existentes están `Captured`.
- Al ampliar la comprobación al feed del 2026-12-01 al 2027-01-03 (170 publicaciones), ninguno de los 13 IDs únicos asociados a los 27 snapshots `No_Data` clasificados anteriormente como `permission` apareció en el feed. Esto no prueba por sí solo si cada objeto fue borrado o si el ID registrado es incorrecto, pero invalida atribuir esos casos a falta de permisos sin más evidencia.
- Causa del diagnóstico defectuoso en código: `_classify_insight_error()` solo recibía el texto del error. Graph API `code=100`, `error_subcode=33` contiene la frase genérica “missing permissions” aunque también significa que el objeto no existe/no está disponible/no admite la operación. `api_get()` ya recibía `code`, pero descartaba subcode y tipo; el clasificador convertía el texto en `permission`.
- Corrección implementada: conservar `code`, `error_subcode` y `type` en respuestas de error; clasificar `100/33` como `object_unavailable`, `10` como `access_or_object` (ambiguo) y `200/299` como permiso explícito. Se añadieron pruebas de regresión para esas distinciones.
- Pruebas focales: 33 passed. Suite completa: **792 passed, 294 warnings** (deprecations SQLite preexistentes).
- Graphify actualizado: **7,032 nodos, 18,431 raw edges**; 0 nodos no verificados, 0 endpoints faltantes/colgantes, 0 edges no-object, 13 self-loops y 329 pares dirigidos colapsados. Permanecen 443 archivos no clasificados y 7 SQL sin extracción por falta de `tree_sitter_sql`.
- Las filas históricas `No_Data` y los IDs de `publication_log_week2.csv` no se reescribieron. No se repitieron capturas ni se cambiaron publicaciones/calendarios. Queda pendiente reconciliar esos 13 IDs contra Meta y corregir la fuente canónica solo después de validar cada correspondencia.

### Precisión de zona horaria y conciliación de los slots 19:00

- Corrección de la nota anterior: los posts de Meta creados a las `19:00Z` no corresponden al slot local de las 19:00. `meta_import.csv` usa `America/Matamoros` (UTC−6); por tanto, esos posts son los slots locales de las 13:00.
- Confirmación por caption, fecha y hora: el 25-dic 13:00 (`🪐`) corresponde al ID `122185546719072582`, y el 27-dic 13:00 (`📝`) al ID `122185547907072582`; ambos IDs coinciden entre `publication_log_week2.csv` y el feed de Meta.
- Los slots locales de 19:00 del 25-dic (`🫡`) y 27-dic (`🍇`) tienen en el ledger los IDs `122185546965072582` y `122185548171072582`, respectivamente. Ninguno aparece en el feed de Meta. La búsqueda de captions `🫡` y `🍇` en las 352 publicaciones devueltas entre 2026-11-01 y 2027-01-03 tampoco encontró esas piezas. Por ello, el estado `published` y los IDs de esas dos filas requieren conciliación; no se debe reasignarles el ID de los posts de las 13:00.
- La comprobación del feed se amplió correctamente a 2026-11-01–2027-01-03: 352 posts consultados; los 13 IDs únicos asociados a los 27 snapshots `No_Data` con etiqueta anterior `permission` no aparecen en ese feed. Esto respalda `object_unavailable`/ID no verificable como clasificación actual, no una conclusión de falta global de permisos.
- La nota previa que describía los IDs `...546719` y `...547907` como publicaciones de las 19:00 queda corregida: son las publicaciones de las 13:00 locales.

## Conciliación autorizada de publicaciones no verificables (2027-01-02)

- Con autorización explícita del usuario, se corrigió `tenants/universe/publication_log_week2.csv` para los slots Facebook de Universe Sent Me del 2026-12-25 19:00 y 2026-12-27 19:00 (zona `America/Matamoros`).
- Ambos registros pasan de `published` a `unverified`, porque sus IDs no aparecen en el feed de Meta y no se encontró evidencia que confirme esas publicaciones. No se marcaron `deleted` ni `cancelled`: esos estados implicarían hechos no demostrados.
- Se conservaron intactos los IDs originales (`122185546965072582`, `122185548171072582`), fechas, horas, piezas, nombres de assets y timestamps originales, para trazabilidad. No se reasignaron los IDs de las publicaciones de las 13:00.
- Respaldo previo creado: `tenants/universe/publication_log_week2.csv.pre_unverified_reconciliation_20270102.bak` (SHA-256 `447f0be4423c35e33b12460e36a0d1c179e77519a2f0928e6dc5169ca48a6eb9`).
- Validación posterior: 469 filas en el ledger; 465 `published`, 1 `cancelled`, 1 `deleted`, 2 `unverified`. Los dos IDs corregidos ya no aparecen como publicaciones válidas en la validación de cobertura. No se alteró `metrics_snapshot_log.csv` ni se eliminaron snapshots históricos.
- Suite focal: **51 passed** (`metrics_snapshot`, dedupe, clasificación de errores, validated history y measurement coverage). `metrics_snapshot universe validate` conserva un FAIL histórico por ventanas incompletas de otras publicaciones; los dos registros conciliados ya no forman parte de esa lista. No se interpreta ese FAIL preexistente como fallo de esta corrección.
- El ledger operativo y su respaldo permanecen sin commit; no se modificó ni se publicó nada en Meta.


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

## Siguiente tramo — reconciliación de estado Facebook y gate de medición (2027-01-02)

- Continuidad CGO retomada desde el HANDOFF existente; no se repitió la auditoría general. Se consultó Graphify para record_scheduled_publication() y publish_facebook_claimed() y se contrastó con modules/social/README.md, el escritor real y las pruebas.
- Hallazgo: MetaPublisher._make_request() devuelve status=scheduled tras el POST que crea/programa el objeto. record_scheduled_publication() conserva ese estado y no escribe published_at; por sí solo, un ID devuelto por el POST no prueba publicación pública. En el código inspeccionado no existía un reconciliador de Facebook que comprobara is_published y created_time antes de promover el estado.
- El cruce de los 13 IDs muestra tres grupos: (a) dos IDs ausentes del ledger principal pero presentes como scheduled en tenants/universe/data/publication_log_week2.csv (122180221281072582, 122180615553072582); (b) nueve IDs que aparecen como published en modificaciones locales no confirmadas de tenants/universe/publication_log_week2.csv; (c) los dos IDs de diciembre ya clasificados unverified. Dos de los nueve tienen discrepancia directa entre ledgers: el principal los muestra published, el archivo bajo data/ los conserva scheduled.
- publication_contexts.json contiene contexto para siete de esos nueve IDs, pero registra la hora local del slot; no es evidencia independiente de is_published=true ni sustituye created_time de Meta. Los nueve registros del ledger principal pertenecen a cambios locales sin commit; no se asumió que su estado esté validado por el código actual.
- Se implementó modules/social/facebook_reconciliation.py como reconciliador explícito y conservador. Por defecto es dry-run; consulta únicamente filas Facebook scheduled con IDs Meta válidos. Solo propone/promueve published si Meta devuelve el mismo ID (permitiendo alias corto/compuesto), is_published=true y un created_time válido. is_published=false, errores, IDs distintos o respuestas incompletas no modifican el ledger. --apply es el único modo que escribe, bajo lock y escritura atómica; actualiza published_at con created_time. No se ejecutó contra Meta ni se aplicó sobre el ledger operativo.
- Pruebas nuevas: dry-run sin escritura, promoción solo con confirmación explícita, respuesta ambigua y error API no mutantes. Pruebas focales combinadas: 56 passed. Suite completa tras la implementación: 799 passed, 294 warnings. py_compile correcto.
- Graphify actualizado después del cambio: 7,064 nodos, 18,519 raw edges; 0 nodos no verificados, 0 endpoints faltantes/colgantes, 0 edges no-object; 13 self-loops y 333 pares dirigidos colapsados. Se mantienen 443 archivos no clasificados y 7 SQL sin extracción por falta de tree_sitter_sql.
- No se modificó ningún ledger, snapshot, contexto ni dato de Meta; no se publicaron ni programaron piezas. Los cambios preexistentes del workspace permanecen intactos y fuera del staging. Esta unidad de código se cierra solo con sus pruebas y commit selectivo; la conciliación histórica de los 13 IDs sigue abierta por falta de evidencia externa suficiente.

## Integridad concurrente del contexto de publicaciones — 2027-01-02

- Seguimiento del flujo real de publicación → Publication Log → contexto → Metrics Snapshot. Graphify confirmó que `record_publication()` recibe escrituras desde Instagram Scheduler, Facebook Publisher y sincronización de contextos externos.
- Hallazgo: `publication_contexts.json` se reemplazaba atómicamente, pero `record_publication()` ejecutaba load → merge → save sin lock de transacción. Dos writers concurrentes podían leer el mismo estado y el último `os.replace()` perder los cambios del otro. La atomicidad evitaba truncamiento, no lost updates.
- Corrección: `record_publication()` ahora adquiere `exclusive_file_lock()` antes de volver a leer el JSON y mantiene el lock durante merge y reemplazo atómico. `save_contexts()` también serializa los reemplazos directos. El helper interno de escritura realiza flush/fsync antes del replace.
- Prueba añadida: 40 publicaciones concurrentes con 12 workers; verifica que las 40 identidades permanecen en el JSON. Pruebas focales de contexto: **10 passed**.
- Suite completa: **800 passed, 294 warnings, 39.91s**. Warnings existentes de adapters/converters SQLite en `core/growthos-core/growthos/storage/database.py`.
- Graphify actualizado: **7,068 nodos, 18,536 raw edges**. Diagnose: 0 unverified nodes, 0 non-object edges, 0 missing/dangling endpoints; 13 self-loops y 334 directed same-endpoint collapsed edges. Se mantienen 443 archivos sin clasificar y 7 SQL sin extracción por falta de `tree_sitter_sql`.
- `py_compile` y `git -c core.whitespace=cr-at-eol diff --check` focales limpios. No se modificaron publicaciones, calendarios, Publication Log, snapshots, métricas, credenciales ni timers. Sin commit, push o deploy; se conservaron los cambios preexistentes del workspace.

## CGO Meta Publishing — trazabilidad del Publication Log (2027-01-02)

- Se continuó sobre los cambios existentes de `modules/cgo/capabilities/meta_publishing.py`: Facebook consume el calendario `meta_import.csv` mediante el publicador idempotente y respeta los filtros de fecha; no se sustituyó esa ruta.
- Se corrigió la propagación del artefacto `publication_log:<tenant>`: el handler de Facebook ahora declara `publication_log_updated` cuando al menos un slot exitoso no fue omitido por estar ya registrado; el fallback legacy aplica el mismo contrato. CGO emite el artefacto aunque Instagram no haya publicado en esa ejecución.
- Se añadieron pruebas focales para respuesta mixta (programado, omitido, fallido) y propagación del artefacto. Pruebas focales: 29 passed. Suite completa: 802 passed, 294 warnings.
- Graphify consultado antes del cambio y actualizado después: 7,071 nodos, 18,554 raw edges; diagnose con 0 nodos no verificados, 0 endpoints faltantes/colgantes, 0 non-object edges, 13 self-loops y 335 directed same-endpoint collapsed edges.
- `py_compile` y `git -c core.whitespace=cr-at-eol diff --check` focales limpios. Solo se stagearon `modules/cgo/capabilities/meta_publishing.py` y `tests/test_cgo_meta_publishing_artifacts.py`; se preservó el resto del workspace. No se llamó a Meta, no se publicaron ni programaron piezas y no se modificaron ledgers operativos.

## Facebook Universe — estabilización inicial del canal (2027-01-02)

- CGO verify_setup: OK; módulos principales importan, seis tenants detectados, .env presente y timers reconocidos.
- comments_review read-only: 422 propuestas revisadas (132 aprobadas, 5 por revisar, 283 descartadas); 0 aprobadas pendientes de publicación. El backlog de 5 corresponde a revisión editorial nueva, no a respuestas aprobadas atascadas.
- Calendario canónico tenants/universe/data/meta_import.csv: 104 slots entre 2026-11-05 y 2026-12-27; no hay slots futuros. Existe un borrador reports/drafts/growth_calendar_draft_2026-12-30_2027-01-05.csv con 49 slots, todos PENDING_HUMAN_REVIEW; no se importó ni publicó.
- Meta Graph API, consulta read-only de /scheduled_posts: 0 publicaciones programadas. La credencial META_ACCESS_TOKEN devolvió OAuth 190/subcode 2069032 en ese edge; PAGE_ACCESS_TOKEN devolvió HTTP 200. El MetaPublisher pudo convertir el token de usuario configurado en Page Token y consultar el edge correctamente.
- El reconciliador usaba META_PAGE_ACCESS_TOKEN/META_ACCESS_TOKEN, omitiendo PAGE_ACCESS_TOKEN. Se corrigió la precedencia para preferir META_PAGE_ACCESS_TOKEN, PAGE_ACCESS_TOKEN y alias histórico PAGE_ACCES_TOKEN, dejando META_ACCESS_TOKEN como fallback. MetaPublisher ahora reconoce también las claves explícitas de Page Token.
- El ledger principal contiene 469 filas: Facebook 413 published, 2 unverified, 1 cancelled, 1 deleted; Instagram 52 published. El reconciliador dry-run no encontró filas scheduled que consultar. Los dos unverified permanecen en cuarentena.
- Hallazgo de seguridad de reintento: _logged_facebook_slots() no excluía unverified; repetir un calendario podía volver a crear el mismo slot sin resolver primero su estado externo. Ahora unverified y deleted se tratan como slots no reintentables automáticamente. Prueba de regresión añadida.
- Métricas: metrics_snapshot_log.csv tiene 1,095 snapshots (995 Captured, 90 No_Data, 10 Pending; Facebook: 994/85/10). El validador global sigue en FAIL por ventanas históricas incompletas. Para la cohorte Facebook publicada del 26-dic al 1-ene: 29 publicaciones, 77 ventanas E0/E24/E72 ya vencidas y las 29 tienen todas sus ventanas vencidas capturadas. Hay contexto para 22/29; siete publicaciones carecen de contexto. Se encontró el XLSX editorial oficial con coincidencia exacta por ID para los siete. Dry-run filtrado: 7/7 coincidencias únicas, seis campos recuperables por publicación, cero conflictos, written=0. Para published_at se sustituyó la fecha/hora local parcial del XLSX por el timestamp exacto de Meta conservado en Publication Log. No se aplicó el backfill.
- page_metrics_daily.csv incluye captura hasta 2027-01-01, registrada el 2027-01-02 16:11 UTC.
- Pruebas focales: 51 passed. Suite completa: 805 passed, 294 warnings (deprecaciones SQLite preexistentes). py_compile correcto y git diff --cached --check limpio para el cambio focal.
- Graphify actualizado después de los cambios: 7,080 nodos, 18,574 raw edges; 0 nodos no verificados, 0 endpoints faltantes/colgantes, 0 edges no-object, 13 self-loops y 336 pares dirigidos colapsados. Persisten 443 archivos no clasificados y 7 SQL sin extracción por falta de tree_sitter_sql.
- Commit focal: 09f1516 (fix(facebook): prefer page token and quarantine unverified slots), push confirmado a origin/feat/social-stories-scheduler; HEAD y upstream sincronizados. Se preservaron los demás cambios del workspace. No hubo publicaciones, programaciones, escrituras de ledgers, cambios de credenciales ni cambios de timers.
- Siguiente gate: aplicar con autorización el backfill limitado a los siete IDs exactos; recuperar un calendario vigente y aprobado; después ejecutar un piloto controlado de programación y conciliación antes de automatizar la carga semanal.

## Sincronización real Meta → Publication Log (2027-01-02)
- Universe Sent Me: autorización del usuario para ejecutar la sincronización real tras dry-run de 470 filas existentes + 150 publicaciones de Meta; resultado esperado 470 filas fusionadas, sin altas netas.
- Antes de escribir: respaldo `tenants/universe/publication_log_week2.csv.pre_meta_sync_20270102.bak`; se ejecutará el reconciliador de sincronización existente, sin publicar ni programar contenido.
- Siguiente paso: verificar filas, estados, IDs, integridad del respaldo y que no se alteren calendario ni snapshots; no hacer commit/push/deploy.
- Resultado real: `publication log: 470 publicaciones (470 existentes, 150 desde Meta)`. Verificación posterior: 470 filas; Facebook 414 `published`, 1 `cancelled`, 1 `deleted`, 2 `unverified`; Instagram 52 `published`; cero IDs duplicados normalizados. Los 150 objetos consultados ya estaban representados, por lo que la escritura no cambió el contenido: SHA-256 del ledger antes/después idéntico (`a24544f2323664c68b6b4babd450c86534207e6164ed0e593b84e0b289c6e8a3`), igual al respaldo. No se modificó `meta_import.csv`, snapshots ni publicaciones externas. Sin commit, push o deploy.

## Revalidación de contexto Facebook — cohorte 2026-12-26 a 2027-01-01 (2027-01-02)

- Revisión read-only de los 29 posts Facebook `published` de la cohorte: los 29 tienen contexto asociado en `publication_contexts.json`; no hay IDs ausentes. La búsqueda inicial por ID corto encontró 22 coincidencias únicas y 7 ambiguas porque esos siete posts conservan dos alias (ID corto y `page_id_post_id`).
- Los siete IDs ambiguos son `122186249295072582`, `122186252667072582`, `122186260791072582`, `122186270385072582`, `122186328195072582`, `122186334243072582` y `122186340471072582`. Cada uno tiene ambas entradas y conserva asset, personaje, meme_text y visual_context. La fuente `CSV diciembre.csv` del Library contiene coincidencias exactas para los siete IDs, con fecha/hora CST, asset, personaje y caption.
- Se detectó divergencia de formato entre los dos alias de cada uno de esos siete registros: el alias corto conserva `published_at` como fecha local y caption compacto; el alias compuesto conserva el timestamp exacto de Meta y el caption con saltos de línea. No se normalizaron ni sobrescribieron: `record_publication()` fusiona en orden de alias y podría preferir el timestamp parcial del alias corto. La normalización requiere corregir/probar esa precedencia o un procedimiento de reparación específico que conserve el timestamp completo.
- El XLSX mencionado en el diagnóstico anterior no está disponible en la carpeta local ni en el Library. La fuente accesible revisada es `CSV diciembre.csv`; no se atribuye a ese CSV contenido que no incluya (por ejemplo, visual_context).
- Resultado: el gate de cobertura queda satisfecho (29/29 con contexto); no se ejecutó un backfill adicional ni se modificó `publication_contexts.json`, Publication Log, snapshots, calendario o plataformas. No se hizo commit/push/deploy.

## Normalización segura de alias en contexto de publicaciones — 2027-01-02

- Se releyó `skills/growth-cgo/SKILL.md` v1.4.2 y se retomó el hallazgo de los siete pares de alias. Graphify `affected publication_context.py` confirmó el impacto en `publication_context_source.sync_external_contexts()`, `ig_scheduler.process_item()`, `meta_publisher._store_publication_context()`, `scripts/import_meme_context.py`, `tenants/universe/tools/context_manager.py` y `tests/test_publication_context.py`. Se contrastó con los callers y código fuente.
- Causa: `_merged_existing()` elegía el primer valor no vacío por orden de claves. En pares donde el alias corto aparecía primero, el merge podía conservar el ID corto y una fecha `YYYY-MM-DD`, perdiendo el `page_id_post_id` y el timestamp ISO completo de Meta; también podía preferir el caption compacto frente al mismo caption con saltos de línea.
- Corrección en `modules/intelligence/publication_context.py`: el merge selecciona el ID compuesto como identidad canónica, prefiere timestamps con hora sobre fechas parciales y conserva el formato más rico del caption cuando ambos textos son equivalentes. Una actualización con caption realmente distinto sigue teniendo prioridad como dato nuevo. La escritura sigue bajo lock y reemplazo atómico.
- Prueba de regresión añadida para alias corto + compuesto: verifica identidad canónica, timestamp de Meta, caption multilínea, sincronización de ambos alias e idempotencia. Pruebas focales combinadas (`test_publication_context`, `test_publication_context_source`, `test_import_meme_context`, `test_meta_publisher`, `test_ig_scheduler_historical`): **71 passed**.
- Antes de normalizar los datos se creó `tenants/universe/publication_contexts.pre_alias_normalization_20270102.json` (SHA-256 `4e8dd15991ce21b8c034451c8456aa6bf4c8debcaffd82615335df1e02631f7f`). Se repararon los siete pares usando el registro compuesto original como fuente; verificación posterior: 7/7 pares idénticos, ID canónico compuesto, timestamp ISO completo y caption/asset/personaje/meme_text/visual_context preservados. El archivo quedó con 728 claves.
- Graphify actualizado con `graphify update . --no-cluster`: **7,087 nodos, 18,600 raw edges**. `diagnose multigraph --json`: 0 nodos no verificados, 0 edges no-object, 0 endpoints faltantes/colgantes, 13 self-loops y 337 pares dirigidos colapsados. Persisten 443 archivos no clasificados y 7 SQL sin extracción por falta de `tree_sitter_sql`; no se instaló dependencia.
- `git -c core.whitespace=cr-at-eol diff --check` focal limpio. No se modificaron Publication Log, snapshots, calendario, credenciales, timers ni plataformas. No se hizo commit, push ni deploy; se preservaron todos los cambios preexistentes del workspace.
- Verificación final adicional: suite completa **807 passed, 294 warnings, 43.30s**; warnings deprecación SQLite preexistentes. `py_compile` y `git -c core.whitespace=cr-at-eol diff --check` focales limpios. Cohorte Facebook 26-dic–1-ene: **29/29** con contexto; siete pares normalizados y verificados sin divergencias.

## Checkpoint de recuperación del workspace — 2027-01-02

- Se verificó el estado real del repositorio antes de cualquier integración. Rama `feat/social-stories-scheduler`; HEAD local y remoto `09f151660e52e794fee21273eab9b9faefa5d58b`; upstream alineado; índice vacío.
- Inventario: 135 tracked modificados, 12 rutas tracked eliminadas y 760 untracked (907 entradas en `git status`). Cambios acumulados desde octubre/noviembre; no corresponden a una sola unidad. Se preservaron todos.
- Las 12 rutas eliminadas de `tenants/universe/` tienen equivalentes nuevos bajo `data/` o `tools/`; deben tratarse como posibles renombres y verificarse antes de stagear. `graphify-out/` es untracked/no ignorado y contiene cache/artefactos; no se stageó.
- Worktree `cgo/reconcile-publication-contexts-20261230` está limpio en `a62523b`; `/tmp/growth-os-gsc-fix` falta y quedó metadata prunable, sin ejecutar prune.
- `git -c core.whitespace=cr-at-eol diff --check` señala 207 líneas en cuatro archivos: 194 CSV, 6 governance Markdown, 5 bitácora antigua y 2 skill. No se hizo limpieza masiva: parte puede ser contenido multilínea CSV o hard breaks Markdown.
- Se guardó snapshot de rutas, tamaños, mtimes y SHA-256 en `/tmp/growth-os-recovery-20270102.json`. Sin stage, commit, push, deploy, reset, checkout, limpieza ni cambios en Canon.
- Próxima secuencia: clasificar por unidad/procedencia, preparar commits selectivos, verificar cada integración y continuar con el calendario solo después de resolver su gate de aprobación.

## Integración de datos — normalización de los siete alias de Facebook (2027-01-02)

- Se comparó `tenants/universe/publication_contexts.json` contra el respaldo previo a la normalización. El respaldo ya contenía 728 claves; la comparación correcta muestra **cero altas, cero bajas y exactamente siete registros modificados** (los pares de alias identificados en la cohorte 26-dic–1-ene). No se incorporaron las 191 altas históricas que aparecían al comparar erróneamente contra `HEAD^`.
- En los siete registros solo cambiaron `publication_id`, `published_at` y `caption`. Cada ID compuesto y timestamp ISO coincide exactamente con `publication_log_week2.csv`; el caption coincide tras normalizar espacios/saltos de línea. Asset, personaje, meme_text y visual_context permanecen intactos.
- SHA-256 del JSON integrado: `ad3743e6370007596eddf71d1baee3d99586e354f04d66dab2c9a5deae0ed46d`. Pruebas `tests/test_publication_context.py`: **8 passed**.
- Commit `39722d0` (`data(universe): normalize canonical publication context aliases`) y push confirmados; HEAD, upstream y `git ls-remote` coinciden en `39722d01008e5549c97ba13ee7375f638d874e0a`.
- El respaldo `publication_contexts.pre_alias_normalization_20270102.json` se conserva localmente como rollback y no se versionó. No hubo deploy ni escrituras en Meta, calendario o métricas.

## Growth Memory — compatibilidad de rutas métricas entre tenants (2027-01-02)

- La ejecución read-only de `daily_pipeline` en Universe y Flexi mostró que Flexi reportaba cero snapshots pese a tener `tenants/flexi/metrics_snapshot_log.csv` (309 filas). La causa era que `_operational_evidence()` solo leía `metrics/metrics_snapshot_log.csv`, ruta usada por Universe pero no por Flexi.
- Se añadió resolución compatible para `metrics/metrics_snapshot_log.csv` y el layout legacy `metrics_snapshot_log.csv`; también se conserva compatibilidad para `publication_contexts_review.csv` en ambas ubicaciones. La ruta anidada tiene prioridad cuando ambas existen.
- Prueba de regresión para tenant physical CRO con snapshots en raíz: **9 tests de `test_tenant_growth_memory.py` pasan**. Suite completa posterior: **808 passed, 294 warnings** (deprecaciones SQLite preexistentes).
- Verificación con datos reales, sin escrituras: Universe sigue leyendo 1,098 snapshots (926 Captured, 12 Pending, 25 Failed/No_Data asociados a publicaciones); Flexi ahora lee sus 309 snapshots (118 Captured, 191 No_Data). El conteo de Flexi ya no oculta evidencia por una diferencia de layout.
- Graphify actualizado tras el cambio: **7,090 nodos, 18,607 raw edges**. Diagnose: 0 unverified nodes, 0 non-object edges, 0 missing/dangling endpoints; 13 self-loops y 337 pares dirigidos colapsados. Se mantienen 443 archivos no clasificados y 7 SQL sin extracción por falta de `tree_sitter_sql`.
- La memoria de Flexi continúa `partial`: cinco fuentes históricas específicas no existen y el modelo actual de contexto todavía mide identidad con campos de personaje/meme, no con identidad de producto. No se inventó una equivalencia ni se marcó como completo; queda como siguiente parte del mismo trabajo de memoria multi-tenant, con evidencia de catálogo/asset manifest por validar.
- No se modificaron datos operativos, snapshots, publicación, calendario ni Meta. Sin deploy.

### Corrección de calidad de snapshots en Growth Memory — 2027-01-02

- La revisión de Flexi encontró cuatro filas `status=Captured` con `insights_available=False`, error de permisos de Instagram y todos los contadores en cero. No representan una captura de métricas utilizable; no deben inflar la cobertura.
- Growth Memory ahora conserva como capturadas las filas `Captured` con insights disponibles o con algún contador observado positivo. Si `insights_available=False` y todos los contadores están vacíos/cero, clasifica la ventana como `no_data`. Los registros fuente no se reescriben.
- Prueba de regresión incluida en el test del layout legacy. Suite completa posterior: **808 passed, 294 warnings**.
- Recuento corregido con datos reales: Flexi 309 filas → **114 ventanas capturadas y 195 No_Data** (antes 118/191); Universe 1,098 filas → **925 capturadas, 26 No_Data/Failed y 12 Pending**. El ajuste no altera snapshots ni sus estados persistidos.
- Graphify actualizado: **7,092 nodos, 18,610 raw edges**; diagnose sin nodos no verificados, edges no-object ni endpoints faltantes/colgantes; 13 self-loops y 337 pares dirigidos colapsados.

## CGO + Growth Memory — separación de publicaciones confirmadas y programadas (2027-01-02)

- El dry-run multi-tenant detectó que `daily_pipeline` contaba todas las filas del Publication Log como "publicadas" y que Growth Memory mezclaba `scheduled` con `published`. Esto inflaba la historia de rendimiento y asociaba snapshots a posts todavía no confirmados como públicos.
- Se corrigió el contrato: Growth Memory separa `published_publications` y `scheduled_publications`, reporta cuántas programadas tienen contexto y solo asocia snapshots/observaciones de rendimiento a publicaciones `published`. Si el mismo ID aparece en ambos estados, prevalece el estado confirmado.
- `daily_pipeline` ahora resume los estados reales del ledger y calcula slots `scheduled` con fecha pasada. Los vencidos y `unverified` generan advertencia y una acción de conciliación; no se cambian estados ni se reintentan automáticamente.
- Pruebas de regresión en CGO y Growth Memory: **37 passed**. Suite completa posterior: **810 passed, 294 warnings** (deprecaciones SQLite preexistentes).
- Verificación read-only con ledgers reales (2027-01-02): Universe **466 publicadas, 0 programadas, 2 unverified**; Flexi **59 publicadas, 44 programadas y las 44 vencidas**; Mica's Art & Deco **27 publicadas, 10 programadas y las 10 vencidas**. Esas 54 filas vencidas quedan como programadas hasta conciliación externa; no se promovieron a publicadas.
- Growth Memory ya no atribuye a publicaciones confirmadas los snapshots de slots programados. Flexi queda con 59 publicaciones confirmadas, 44 programadas y 177 ventanas métricas sin datos en las publicaciones confirmadas; la evidencia de las programadas permanece separada.
- Graphify actualizado tras los cambios: **7,097 nodos, 18,623 raw edges**. Diagnose: 0 nodos no verificados, 0 edges no-object, 0 endpoints faltantes/colgantes, 13 self-loops y 337 pares dirigidos colapsados. Persisten 443 archivos no clasificados y 7 SQL sin extracción por falta de `tree_sitter_sql`.
- No se consultó ni modificó Meta, no se publicaron/programaron posts, no se reescribieron Publication Logs ni snapshots y no hubo deploy.

## Growth Memory multi-track — contexto editorial e identidad de producto (2027-01-02)

- La definición anterior de contexto completo (`asset + meme_text`) era específica de Universe y marcaba como incompletos los posts de tenants físicos que tienen producto/asset y caption, pero no personaje ni meme. Se hizo explícita la diferencia por `tenant_type` sin alterar los registros fuente.
- `native_digital`: contexto completo requiere asset + meme_text; identidad requiere personaje + asset. `physical_cro`: contexto completo requiere asset + caption; el caption puede recuperarse del `piece` del Publication Log sin escribirlo en el JSON canónico. La cobertura de registros canónicos se reporta por separado.
- Para tenants físicos con catálogo, la identidad de modelo solo se cuenta cuando el código exacto aparece en el asset/caption y coincide con `data/catalogo_con_assets.csv` o `data/asset_manifest.json`. Si no existe catálogo de modelos, la identidad se basa en el asset exacto; no se inventan nombres ni códigos.
- Pruebas añadidas para Flexi/product model y tienda física sin catálogo; pruebas focales CGO + Growth Memory: **39 passed**. Suite completa: **812 passed, 294 warnings** (deprecaciones SQLite preexistentes).
- Verificación read-only: Universe conserva 251/466 contextos completos e identidad de personaje en 310/466. Flexi: **59/59** publicaciones confirmadas con asset+caption, **55/59** con registro canónico, **28/59** con código de modelo exacto verificado; 44 programadas siguen separadas. Mica's Art & Deco: **25/27** contextos completos, **26/27** assets identificables y 11/27 registros canónicos; al no tener catálogo de modelos, la identidad se basa en asset reference.
- La memoria de Flexi sigue `partial` por ausencia de cinco fuentes históricas de rendimiento. No se fabricaron datos históricos ni se convirtieron captions en observaciones de venta.
- Graphify actualizado: **7,104 nodos, 18,646 raw edges**; 0 nodos no verificados, 0 edges no-object, 0 endpoints faltantes/colgantes; 13 self-loops y 337 pares dirigidos colapsados. Persisten 443 archivos no clasificados y 7 SQL sin extracción por falta de `tree_sitter_sql`.
- Sin publicaciones, programaciones, consultas ni escrituras en Meta; sin cambios en calendarios, ledgers o snapshots; sin deploy.

## Growth Memory — alcance de fuentes históricas y salud de medición (2027-01-02)

- Se corrigió el health check para no exigir a tenants físicos los cinco archivos legacy propios del histórico de Universe. Esos archivos siguen visibles en provenance como `optional_missing_sources`; `required_sources_missing` queda vacío y la ausencia por sí sola ya no degrada el estado.
- La salud ahora refleja brechas operativas verificables: publicaciones confirmadas sin métricas capturadas y contextos incompletos. La causa se muestra por separado de los históricos legacy ausentes.
- Pruebas focales CGO/Growth Memory: **41 passed**. Suite completa: **814 passed, 294 warnings**.
- Salud real al 2027-01-02: Universe `partial` por 215 contextos incompletos y 133 publicaciones sin métricas capturadas; Flexi `partial` por 59 publicaciones confirmadas sin métricas capturadas (cinco históricos legacy ausentes son opcionales); Mica's Art & Deco `partial` por 2 contextos incompletos y 26 publicaciones sin métricas capturadas (cinco históricos legacy opcionales).
- Graphify actualizado: **7,106 nodos, 18,652 raw edges**; 0 nodos no verificados, 0 edges no-object, 0 endpoints faltantes/colgantes; 13 self-loops y 337 pares dirigidos colapsados. Persisten 443 archivos no clasificados y 7 SQL sin extracción por falta de `tree_sitter_sql`.
- No se modificaron archivos de histórico, publicaciones, métricas ni calendarios. Sin consultas/escrituras en Meta y sin deploy.

## Facebook reconciliation — IDs cortos, aislamiento de credenciales y confirmación Meta (2027-01-02)

- La primera consulta read-only a Flexi/Mica's dejó IDs numéricos cortos como `unverified`. El error de Meta fue `(#100) Tried accessing nonexisting field (is_published)`: el reconciler consultaba el ID numérico aislado, no el Page Post ID completo.
- Se corrigió el resolver: IDs cortos se consultan como `<FB_PAGE_ID>_<post_id>`; IDs compuestos deben pertenecer a `FB_PAGE_ID`/`meta.page_id`. Si falta el Page ID o hay discrepancia, no se llama a Meta. La credencial se lee solo del `.env` del tenant; no hay fallback al `.env` raíz ni al entorno del proceso. Los errores Graph API conservan código y mensaje para no confundir permisos con objetos inexistentes.
- Reconciliación dry-run posterior (sin escrituras): Flexi **38/44 confirmadas** como `is_published=true`; los 38 `created_time` coinciden con sus slots locales dentro de ±2 minutos. Seis casos siguen `unverified` por error 10, que requiere `pages_read_engagement` o Page Public Content Access. Mica's Art & Deco **9/10 confirmadas**, con los nueve timestamps dentro de ±2 minutos; un caso queda `unverified` por el mismo error 10.
- Resultado combinado: **47 publicaciones confirmadas y siete ambiguas**. `apply=False`, `updated_rows=0` en ambos tenants. Los ledgers permanecen intactos; no se marcaron las 47 filas como publicadas ni se reclasificaron las siete restantes.
- Pruebas focales de reconciliación/token: **13 passed**. Suite completa: **819 passed, 294 warnings** (deprecaciones SQLite preexistentes).
- Graphify actualizado: **7,120 nodos, 18,686 raw edges**; 0 nodos no verificados, 0 edges no-object, 0 endpoints faltantes/colgantes; 13 self-loops y 342 pares dirigidos colapsados. Persisten 443 archivos no clasificados y 7 SQL sin extracción por falta de `tree_sitter_sql`.
- La actualización canónica de los 47 casos queda pendiente de aprobación explícita. Los siete error 10 deben permanecer sin mutación hasta conseguir permisos o evidencia alternativa.
