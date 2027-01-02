# Inventario inicial del backlog — Growth OS

**Fecha:** 2027-01-01
**Estado:** diagnóstico inicial; no es una auditoría completa ni autoriza cambios de negocio.
**Rama:** `feat/social-stories-scheduler`

## 1. Estado del workspace

En la inspección inicial se encontraron 130 rutas modificadas, 714 rutas no rastreadas y 12 rutas eliminadas. Los conteos son del `git status --porcelain` al momento del inventario y pueden variar mientras timers y operadores continúan trabajando.

Distribución aproximada por área reportada por Git:

- `modules/`: 70 entradas de estado.
- `tests/`: 40.
- `tenants/universe/`: 608 (incluye un directorio de datos/artefactos muy amplio).
- `tenants/flexi/`: 44.
- `tenants/micas-art-deco/`: 41.
- `tenants/bam-in-a-can/`: 3.
- `tenants/firma-bordados/`: 6.
- `tenants/graent/`: 1.
- `docs/`: 14.
- `scripts/`: 14.

Estos números cuentan entradas de estado, no tareas ni archivos necesariamente listos para commit. Hay cambios mezclados en módulos y pruebas, además de datos operativos, respaldos, informes, assets y artefactos Graphify. No se debe usar `git add -A`, limpiar el workspace ni inferir que todo pertenece a una sola iniciativa.

## 2. Cambios que requieren clasificación antes de tocarse

- Doce rutas eliminadas bajo `tenants/universe/` incluyen `config.json`, scripts de comentarios, utilidades de contexto y otros scripts. No se restauran ni se consolidan sin determinar si son retiros intencionales o cambios de otra tarea.
- Los cambios de `modules/intelligence/`, `modules/social/`, `modules/communications/` y `modules/cgo/` están mezclados con modificaciones previas. Se requiere inspección por archivo/hunk y pruebas focales antes de asignarles estado.
- `tenants/universe/` contiene múltiples fuentes activas, históricos, backups, logs, snapshots, exports y artefactos de conciliación. No tratarlos como una sola unidad de datos ni como candidatos automáticos a versionado.
- `graphify-out/` aparece como no rastreado. Se conserva sin limpieza; antes de decidir versionarlo o ignorarlo, revisar `.gitignore`, configuración y política del repositorio.

## 3. Hallazgos iniciales: Social

El documento `docs/PENDIENTES_SOCIAL_2026-11-02.md` está desactualizado en su estado general: afirma que solo la Fase 1 está implementada y mantiene las Fases 2–5 pendientes, pero el código y las pruebas actuales muestran implementaciones posteriores.

Evidencia inspeccionada:

- **Estado e idempotencia:** `modules/social/publish_state.py` implementa `PublishJob`, claves idempotentes, estados persistentes, backoff y dead-letter para Instagram. `tests/test_social_stabilization.py` cubre reintentos, dead-letter e idempotencia. Facebook conserva su ruta de calendario/Publication Log, pero no se ha demostrado un estado unificado y atómico de job pre-publicación entre FB e IG. La Fase 2 es parcial, no cerrada.
- **Formatos:** Instagram Stories de imagen, carrusel y Facebook álbum tienen rutas y pruebas. TikTok Inbox Upload tiene adaptador y pruebas, pero no equivale a publicación pública. Reels/Stories de video y Facebook Stories no se consideran cerrados sin validación específica de endpoints y flujo.
- **Assets:** ImgBB es el host actual de subida de imágenes de IG. El código aún reconoce Catbox, aunque preflight lo bloquea para producción. No se ha implementado ni validado R2/S3 como host primario/fallback. Fase 4 parcial.
- **Observabilidad:** existe estado persistente por tenant, dead-letter y CLI de consulta/liberación. No se ha verificado integración completa con watchdog de Operations y Telegram ni observabilidad uniforme de todos los publishers. Fase 5 parcial.

Pruebas focales ejecutadas en esta revisión:

`python3 -m pytest -q tests/test_social_stabilization.py tests/test_ig_stories.py tests/test_ig_carousel.py tests/test_meta_publisher.py tests/test_meta_publisher_security.py tests/test_tiktok_publisher.py tests/test_ig_scheduler_metrics_coordination.py`

**Resultado: 63 passed in 2.85s.** Esto valida los casos cubiertos, no certifica el cierre integral de Social ni comportamiento real contra Meta/TikTok.

## 4. Graphify

- Versión: `0.9.138`.
- Diagnóstico consultado: 6,919 nodos; 18,034 raw edges; 0 nodos no verificados; 0 endpoints faltantes; 0 dangling endpoints; 0 non-object edges; 13 self-loops; 322 aristas dirigidas colapsadas por compartir endpoints.
- Se consultaron callers de `publish_meta_import_slots` y se intentó desambiguar `run_once`; la segunda consulta reportó dos definiciones y requiere `Class.method` o `FILE:NAME`.
- Graphify se utilizará para cada área antes de cambios estructurales y se actualizará/diagnosticará después de esos cambios. El diagnóstico global no sustituye el análisis de cobertura, dispatch dinámico ni revisión de código.

## 5. Secuencia de trabajo propuesta

1. Construir manifiesto exacto de archivos por estado, tenant, tipo y probable unidad de trabajo; diferenciar cambios rastreados, no rastreados y eliminaciones.
2. Clasificar cada grupo como terminado, en curso, ajeno/preexistente, dato operativo, backup, generado, bloqueado o requiere decisión.
3. Revisar por prioridad los riesgos de integridad de datos y publicación, empezando por escritores/ledgers y estado/idempotencia.
4. Reconciliar documentos de pendientes con implementación y pruebas actuales; actualizar estado solo cuando exista evidencia.
5. Ejecutar pruebas por dominio, Graphify antes/después de cambios estructurales y diff-check focal.
6. Commit y push incremental únicamente de unidades propias, terminadas y verificadas; mantener fuera los cambios mezclados o ajenos.

## 6. Límites de esta revisión

No se restauraron ni borraron archivos. No se modificaron ledgers de negocio, calendarios, credenciales, timers ni publicaciones externas. No se hizo merge a Canon ni deploy. No se ejecutó una suite completa del repositorio. El inventario requiere ampliación por módulo/tenant y revisión de procedencia antes de cualquier limpieza.

## 7. Hallazgos de integridad de publicación que requieren unidad técnica propia

La inspección de código amplió el diagnóstico de Social:

- `PublishJobStore` de Instagram escribe JSON mediante temporal + `os.replace`, pero `_load()` devuelve un estado vacío cuando el JSON está corrupto o tiene forma inválida. En un estado persistente de publicación, ese fallback puede ocultar corrupción y hacer que jobs existentes parezcan nuevos. El store tampoco muestra un lock interproceso alrededor del ciclo read-modify-write.
- `IgScheduler.process_item()` llama al publisher externo antes de `record_success()`. Si el proceso cae después de que Meta acepta la publicación y antes de persistir el resultado, el siguiente ciclo puede no tener `publication_id` local y volver a intentar. No existe un estado `publishing` persistido con recuperación/reconciliación demostrada.
- `publish_meta_import_slots()` omite slots que ya aparecen en Publication Log y registra el resultado después de la llamada a Meta. La idempotencia observada depende de ese log; no se encontró en el flujo inspeccionado una reserva durable previa al POST ni reconciliación de un resultado remoto cuya respuesta se pierda.
- El estado persistente `PublishJob` está conectado al scheduler de Instagram; no hay evidencia de un store compartido que gobierne FB e IG por el mismo `slot_id`.

Estos puntos son riesgos técnicos concretos para priorizar, no prueba de que ya hayan ocurrido publicaciones duplicadas o corrupción. No se modificó el store ni el flujo de publicación en esta revisión porque la solución requiere definir un contrato de idempotencia y recuperación para ambos publishers, identificar todos los writers y añadir pruebas de fallo/crash antes de alterar la ruta productiva.

## 8. Clasificación de documentos de backlog antiguos

- `docs/PENDIENTES_GROWTH_20261012.md` se declara expresamente snapshot histórico y no debe usarse como backlog vigente. Sus tareas no se reabren por aparecer en esa lista.
- `docs/PENDIENTES_SOCIAL_2026-11-02.md` sí conserva fases sin reconciliar con implementación posterior; requiere una revisión por requisito y evidencia antes de actualizarse.
- El handoff de Universe Metrics Writers contiene hallazgos históricos ya corregidos en esta rama y propuestas que requieren seguimiento. Debe reconciliarse con los commits/archivos actuales, no copiarse íntegro como lista de pendientes.

## 9. Validación global del workspace

Se ejecutó la suite completa disponible después de la revisión inicial:

`python3 -m pytest -q`

**Resultado: 754 passed, 294 warnings, 32.48s.** Los warnings observados son deprecaciones de adaptadores/conversores de fecha de SQLite en `core/growthos-core/growthos/storage/database.py` (Python 3.12+). No se modificó ese módulo en esta fase. El resultado demuestra que la suite actual pasa en el workspace presente; no atribuye cada cambio local a esta sesión ni prueba flujos reales con servicios externos.

## 10. Revisión de las doce eliminaciones de Universe

Se compararon los blobs de HEAD con los posibles reemplazos actuales:

- `tenants/universe/config.json` → `tenants/universe/data/config.json`: contenido idéntico.
- Diez scripts/utilidades tienen una copia bajo `tenants/universe/tools/`; ocho son idénticas y dos tienen ajustes de ruta/comportamiento:
  - `harvest_comments.py` cambia resolución de raíz/tenant y apunta a `tools/reconcile_contexts.py`.
  - `reconcile_contexts.py` ajusta el cálculo de raíz al nuevo nivel de directorio.
- `assets_meme_text.csv` tiene copia ampliada en `tenants/universe/data/assets_meme_text.csv`, con nuevas filas y diferencias de transcripción; no es una copia idéntica.

La evidencia apunta a una reorganización de rutas de Universe, no a doce eliminaciones independientes. Aun así, no se ejecutó `git mv`, no se restauró nada y no se stagearon estos cambios: la migración debe verificarse contra imports, subprocess, servicios, scripts y consumidores antes de confirmar que no quedan referencias a las rutas antiguas.

## 11. Corrección segura de ruta del índice de texto de memes

La migración de `assets_meme_text.csv` a `tenants/<tenant>/data/assets_meme_text.csv` dejó un consumidor fuera de la convención: `scripts/import_meme_context.py::_asset_text_index()` solo leía la ruta legacy en la raíz del tenant. El archivo actual de Universe está en `data/`, por lo que el backfill de contextos podía no recuperar textos de ese índice.

Corrección aplicada:

- El importer ahora prefiere `data/assets_meme_text.csv` y conserva fallback a la ruta legacy para tenants antiguos.
- Se añadieron dos pruebas: preferencia por ruta canónica cuando ambas existen y fallback legacy cuando no existe `data/`.
- Pruebas: `tests/test_import_meme_context.py` — **5 passed**.
- `py_compile` y `git diff --check` focalizados: limpios.
- Graphify actualizado: **6,922 nodos, 18,041 raw edges**; diagnose: 0 unverified nodes, 0 missing/dangling endpoints y 0 non-object edges; 13 self-loops y 322 pares dirigidos colapsados. Siete archivos SQL siguen sin extraerse por falta de `tree_sitter_sql`; no se instaló dependencia.

La corrección no ejecutó backfill ni escribió `publication_contexts.json`; solo repara la resolución de la fuente para futuras ejecuciones explícitas.

### Suite completa posterior a la corrección

Después del ajuste del importer se volvió a ejecutar `python3 -m pytest -q`: **756 passed, 294 warnings, 33.32s**. Se mantienen los warnings de deprecación SQLite descritos arriba. El cambio no introdujo fallos en la suite.

## 12. Verificación de configuración y entrypoints reubicados

- `modules/identity/config.py::resolve_config_path()` soporta la ubicación histórica y `data/config.json`. Los consumidores inspeccionados (`TenantRegistry`, comentarios y CGO tracks) llaman al resolver. Universe no conserva el config legacy, por lo que no hay colisión entre dos copias en ese tenant.
- Los módulos Revenue, Leads y Monetization y `run_monetization_sync.py` comprueban explícitamente ambas ubicaciones. La ruta de configuración propia de WhatsApp (`tenants/<id>/whatsapp/config.json`) es distinta y no forma parte de esta migración.
- La búsqueda literal de rutas antiguas de los diez scripts movidos no encontró referencias en `Operations`, `scripts`, `modules`, `tests` ni `.github`. Los entrypoints documentados de comentarios usan `tenants/universe/tools/`. Graphify confirma los nodos de scripts reubicados y las conexiones internas de `reconcile_contexts.py` al importador canónico.
- Pruebas de configuración y consumidores: **152 passed en 39.92s**. `py_compile` de `tenants/universe/tools/*.py`: limpio.
- Límite: la búsqueda estática no certifica tareas privadas de cron/systemd, launch agents del usuario, ni comandos almacenados fuera del repo. No se ejecutaron scripts operativos ni se modificaron servicios/timers.

**Estado de AUD-02/AUD-03:** código y referencias versionadas del repositorio verificados; queda pendiente validar automatizaciones locales del equipo y cualquier invocación externa no versionada antes de cerrar definitivamente.

## 13. Auditoría de automatizaciones locales

Inspección read-only del usuario `universe-sent-me`:

- Crontab del usuario: solo declara `SHELL` y `PATH`; no hay tareas cron Growth OS.
- systemd user timers: `growth-os-weekly-report.timer` (martes 03:00, persistente) y `growth-os-micas-video-20261212.timer` (one-shot con fecha 12-dic-2026). Ambos aparecen enabled/active; servicios oneshot están inactive actualmente. También existe `rclone-gdrive.service` enabled/active.
- El journal confirma que la tarea de Mica se ejecutó el 12-dic-2026 y registró éxito en Facebook (`1588073816694658`) e Instagram (`17885219904663131`). Los reinicios posteriores solo registran que el timer volvió a arrancar; no muestran otra ejecución del servicio. No se deshabilitó ni modificó el timer, ya que es una unidad de sistema del usuario y el historial confirma la publicación completada.
- El timer semanal activa `scripts/run_canonical_weekly_reporting.sh`, que recopila Page Insights, intenta YouTube Analytics y construye el informe. No se ejecutó manualmente durante esta auditoría.
- No se encontraron LaunchAgents de usuario ni referencias a los diez scripts reubicados en los directorios locales inspeccionados. No hay cron jobs de sistema relacionados en `/etc/cron.d` o cron.daily/hourly.
- No se encontraron procesos de Growth OS, scheduler, comments publisher ni Meta publisher activos en la instantánea consultada.

Límite: no se inspeccionaron todos los servicios de sistema, unidades de otros usuarios, automatizaciones cloud ni paneles externos. No se tocaron timers, servicios ni logs.

## 14. Endurecimiento acotado del estado de publicación Instagram

Se corrigieron dos defectos en `modules/social/publish_state.py`:

1. El estado JSON corrupto, inválido o perteneciente a otro tenant ahora lanza `PublishStateCorruptionError` y falla cerrado. Antes se reemplazaba silenciosamente en memoria por un estado vacío, lo que podía permitir reintentar slots que ya estaban publicados. El archivo corrupto no se sobrescribe.
2. `_upsert()` ahora serializa la transacción read-modify-write mediante `exclusive_file_lock()` y vuelve a leer el estado dentro del lock, evitando que escritores concurrentes de distintos slots se sobrescriban mutuamente.

Pruebas añadidas:
- JSON corrupto no permite `is_due()` ni `record_success()` y permanece intacto.
- Rechazo de tenant ajeno y estructura de jobs inválida.
- Veinte escrituras concurrentes preservan los veinte jobs.

Pruebas focales `tests/test_social_stabilization.py`: **10 passed**. Grupo Social ampliado: **66 passed en 4.05s**. `py_compile` y diff-check focal limpios.

Graphify actualizado: **6,929 nodos, 18,069 raw edges**. Diagnose: 0 unverified nodes, 0 missing/dangling endpoints, 0 non-object edges; 13 self-loops y 323 pares dirigidos colapsados. Siete SQL no extraídos por falta de `tree_sitter_sql`; no se instaló dependencia.

### Límites de esta corrección

- El lock evita pérdida de actualizaciones del JSON, pero no reserva un job antes de la llamada externa a Meta. Dos procesos aún podrían publicar simultáneamente el mismo slot si ambos lo consideran due antes de que cualquiera registre éxito.
- Un timeout después de aceptación remota sigue siendo ambiguo; no se puede decidir automáticamente si reintentar sin reconciliar con Meta o disponer de una clave de idempotencia soportada por la API.
- Facebook `publish_meta_import_slots()` sigue dependiendo del Publication Log, que se escribe después del POST. No se modificó esa ruta porque el contrato seguro requiere estado previo y reconciliación por plataforma.
- El test de concurrencia ejecuta writers concurrentes en hilos; el lock usado es interproceso (`flock`), pero esta prueba no sustituye un test multiproceso. El intento de test con `ProcessPoolExecutor` no concluyó en el entorno y fue retirado; no se cuenta como validación.

### Suite completa después del endurecimiento del estado

`python3 -m pytest -q`: **759 passed, 294 warnings, 47.76s**. Los warnings siguen siendo las deprecaciones SQLite de `core/growthos-core/growthos/storage/database.py`; no se modificó ese módulo.

Suite completa después del claim previo: `python3 -m pytest -q` — **762 passed, 294 warnings, 59.13s**. Los warnings son las deprecaciones SQLite preexistentes en `core/growthos-core/growthos/storage/database.py`.


## 16. Claim previo para Facebook — tres rutas cubiertas

Se extendió el mecanismo de reserva durable a las tres rutas de Facebook identificadas con Graphify: `publish_meta_import_slots()`, `publish_schedule_from_dryrun()` y `publish_single_slot()`. Las tres pasan por `_publish_facebook_claimed()` antes de invocar al publisher.

- Identidad idempotente: `facebook|tenant|fecha_local|hora_local`, independiente del asset, para impedir que cambiar el archivo cree una segunda identidad del mismo slot.
- Estado compartido por tenant en `tenants/<tenant>/data/social/publish_state.json`, con `platform=Facebook`.
- Claim atómico con lock interproceso; solo un worker local puede iniciar el request del slot.
- Éxito: `published` se persiste antes de actualizar Publication Log. Si la escritura del log falla después del éxito remoto, no se libera el claim ni se repite el POST.
- Fallo local preflight o HTTP 4xx definitivo (excepto 408/429): `blocked`. Timeout, transporte, HTTP 5xx o resultado sin ID: `uncertain`, sin reintento automático.
- Tests añadidos: éxito + segundo intento omitido; timeout en cuarentena; preflight bloqueado; ocho workers concurrentes producen una sola llamada al publisher.

Pruebas focales: `tests/test_meta_publisher.py`, `tests/test_publication_context.py`, `tests/test_social_stabilization.py` — **61 passed**.

Límites: el lock protege procesos que comparten el filesystem local. No existe idempotency key remota ni reconciliador automático Graph API. `uncertain` requiere inspección externa de Meta antes de resolver/reintentar. No se ejecutaron publicaciones reales.

Validación de cierre posterior a separar el helper en `modules/social/facebook_claim.py`: suite completa **766 passed, 294 warnings, 33.71s**; `py_compile` limpio; `git -c core.whitespace=cr-at-eol diff --check` focal limpio. Graphify actualizado: **6,952 nodos, 18,183 raw edges**; diagnose 0 unverified nodes, 0 non-object edges, 0 missing/dangling endpoints; 13 self-loops y 327 directed same-endpoint collapsed edges. Siete SQL siguen sin extraerse por ausencia de `tree_sitter_sql`; no se instaló dependencia.


## 17. CLI de estado y observabilidad — hallazgo/corrección

La inspección de `scripts/social_publish_state.py` detectó que el modo texto iteraba `payload["uncertain_jobs"]` sin incluir esa clave en el payload, provocando `KeyError` al consultar el estado. Se añadió `uncertain_jobs` al payload JSON/texto y una prueba que cubre ambos modos. Pruebas focales: **14 passed** en `tests/test_social_stabilization.py`; suite completa posterior: **767 passed, 294 warnings, 33.21s**.

La observabilidad de Social todavía no está conectada al watchdog de Operations: `modules/operations/health.py` solo reconoce actualmente `comments_backlog` como workflow de negocio y `ops/services.yaml` no declara un monitor de `dead`/`blocked`/`uncertain` de Social. No se añadió automáticamente porque activar el workflow en el registro compartido podría generar notificaciones Telegram mediante los timers existentes. La implementación de un check local read-only es viable; habilitarlo en `ops/services.yaml` y activar alertas debe tratarse como una decisión de operación separada.

## 18. Fase de infraestructura de assets — decisión pendiente

El publisher Instagram soporta ImgBB y Catbox; el preflight bloquea Catbox para producción y exige ImgBB. No se encontró adaptador R2/S3 en `modules/social`. El cambio requiere elegir proveedor, bucket/endpoint, política de acceso público/URLs, retención y gestión de credenciales por tenant. No se instalaron dependencias ni se cambiaron `.env` o configuración. La implementación técnica queda preparada para después de definir el contrato del proveedor; no es seguro escogerlo unilateralmente.

## 19. Estado de formatos — cobertura verificada

- Instagram Stories de imagen: ruta `media_type=STORIES`, con contenedor, espera de estado y `media_publish`; preflight exige proporción vertical.
- Instagram Carousel: crea children `is_carousel_item=true`, container padre `media_type=CAROUSEL` y publica el padre.
- Facebook carousel equivalente: `publish_album()` sube fotos no publicadas y crea un feed post con attached_media.
- Instagram Reels: el calendario de formatos y publisher actual deben seguir verificándose contra endpoint y requisitos de vídeo; no se declara soporte completo por el nombre del formato ni por el soporte de vídeo de Facebook.
- Instagram/Facebook Stories de vídeo: permanecen fuera del alcance validado.
- No se ejecutaron pruebas contra Meta real; los tests usan mocks.

## 20. Reemplazo de política Wix — borrador Cloudflare Pages preparado

Se confirmó que la URL histórica era `https://iomarketin.wixstudio.com/universesentme/privacypolicyusm`. La página respondió HTTP 200. El contenido identifica la aplicación `Universe Publicaciones`, Meta App ID `26134666266196379`, actualización julio de 2026, contacto `galinddo@gmail.com` y referencia a Wix como proveedor actual/futuro. No se encontró referencia histórica a esta URL dentro del repositorio.

Se creó `tenants/universe/legal-site/` como borrador estático independiente y sin dependencias para Cloudflare Pages:
- `index.html`
- `privacy-policy.html`
- `terms.html`
- `data-deletion.html`
- `_redirects` conserva `/privacypolicyusm` como alias estable.
- `_headers` incluye headers básicos de seguridad.
- `README.md` y `REVIEW_NOTES.md` documentan despliegue y validaciones pendientes.

La política incorpora Meta, TikTok y Google/YouTube, así como categorías de datos observadas en las integraciones. La redacción está marcada como borrador sujeto a verificación técnica y revisión legal. No afirma que Cloudflare/R2 ya esté desplegado ni que Wix haya sido retirado.

Cloudflare: la cuenta accesible desde `.env` muestra proyectos Pages `micas-christmas-atelier`, `graent-site`, `firma-bordados-staging`; no aparece proyecto ni zona de Universe Sent Me. El listado de Workers muestra `flexi-whatsapp-webhook` y `growth-os-external-monitor`. La consulta R2 respondió 403 por falta de permiso. No se creó proyecto, bucket, dominio ni deployment.

Validación inicial: cuatro HTML parsean correctamente; rutas y redirect preparados. Falta revisar alcance de permisos, retención, almacenamiento real, datos de contacto/jurisdicción y requisitos de borrado de cada plataforma. No se cambió la URL de ninguna app ni se modificó Wix.
