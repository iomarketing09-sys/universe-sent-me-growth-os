# HANDOFF — Growth OS: continuidad operativa y estado integrado

**Fecha:** 2027-01-01 (corte local; últimas capturas observadas 23:38 CST)
**Tenant de referencia:** Universe Sent Me
**Tipo:** diagnóstico read-only de continuidad; no es un plan de reconstrucción
**Rama:** `feat/social-stories-scheduler`
**HEAD observado al corte original:** `f4abbc9` (dato histórico; corregido en el checkpoint de recuperación del 2027-01-02)

## 1. Propósito y criterio

Retomar el sistema existente como continuidad del trabajo previo. CGO es la autoridad operativa; Graphify es el mapa de dependencias; el código, las fuentes canónicas y sus procedencias prevalecen sobre inferencias. No crear módulos paralelos ni reconstruir datos que ya existen.

Este corte distingue: funcionamiento comprobado, fallos concretos, evidencia histórica que requiere conciliación y capacidades todavía no verificadas. No se realizaron publicaciones, programaciones, liberaciones de cola, escrituras de ledgers, cambios de credenciales, despliegues ni cambios de timers.

## 2. Integridad del entorno y validación técnica

- `python3 -m modules.cgo --mode verify_setup`: **OK**. Imports de Social, Identity, Creative, Communications e Intelligence correctos; seis tenants detectados; `.env` presente; timers y scripts de sync/ads reconocidos. Esto valida setup local, no todos los permisos externos.
- Suite completa ejecutada en este corte: **782 passed, 294 warnings, 113.24s**. Los warnings observados son deprecaciones SQLite en `core/growthos-core/growthos/storage/database.py`; no se modificó ese módulo.
- Graphify consultado para `run_capture_cycle()`, `IgScheduler.process_item()`, `publish_facebook_claimed()`, `resolve_operational_knowledge()` y `build_measurement_coverage()`. Se contrastaron callers relevantes con código y README de Social/Intelligence.
- `graphify diagnose multigraph --json`: **7,015 nodos**, **18,381 raw edges**, 0 nodos no verificados, 0 endpoints faltantes/colgantes, 0 edges no-object, 13 self-loops y 329 pares dirigidos con múltiples relaciones colapsables. Siete archivos SQL no se extraen por falta de `tree_sitter_sql`; no se instaló dependencia. No se reconstruyó el grafo porque este corte no hizo cambios estructurales.
- Workspace preexistente: 134 entradas tracked modificadas/otras, 12 eliminadas y 729 untracked. Se preservó íntegro; no se limpió, reseteó ni stageó nada de ese trabajo.

## 3. Social: estado real de las colas y publicación

### Instagram — 146 estados terminales históricos, no backlog activo

`tenants/universe/data/social/publish_state.json` contiene 146 jobs, todos `platform=Instagram`, con fechas del 2026-11-05 al 2026-12-27:

- 81 `dead`: todos registran HTTP 400 de ImgBB, `Invalid API v1 key`.
- 65 `blocked`: 47 errores de assets (nombres/rutas no encontrados o relación de aspecto incompatible) y 18 errores históricos `No existe .env para tenant: universe`.
- 0 `pending`, 0 `retry`, 0 `publishing`, 0 `uncertain`.

Estos estados no describen 146 publicaciones actuales esperando salir. Son registros de slots pasados. La presencia actual de `.env` y el `verify_setup` OK no reescriben automáticamente los errores históricos. No liberar ni reintentar en masa: primero resolver credenciales/host y assets, y después reconciliar cada slot con su resultado externo.

El resolver compartido `modules/identity/asset_paths.py` ya está integrado con Planner, preflight, IgPublisher y MetaPublisher. Las raíces de Universe apuntan a Assets Nuevos, Publicado/Reuse y Publicado 2027; los symlinks existentes se conservaron. En el inventario de `meta_import.csv`, 102/104 slots resolvían asset; dos nombres no tuvieron coincidencia exacta. Un preflight focal previo detectó además cuatro imágenes 9:16 incompatibles con slots `PHOTO` de feed. Esto es evidencia de correcciones previas, no una autorización para sustituir assets.

La causa local de los 81 `dead` está identificada como clave ImgBB placeholder/inválida; no se probó remotamente ni se cambió el `.env`. Se requiere una clave válida confirmada o una decisión aprobada de cambiar de host. No usar credenciales de otro tenant.

### Facebook — publicación sí ocurrió; el ledger quedó atrasado

El `publication_log_week2.csv` conserva **41** filas Facebook con estado `scheduled`, todas entre 2026-12-21 y 2026-12-27 y con `publication_id`.

Conciliación externa read-only con Graph API y el Page Access Token resuelto desde la configuración existente:

- El edge `/PAGE_ID/posts` devolvió 56 posts para la ventana consultada.
- **39 de los 41 IDs** del ledger se encontraron en posts publicados al comparar identidad corta/compuesta (sufijo del ID de Meta). Los 39 IDs fueron resolubles en la consulta batch; 38 timestamps de `created_time` coinciden con el minuto del slot local y uno aparece un minuto después.
- **2 IDs** no fueron resolubles ni aparecieron en el feed consultado: `2026-12-25 19:00` y `2026-12-27 19:00`.
- El edge `/PAGE_ID/scheduled_posts` devolvió 0 elementos en el momento de la consulta.

Conclusión: no es correcto describir Facebook como bloqueado para publicar. Hay evidencia de **39 publicaciones reales** cuyo ledger sigue diciendo `scheduled`, y dos casos aún no conciliados. No se actualizó el ledger. Los dos casos requieren revisión específica antes de clasificarlos como publicados, eliminados o fallidos.

### Calendario vigente

`tenants/universe/data/meta_import.csv` contiene 104 slots, todos `PHOTO`, desde 2026-11-05 hasta 2026-12-27. No contiene slots futuros. El ledger conserva 41 filas Facebook `scheduled` de esa misma semana ya pasada. La ausencia de calendario futuro es un problema operativo distinto de los estados históricos de Instagram y de la conciliación de Facebook.

## 4. Intelligence, métricas y aprendizaje

- `modules/intelligence/metrics_snapshot.py` mantiene `run_capture_cycle()` como escritor principal. Graphify confirma callers desde `scripts/run_intelligence_cycle.py` y `modules/social/ig_scheduler.py`. La auditoría previa identificó alias cortos/compuestos de Facebook y conflictos históricos; se añadieron normalización preventiva y exclusión de métricas conflictivas en consumidores. No se hizo dedupe ni migración del ledger canónico.
- El snapshot ledger fue inventariado en 1,296 filas en la auditoría previa. La cobertura por identidad normalizada era 334/415 Facebook y 2/52 Instagram. La falta de snapshots vencidos no debe clasificarse automáticamente como fallo de captura.
- `publication_contexts.json` tenía contexto completo para 238/467 publicaciones (50.96%), 139 parciales y 90 sin contexto; 229 gaps. En el corte por plataforma: 238/415 Facebook completas y 0/52 Instagram completas. La ausencia histórica de contexto Instagram no demuestra por sí sola desconexión actual.
- `experiment_log.csv` tenía 418 observaciones; 417 sin hipótesis explícita. No asignarlas retrospectivamente por inferencia. HB-UNI-PLAT-001 conserva una observación, `pre_registered=false`, sin grupo B; no es un experimento válido ni debe presentarse como tal.
- Tenant Growth Memory ya existe como fachada read-only. La capa CANON tenía 12 proyecciones y la capa operativa 8; la capa operativa devuelve `PARTIAL`. Audiencia verificada sigue `UNKNOWN`; estrategia de distribución sigue `NOT_VERIFIED`; la propuesta por canal es provisional y no está activada.
- El diseño de pilotos sigue siendo propuesta. La limitación de medición de Facebook no equivale a un bloqueo de publicación. Corregir esa distinción antes de usar el documento como guía operativa. No activar experimentos ni cambiar cadencia sin el gate correspondiente.

## 5. TikTok y YouTube

- Se observaron capturas JSON oficiales de TikTok cada ~30 minutos; la más reciente del corte fue `20270102T053827431749Z_TikTok_Official_Metrics.json` (2027-01-02 05:38 UTC / 2027-01-01 23:38 CST), con 26 videos. Esto prueba que la captura de métricas TikTok estaba funcionando en ese momento; no prueba permiso de publicación.
- `metrics_video_log.csv` conserva 26 registros históricos con fechas hasta 2026-09-25; no confundir ese inventario con la frescura de los JSON de captura.
- No se encontró MP4/MOV dentro de `tenants/universe` ni `tiktok_uploads.jsonl` en `tenants/universe/data/social` durante este corte. Esto no descarta que el reel pendiente esté en Drive, Muse u otra ruta externa. No identificarlo como Elara o Kiri sin evidencia.
- El contrato CGO vigente de TikTok sigue siendo Inbox Upload; no es Direct Post. La carga requiere guardar `publish_id` y confirmación humana de publicación en la app. El reel pendiente actual y su estado exacto siguen sin quedar identificados en el repo local.
- No se verificó YouTube en este corte; el inventario histórico no certifica conexión o publicación actual.

## 6. Automatizaciones observadas

Systemd mostró timers de Growth OS para IG, Intelligence, Ads, Comments, Comments Publish, Health y Sync. Los timers IG e Intelligence estaban ejecutando con sus intervalos configurados (15 y 30 minutos, respectivamente); las capturas recientes de TikTok son consistentes con el ciclo Intelligence activo. No se modificaron timers ni servicios.

## 7. Secuencia de continuidad — integrada, no tareas paralelas

1. **Conciliar Facebook**: actualizar con trazabilidad los 39 casos confirmados y resolver los dos IDs restantes. No reescribir el ledger hasta tener autorización explícita para la mutación canónica; conservar IDs originales y procedencia.
2. **Restablecer calendario vigente**: localizar/validar el calendario actual de Universe y comprobar cada slot contra publicación real y ledger. No reutilizar `meta_import.csv` de noviembre-diciembre como si fuera agenda futura.
3. **Resolver Instagram sin reintentos ciegos**: validar una credencial ImgBB real o aprobar host alternativo; identificar assets faltantes y corregir formatos; después reconciliar slots y liberar únicamente los casos seguros.
4. **Recuperar el reel pendiente de TikTok**: localizar el MP4 y su handoff/estado en Drive/Muse, confirmar el `publish_id` y aplicar el flujo Inbox Upload documentado. No asumir personaje ni archivo.
5. **Cerrar el loop de Growth**: reparar cobertura de contexto y enlaces de hipótesis con procedencia; preservar las 417 observaciones no vinculadas hasta contar con evidencia; activar pilotos solo después de preregistro y aprobación.

## 8. Límites y estado de cambios

Este corte fue read-only respecto de datos operativos y plataformas. No se alteraron `publish_state.json`, `publication_log_week2.csv`, `meta_import.csv`, snapshot ledger, Experiment Log, Hypothesis Bank, `publication_contexts.json`, credenciales, Meta, TikTok, YouTube, timers ni Canon. No se publicaron ni programaron piezas. No se hizo dedupe, backfill, migración ni deploy.

El siguiente cambio de código no debe empezar con una reimplementación general: primero se debe cerrar la conciliación de Facebook y recuperar un calendario vigente, manteniendo el contrato de CGO y usando Graphify para cualquier modificación estructural.

## Checkpoint de recuperación del workspace — 2027-01-02

**Corte de inspección:** 2027-01-02 13:09 CST. Revisión read-only del estado de Git; no se limpiaron, movieron, sobrescribieron ni descartaron cambios.

- Rama activa: `feat/social-stories-scheduler`. HEAD local `09f151660e52e794fee21273eab9b9faefa5d58b`; upstream `origin/feat/social-stories-scheduler`; `git ls-remote` confirmó el mismo SHA remoto. No hay commits locales pendientes de push ni commits remotos nuevos respecto del HEAD local.
- Índice Git vacío: no había cambios staged. Workspace: 907 entradas reportadas por `git status`: 135 archivos tracked modificados, 12 rutas tracked eliminadas y 760 rutas/archivos untracked. El conjunto es acumulativo desde octubre/noviembre hasta 2027-01-02; no representa una sola tarea.
- Las 12 rutas eliminadas bajo `tenants/universe/` tienen equivalentes nuevos en `data/` o `tools/` (migración de estructura aparente); deben verificarse como renombres antes de stagear, no tratarse como borrados independientes.
- `graphify-out/` aparece untracked y no está ignorado; contiene grafo, HTML y cache generada. No incluirlo en commits hasta confirmar la política del repositorio.
- Worktree adicional `cgo/reconcile-publication-contexts-20261230` está disponible y limpio en `a62523b`, alineado con su upstream. El worktree `/tmp/growth-os-gsc-fix` no existe; Git conserva metadata prunable para esa ubicación. No se ejecutó prune.
- El diff completo `git -c core.whitespace=cr-at-eol diff --check` detecta 207 líneas marcadas en cuatro archivos: 194 en `comments_log.csv`, 6 en `governance.md`, 5 en la bitácora 2026-11 y 2 en `SKILL.md`. Hay valores CSV multilínea y saltos Markdown de dos espacios; no se hizo limpieza masiva ni se alteraron finales de línea. Requiere clasificación por contenido antes de corregir.
- La corrección reciente de alias sigue en el workspace: `publication_context.py`, su prueba, `publication_contexts.json`, respaldo previo y Graphify. La suite registrada en la sección anterior fue 807 passed, 294 warnings; no se repitió en este checkpoint.
- Snapshot técnico de recuperación fuera del repositorio: `/tmp/growth-os-recovery-20270102.json`. Incluye estado por ruta, tamaños, fechas y SHA-256 de archivos elegibles.

### Orden de recuperación

1. Mantener intacto el workspace y usar el snapshot como línea base.
2. Agrupar cambios por unidad funcional y procedencia; comparar con commits, bitácoras, handoffs y worktrees antes de stagear.
3. Cerrar primero unidades verificadas con commits selectivos; no usar `git add -A`.
4. Resolver los flags de whitespace por archivo y contenido, sin tocar datos CSV ni saltos Markdown válidos.
5. Verificar cada commit, push autorizado y estado remoto. No ejecutar deploy ni tocar Canon sin autorización explícita.
6. Después retomar el calendario Universe: el calendario canónico no tiene slots futuros y el borrador de 49 slots permanece `PENDING_HUMAN_REVIEW`; no importarlo ni publicarlo sin aprobación.


## Checkpoint de continuidad — Growth Memory y reconciliación multi-tenant (2027-01-02)

**Rama:** `feat/social-stories-scheduler`. Este checkpoint amplía la recuperación anterior; no sustituye el diagnóstico histórico de las secciones precedentes.

### Integración técnica subida

- `e98f223`: merge preventivo/idempotente de publication contexts; evita degradar alias canónicos.
- `39722d0`: normalización de siete alias cortos/compuestos en `publication_contexts.json`, verificados contra `publication_log_week2.csv`; 728 claves preservadas, siete registros modificados.
- `c975bee`: Growth Memory lee snapshots tanto desde `metrics/` como desde la raíz del tenant y no cuenta como capturas válidas las filas `Captured` con `insights_available=False` y contadores cero.
- `db4c1e3`: CGO separa `published` de `scheduled`, solo vincula métricas a publicaciones confirmadas y alerta sobre slots programados vencidos.
- `c39f629`: Growth Memory usa definiciones de contexto por track (native digital: asset + meme; physical CRO: asset + caption), separa registro canónico de contexto operativo y valida códigos de modelo contra catálogo/manifest.
- `a6aa21b`: los históricos legacy de Universe quedan como fuentes opcionales para otros tenants; el health check se basa en contexto y medición operativa reales.

### Estado operativo read-only

- `daily_pipeline` al 2027-01-02: Universe 466 publicadas; Flexi 59 publicadas y 44 programadas vencidas; Mica's Art & Deco 27 publicadas y 10 programadas vencidas. Las 54 filas vencidas no se cambiaron automáticamente.
- Facebook reconciliation dry-run con credenciales aisladas por tenant: Flexi 38/44 IDs confirmados `is_published=true`, los 38 `created_time` coinciden con el slot local dentro de ±2 minutos; 6 quedaron `unverified` por Graph API error 10 (requiere `pages_read_engagement` o Page Public Content Access). Mica's 9/10 confirmados, los nueve timestamps coinciden dentro de ±2 minutos; 1 `unverified` por el mismo error de permisos/acceso.
- Los 47 casos confirmados **no se han escrito** en los Publication Logs; los siete ambiguos permanecen sin mutación. `apply=False`, `updated_rows=0` en ambas consultas. Se requiere aprobación explícita para actualizar los 47 registros confirmados; no inferir el estado de los siete restantes.
- El reconciler ahora resuelve IDs cortos como `<FB_PAGE_ID>_<post_id>`, valida Page ID contra `meta.page_id`, conserva errores Graph API y solo lee `.env` del tenant (sin fallback a credenciales de repo/proceso). Los IDs compuestos de otra Page quedan `unverified`.
- Growth Memory: Flexi 59/59 contextos operativos completos (asset + caption), 55/59 con registro canónico, 28/59 con código de modelo exacto; 59 publicaciones confirmadas sin ventanas métricas capturadas. Mica's 25/27 contextos completos, 26/27 assets identificables, 11/27 registros canónicos; 26 publicaciones sin métricas. Universe mantiene 215 contextos incompletos y 133 publicaciones sin métricas.

### Límites y siguiente paso

- No se reescribieron ledgers, snapshots, calendarios ni estados; no se publicó ni programó contenido. Sin deploy y sin cambios en Canon.
- El siguiente cambio operativo pendiente es aplicar, con autorización, solo los 47 cambios confirmados por Meta (38 Flexi + 9 Mica's), guardando `created_time` como `published_at`. Mantener los siete casos error 10 en `scheduled`/`unverified` hasta resolver permisos o conseguir evidencia adicional.
- Suite completa posterior a la corrección de IDs/credenciales: **819 passed, 294 warnings**. Graphify posterior: **7,120 nodos, 18,686 raw edges**, sin nodos/edges/endpoints inválidos. El nuevo código quedó probado, pero no se ha desplegado ni se han aplicado cambios a los ledgers.
