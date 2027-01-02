# Capa append-only de reconciliación — contrato v1

**Estado:** implementada y aislada; no conectada a consumidores canónicos.

## Ubicación

- Implementación: `modules/intelligence/reconciliation_ledger.py`
- Pruebas: `tests/test_reconciliation_ledger.py`
- Ruta de datos por tenant (se crea solo al primer evento): `tenants/<tenant>/reconciliation/snapshot_observation_events.jsonl`

## Contrato

- Un JSON por línea; cada evento es inmutable y se agrega al final.
- Tipos: `finding`, `decision`, `application`.
- Estados de decisión: `unreviewed`, `approved`, `rejected`, `deferred`, `applied`, `superseded`.
- Cada evento conserva identidad canónica, plataforma, ventana, IDs fuente, hashes de evidencia, datos propuestos y campos de revisión que el llamador proporcione.
- `event_id` determinístico basado en el contenido estable. Un reintento idéntico no duplica eventos.
- Escrituras serializadas con `exclusive_file_lock()`, append con `O_APPEND`, flush y `fsync`.
- Si el archivo existente contiene una línea corrupta, el writer falla cerrado y no agrega datos.
- Los eventos `finding` comienzan como `unreviewed`; un evento `application` exige estado explícito `applied`.

## Límites deliberados

- No importa, llama ni modifica `experiment_log.csv`, `metrics_snapshot_log.csv`, `publication_log_week2.csv` o `hypothesis_bank.csv`.
- No se conecta a `load_experiment_log()`, `measurement_coverage()`, captura de métricas ni CGO.
- No ejecuta el reconciliador dry-run ni importa automáticamente sus CSV/JSON.
- No decide si un hallazgo está aprobado ni verifica por sí mismo la validez semántica de métricas. El llamador debe aportar evidencia y hashes.
- Registrar un evento `application` no ejecuta una reparación: es un registro de auditoría, no un writer de ledgers canónicos.
- El lock protege procesos que respetan este contrato. No controla ediciones manuales ni procesos externos que ignoren el lock.

## API

- `get_reconciliation_ledger_path(tenant_id, base_path=None)`
- `append_reconciliation_event(tenant_id, event, base_path=None)`
- `read_reconciliation_events(tenant_id, base_path=None)`

## Próximo gate

Antes de usarla en datos reales, definir y revisar el mapeo de cada hallazgo dry-run al esquema de evento, verificar los hashes fuente al momento de registrar y aprobar explícitamente qué casos se incorporan. No activar overlay ni modificar los consumidores sin otra decisión.


## Carga inicial de hallazgos — 2027-01-01

- Se materializaron los 1,008 grupos del CSV dry-run como eventos `finding` en `tenants/universe/reconciliation/snapshot_observation_events.jsonl`.
- Distribución: 382 `match`, 2 `mismatch`, 183 `ambiguous`, 155 `missing_observation`, 54 `no_data`, 16 `pending`, 216 `presence_only`.
- Todos los eventos conservan `decision_status=unreviewed`; no se crearon eventos `decision` ni `application`.
- Cada evento guarda plataforma, identidad normalizada, ventana, snapshot IDs, aliases, observation IDs, valores/estados, timestamps, motivo y hashes SHA-256 de las fuentes.
- El CSV de origen se regeneró en un directorio temporal desde las fuentes actuales y resultó byte a byte idéntico al artefacto versionado; la carga usó ese CSV verificado.
- La operación es idempotente: reintentos con el mismo contenido conservan el mismo event_id y no duplican eventos.
- Hash SHA-256 del ledger inicial: `55a01cd8a4a61d7c23d46e2d2824f724765fc53e17433fdb2f62ec95974c8f3a`.
- No se aplicó ninguna reparación ni se conectó el ledger a consumidores. Los 183 ambiguos y los 2 mismatches permanecen sin resolver.
