# Módulo `social`

Ciclo de publicación en Instagram y Facebook: programación por calendario,
publicación, registro de publicaciones y lectura de métricas orgánicas.

## Estructura

```
modules/social/
├── __init__.py              API pública
├── ig_scheduler.py          Programador multi-tenant + guard de reuse
├── ig_publisher.py          Publicación en Instagram
├── meta_publisher.py        Publicación en Facebook (dry-run por defecto)
├── meta_graph.py            Lectura de métricas orgánicas
├── publication_tracker.py   Estado de publicaciones desde CSV
└── publisher.py             Publicación pendiente simple
```

La publicación está desactivada por defecto. `MetaPublisher` arranca en
`dry_run=True` y `IgScheduler` solo publica lo que ya está en la fecha/hora del
calendario del tenant.

## Estabilización de publicación

`IgScheduler` mantiene un estado por tenant en
`tenants/<id>/data/social/publish_state.json`. Cada slot tiene una clave
idempotente (`instagram|tenant|fecha|hora|asset`) y registra intentos, último
error, próximo reintento y estado terminal.

Los errores que se pueden reintentar de forma segura usan backoff exponencial:
15, 30, 60, 120 y 240 minutos. Después de 5 intentos el job pasa a `dead` y se
agrega a `tenants/<id>/data/social/dead_letter.jsonl`. Un error permanente de
preflight queda en `blocked` y no se reintenta hasta liberarlo manualmente.

Antes de llamar al publisher externo, el scheduler reclama atómicamente el slot
(`publishing`) bajo lock interproceso. Solo un worker puede obtener el claim.
El claim tiene un lease de 60 minutos. Si el proceso desaparece y el lease vence,
el job pasa a `uncertain`: Meta pudo haber aceptado la publicación antes de la
caída. Los errores lanzados durante el flujo externo también quedan en
`uncertain`, sin reintento automático. Esto prioriza evitar duplicados sobre
reintentar a ciegas.

`uncertain` requiere reconciliación humana/externa antes de decidir si se marca
como publicado o se vuelve a poner en cola. No usar `--release-dead` ni
`--release-blocked` para resolver estos casos: esos comandos no liberan
`uncertain`. El estado se muestra con `python3 scripts/social_publish_state.py
--tenant <tenant> --json`, incluyendo `uncertain_jobs`.

El claim previo también cubre las tres rutas de Facebook: `publish_meta_import_slots()`,
`publish_schedule_from_dryrun()` y `publish_single_slot()`. La identidad Facebook
es `tenant + fecha/hora local`; cambiar el asset no crea una segunda identidad
para el mismo slot. El estado se guarda en el mismo `publish_state.json` por tenant,
con `platform=Facebook`.

Una respuesta HTTP 4xx definitiva (salvo 408/429) o un fallo local de preflight
queda en `blocked`. Un timeout, error de transporte, HTTP 5xx o resultado sin ID
queda en `uncertain`, sin reintento automático. El éxito se persiste en el estado
antes de actualizar `publication_log_week2.csv`; si falla la escritura del log,
el estado evita repetir el POST y el error local queda registrado en la respuesta.

**Límite residual:** el claim serializa workers locales que comparten el mismo
filesystem y lock; no implementa una clave de idempotencia remota de Meta ni
reconcilia automáticamente un timeout contra Graph API. Los slots `uncertain`
requieren revisar Meta y resolverlos explícitamente antes de reintentar.

```bash
# Preflight local de todos los slots del tenant
python3 scripts/social_preflight.py --tenant flexi

# Validar también permisos de publicación contra Meta
python3 scripts/social_preflight.py --tenant flexi --remote

# Ver estado, reintentos y cuarentena
python3 scripts/social_publish_state.py --tenant flexi

# Liberar jobs después de corregir asset, formato o credenciales
python3 scripts/social_publish_state.py --tenant flexi --release-dead
python3 scripts/social_publish_state.py --tenant flexi --release-blocked
```

El preflight valida credenciales, `IMAGE_HOST`, formato soportado, existencia
del asset, peso, formato de imagen y relación de aspecto de feed. `catbox` queda
bloqueado para producción; los tenants actuales usan `imgbb`.

### Resolución de assets multi-tenant

La búsqueda de assets de Instagram, Facebook y el preflight comparte
`modules.identity.asset_paths`. Las raíces se declaran por tenant en
`data/config.json` dentro de `social.asset_roots`, agrupadas por propósito
(`new`, `reuse`, `published`). Las rutas relativas se resuelven contra el repo y
contra la raíz Google Drive configurada en `GROWTH_OS_DRIVE_ROOT` (o
`GOOGLE_DRIVE_ROOT`); por defecto se usa `~/GoogleDrive`. Se conserva
`tenants/<id>/assets` y el campo histórico `assets_root` como compatibilidad.
El Planner usa las mismas raíces `new` y `reuse`, evitando que selección y
publicación consulten inventarios distintos.

## Guard de reuse: dos políticas

`IgScheduler.historical_reuse_report(asset, tenant_id=...)` decide si un activo
puede volver a publicarse. El dictamen incluye `status`, `reason` y
`asset_ref`, para que el log explique el porqué y no solo un booleano.

| Tipo de tenant | `tenant_type` | Regla |
| --- | --- | --- |
| Contenido | otros valores | Ventana de 30 días sobre el histórico del tenant |
| Producto físico | `physical_cro`, `retail`, `ecommerce_product` | `REUSE_NOT_APPLICABLE`: manda el inventario |

Estados posibles: `BLOCKED`, `ALLOWED`, `UNKNOWN`, `NOT_APPLICABLE`.

```python
from modules.social import IgScheduler

scheduler = IgScheduler(["universe", "flexi"])
scheduler.historical_reuse_report("123456 - Kael.png", tenant_id="universe")
scheduler.historical_reuse_report("142801 - Isaura.png", tenant_id="flexi")
```

### Contenido (ventana de 30 días)

La referencia del activo se extrae del nombre del archivo (`"123456 - Kael.png"`
→ `"123456"`). Se busca en la cola de reutilización del **tenant correcto**
(`tenants/<id>/historical/metrics/cola_reutilizacion_*.csv`). Si no hay fila, o
la fecha no es válida, el estado es `UNKNOWN` y la publicación **no se bloquea**:
el guard informa, no inventa historial.

### Producto físico (inventario)

Para tenants de producto no aplica la ventana: un mismo modelo puede volver a
publicarse. En su lugar se consulta `config.ads.approved_models`:

- `IN_INVENTORY` — modelo cargado en la config.
- `NOT_IN_INVENTORY` — no está cargado.
- `INVENTORY_UNKNOWN` — el tenant no tiene inventario declarado.

**Importante:** `approved_models` es una lista **parcial** (modelos que la
sucursal ya cargó), no un inventario completo. Un `NOT_IN_INVENTORY` significa
"no lo tengo declarado", no "no existe en sucursal". Para Flexi el inventario
real sigue pendiente como insumo de negocio.

## Instagram Stories (imagen)

El calendario de Instagram admite Post Type=STORY (o STORIES) para publicar
una imagen como Story cuando vence el slot. El scheduler reutiliza el mismo
flujo multi-tenant, preflight, guard de reuse, estado persistente, reintentos y
registro de publicación. La imagen debe ser vertical, en rango 9:16 a 4:5.
El publisher usa media_type=STORIES para crear el contenedor y después lo
publica con /{ig-user-id}/media_publish.

Ejemplo de fila en meta_import.csv:

| Media URL | Caption | Post Type | Date (YYYY-MM-DD) | Time (HH:MM, 24h) |
| --- | --- | --- | --- | --- |
| story.jpg | (no se usa en Stories) | STORY | 2026-11-20 | 19:30 |

Esta primera versión automatiza Stories de imagen para Instagram. Stories de
video y publicación de Stories de Facebook quedan fuera de alcance hasta
validar sus requisitos y endpoints oficiales específicos. La programación se
ejecuta desde el cron de Growth OS al llegar la hora del slot; no es una
programación nativa anticipada en Meta.

## Facebook: álbum multi-imagen (carrusel)

Facebook no tiene endpoint de carrusel para páginas: el equivalente es un álbum.
`MetaPublisher.publish_album()` es la ruta oficial; no armar el flujo a mano.

```python
from modules.social import MetaPublisher

publisher = MetaPublisher(page_id=PAGE_ID, access_token=PAGE_TOKEN, dry_run=False)
result = publisher.publish_album(
    image_paths=["01.jpg", "02.jpg", "03.jpg"],          # 2 a 10, en orden
    caption="Texto del post",
    scheduled_publish_time="2026-11-04T16:00:00+00:00",  # siempre UTC
)
```

- Paso 1: sube cada foto a `/{PAGE_ID}/photos` con `published=false` y
  `temporary=false`, para que no expire a las 24 h.
- Paso 2: crea el post en `/{PAGE_ID}/feed` con `attached_media[i]`,
  `published=false` y `unpublished_content_type=SCHEDULED`.
- `result.raw_response["photo_ids"]` devuelve los IDs subidos.
- Verificación: `GET /{post_id}?fields=is_published,scheduled_publish_time`.
- En `dry_run` valida el conteo (2–10) y devuelve `mock_album_*` sin red.

### Programar un slot del calendario (solo Facebook)

`publish_meta_import_slots()` lee `meta_import.csv`, filtra por fecha y
despacha `PHOTO`, `CAROUSEL`, `REEL`/`VIDEO` y `TEXT`. Omite los slots ya
registrados como `scheduled`/`published`/`deleted` en `publication_log*.csv`.
Un slot eliminado es terminal y no se vuelve a programar automáticamente; para
reemplazarlo debe editarse explícitamente el calendario con otro asset. Repetir
el comando no duplica publicaciones ni restaura eliminadas.

Con `--since`/`--until` el modo toca **solo Facebook**, porque Instagram no
programa por API: sus slots los publica el cron de `ig_scheduler` al vencer la
hora.

```bash
# Solo los slots del 4 de noviembre
python3 -m modules.cgo --mode meta_publishing --tenant micas-art-deco \
  --publish --since 2026-11-04 --until 2026-11-04
```

### Conciliación automática de Facebook

El ciclo existente `scripts/run_intelligence_cycle.py` ejecuta la conciliación
para Universe cada 30 minutos, dentro del timer de Intelligence ya instalado.
No se crea un timer adicional ni se vuelve a publicar contenido. El reconciler
consulta únicamente filas Facebook `scheduled` con IDs Meta válidos y actualiza
el Publication Log solo cuando Graph API confirma el mismo ID, `is_published=true`
y un `created_time` válido. Las respuestas ambiguas o los errores quedan sin
mutación para revisión; no se reintentan publicaciones ni se alteran estados
`unverified`/`deleted`. Si no hay slots `scheduled`, no necesita credenciales ni
realiza llamadas externas.

Para IDs numéricos cortos del ledger, el reconciler construye el Page Post ID
`<FB_PAGE_ID>_<post_id>` usando el Page ID del tenant; valida que coincida con
`meta.page_id` y que los IDs compuestos existentes pertenezcan a esa misma Page.
Las credenciales se leen exclusivamente del `.env` del tenant: no hay fallback
a `.env` del repositorio ni al entorno del proceso. Errores de Graph API conservan
el código y el mensaje para distinguir permisos de una confirmación real; un error
10 no se interpreta como publicación, borrado ni fallo definitivo.

La captura de métricas ocurre antes de esta conciliación en el ciclo actual;
una publicación que cambie a `published` será elegible para sus ventanas de
medición en la siguiente ejecución de Intelligence.

## Contexto de publicación

Toda publicación real escribe su contexto en
`tenants/<id>/publication_contexts.json` mediante
`modules.intelligence.publication_context.record_publication()`. Ese JSON es la
fuente única para análisis y respuestas a comentarios; no se mantiene un ledger
paralelo.

- `IgScheduler.process_item()` lo escribe después del publish real de
  Instagram.
- `record_scheduled_publication()` lo escribe para Facebook, tanto en el lote
  como en `publish_single_slot()`.
- Es idempotente por `publication_id`. Si el post ya tiene alias corto y largo,
  actualiza ambos y conserva `visual_context` y demás campos ricos existentes.
- Si la fila ya está en `publication_log_week2.csv` pero falta el contexto,
  vuelve a intentar la escritura para repararlo sin duplicar el log.
- `character` y `meme_text` se derivan del nombre del asset; si falta el chiste,
  se usa `assets_meme_text.csv`. El escritor nunca abre imágenes.
- Un fallo al guardar contexto se registra como warning y no revierte ni bloquea
  la publicación.

## Uso

### Host de imágenes para Instagram

La API de Instagram exige una URL pública, no un archivo local. El publisher
sube la imagen al host indicado por `IMAGE_HOST` en `tenants/<id>/.env`:

| `IMAGE_HOST` | Requiere | Notas |
| --- | --- | --- |
| `imgbb` (default) | `IMGBB_API_KEY` | ImgBB puede bloquear redes con error 103 |
| `catbox` | nada | `catbox.moe`, gratuito, sin cuenta |

```bash
# tenants/flexi/.env
FB_PAGE_ID=...
META_ACCESS_TOKEN=...
IMAGE_HOST=catbox
```

Si `IMAGE_HOST` no se declara, se mantiene `imgbb` y se exige su key.

## Uso

```bash
# Una pasada para todos los tenants con calendario
python3 -m modules.social.ig_scheduler

# Solo un tenant
python3 -m modules.social.ig_scheduler --tenant flexi
```

El resultado de `run_once()` separa `published`, `failed`, `skipped_future` y
`blocked`, ambos en total y por tenant.


## TikTok Inbox Upload

`TikTokPublisher` es el adaptador multi-tenant para transferir MP4 al Inbox de TikTok mediante Content Posting API. No publica el video: la persona responsable debe completar caption/audio y confirmar la publicación desde TikTok. Direct Post no está implementado.

- La configuración se resuelve desde `tenants/<id>/config.json` o `data/config.json`.
- El token se obtiene de `TIKTOK_TOKEN_FILE` en el `.env` del tenant, de `config.tiktok.token_file`, o del archivo histórico compartido únicamente cuando su campo `brand` coincide exactamente con la identidad del tenant. El fallback `TIKTOK_ACCESS_TOKEN` solo se admite desde el `.env` del mismo tenant (compatibilidad Bam).
- Si el token declara `brand`, debe coincidir con el tenant; si declara scopes, debe incluir `video.upload`. No se utiliza el token de otro tenant como fallback.
- `dry_run=True` es el default y no realiza llamadas de red. La carga real requiere invocar explícitamente `upload_inbox(..., dry_run=False)`.
- El `publish_id` y el estado de transferencia se registran en `tenants/<id>/data/social/tiktok_uploads.jsonl`; ese estado no equivale a una publicación confirmada.

CLI CGO (dry-run por defecto):

```bash
python3 -m modules.cgo --mode tiktok_publishing --tenant universe --file /ruta/video.mp4
```

Para transferir realmente a Inbox se requiere `--publish`; esto no completa la publicación en TikTok:

```bash
python3 -m modules.cgo --mode tiktok_publishing --tenant universe --file /ruta/video.mp4 --publish
```
