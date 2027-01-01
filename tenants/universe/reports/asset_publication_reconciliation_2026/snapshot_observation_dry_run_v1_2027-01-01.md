# Conciliación dry-run de snapshots y Experiment Log — 2027-01-01

## Alcance y seguridad

Ejecución exclusivamente read-only para Universe. Se compararon snapshots estándar E0/E24/E72 con observaciones del Experiment Log activo por plataforma e identidad normalizada. Facebook admite alias corto/compuesto; otras plataformas conservan identidad literal.

No se ejecutó sync_observation(), backfill, migración, dedupe ni reparación. No se eligió el máximo entre alias, no se fusionaron observaciones y no se escribieron los dos ledgers fuente.

## Fuentes

- tenants/universe/metrics/metrics_snapshot_log.csv: 1,296 filas leídas.
- tenants/universe/experiment_log.csv: 418 filas leídas.
- Resultado detallado: snapshot_observation_dry_run_v1_2027-01-01.csv.
- Resumen reproducible: snapshot_observation_dry_run_v1_2027-01-01_summary.json.
- Constructor read-only: reconcile_snapshot_observations_dry_run.py.

## Resultado

Se generaron 1,008 grupos plataforma + identidad normalizada + ventana estándar:

| Clasificación | Grupos | Lectura |
|---|---:|---|
| match | 382 | E24/E72 capturado coincide con el campo de ventana de una observación única |
| metric_mismatch | 2 | E24 capturado difiere de la observación única |
| ambiguous_observations | 183 | Más de una observación coincide; no se comparó ni eligió una |
| missing_observation | 155 | No existe observación coincidente |
| no_data | 54 | Estado No_Data; no se interpreta como cero |
| pending | 16 | Pendiente; sin comparación numérica |
| presence_only | 216 | E0; Experiment Log no tiene campo E0, por lo que solo se verifica presencia |

No hubo grupos Failed en esta ejecución. Las categorías corresponden a grupos, no a filas fuente.

### Dos discrepancias únicas E24

- Facebook 122180408325072582: snapshot Captured = 51; observación OBS-7EEC0D72 = 0.
- Facebook 122180435619072582: snapshot Captured = 24; observación OBS-14359750 = 0.

En ambos casos, el snapshot se capturó antes del updated_at de la observación. Esto confirma la discrepancia entre los valores actuales, pero no identifica por sí solo qué ruta o ejecución produjo el cero. No se repararon.

### Ambigüedad histórica

Los 183 grupos ambiguos representan identidades con más de una observación candidata; una identidad ambigua puede repetirse en E0, E24 y E72. Esos grupos no se usan para inferir coincidencia ni discrepancia cuantitativa. Esto explica por qué el dry-run solo clasifica dos mismatches únicos aunque el seguimiento anterior hubiera identificado diez casos E24 con valores discrepantes: los restantes no son resolubles sin elegir entre observaciones duplicadas.

## Reglas de interpretación

- Solo se comparan métricas numéricas cuando el snapshot está Captured y existe exactamente una observación.
- No_Data, Pending y Failed nunca se convierten en cero.
- E0 es presencia solamente: interacciones_totales no se trata como equivalente a E0.
- E24 se compara con interacciones_24h; E72 con interacciones_72h.
- El valor de snapshot comparado es total_interactions; no se equipara con lifetime ni se usa para sobrescribir interacciones_totales.
- La salida conserva snapshot IDs, alias, observation IDs, estados y timestamps para revisión.

## Validación

- Pruebas nuevas: 3 passed.
- py_compile: limpio.
- Graphify actualizado: 6,895 nodos, 17,954 raw edges.
- graphify diagnose multigraph --json: 0 unverified nodes, 0 missing/dangling endpoints, 0 non-object edges; 13 self-loops y 322 directed same-endpoint collapsed edges.
- Siete archivos SQL siguen sin extracción por ausencia de tree_sitter_sql; no se instaló ninguna dependencia.
- SHA-256 de fuentes, antes/después:
  - Metrics Snapshot Log: 6e002d566c7709ac33e73491ec9779a3bc27cdb0307860f529fcc98123e808da
  - Experiment Log: 30e415b3a1997788843d55fff07e8fed4d7f270270f495045ab581fb9bb0d232

## Siguiente gate

El dry-run está preparado y validado. La siguiente etapa sería diseñar una reparación idempotente y auditable para los dos mismatches únicos y una política de resolución para las 183 identidades ambiguas. No debe ejecutarse sobre fuentes canónicas sin una decisión específica de Fernando. También requiere decidir si la resolución será una nueva capa append-only de reconciliación o una actualización directa del Experiment Log; no se ha elegido ninguna alternativa.
