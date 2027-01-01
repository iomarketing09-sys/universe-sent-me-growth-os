# Cierre de revisión de reconciliación — Universe (2027-01-01)

## Resultado ejecutivo

Se corrigieron y verificaron los dos conflictos E24 con autorización de Fernando. El reconciliador dry-run posterior no reporta discrepancias numéricas: 384 match, 0 mismatch, 183 ambiguous_observations, 155 missing_observation, 54 no_data, 16 pending y 216 presence_only (categorías excluyentes en esta salida).

## Correcciones aplicadas

| Observación | Meta ID | Snapshot E24 | Valor anterior | Valor aplicado |
|---|---|---|---:|---:|
| OBS-7EEC0D72 | 1036844829507460_122180408325072582 | SNAP-748B9742 | 0 | 51 |
| OBS-14359750 | 1036844829507460_122180435619072582 | SNAP-8C2F2AE6 | 0 | 24 |

Precondiciones verificadas: una fila por observacion_id; Meta ID exacto; snapshot E24 único, status Captured y total_interactions coincidente. E72 preexistente se conservó (57 y 30). No se cambió interacciones_totales, E72, snapshots, Publication Log ni Hypothesis Bank.

Escritura: lock interproceso, compare-and-swap sobre hash de origen, copia de seguridad y atomic replace. Verificación posterior por relectura: PASS.

- Backup: tenants/universe/experiment_log.pre_e24_repair_20270101T222320Z.csv
- SHA-256 anterior: c8613e82e6e4bcb256749b8647ec8ca0929dc5999d20e862fc1b8d3e3850a92f
- SHA-256 posterior: 0f787eb4b0f628158478534dc7a22595b5baae07de15b64a9c9cc3a380d60217

## Clasificación de los 1,008 hallazgos

Se conservaron los 1,008 findings originales como evidencia inmutable y se agregaron 1,008 eventos decision. Dos eventos application documentan las correcciones anteriores.

| Clasificación | Hallazgos | Decisión | Tratamiento |
|---|---:|---|---|
| match | 382 originales; 384 tras reparación | approved | Coincidencia, sin otra escritura |
| mismatch | 2 originales; 0 tras reparación | approved | Reparados y verificados |
| ambiguous | 183 | deferred | 61 identidades Facebook, dos observaciones por identidad y tres ventanas; no fusionar ni borrar |
| missing_observation | 155 | deferred | 76 identidades: 58 cruzan con una fila de Publication Log; no crear observaciones automáticamente |
| no_data | 54 | deferred | 27 identidades; No_Data no equivale a cero |
| pending | 16 | deferred | 11 identidades; sin valor capturado |
| presence_only | 216 | approved | E0 solo confirma presencia; no tiene comparación numérica con Experiment Log |

En los 183 ambiguos, 60 de las 61 identidades cruzan con 103 filas del Publication Log; una identidad no tiene cruce. La evidencia no justifica borrar la observación corta ni consolidar automáticamente las métricas. Los 155 missing se mantienen pendientes: que 58 identidades tengan fila de publicación no autoriza crear observaciones retrospectivas.

Totales de decisiones: 600 approved y 408 deferred. Todos los 1,008 findings tienen una decisión explícita. No se registraron como aplicadas las decisiones que solo clasifican o difieren; hay exactamente dos aplicaciones.

## Ledger append-only

- Ruta: tenants/universe/reconciliation/snapshot_observation_events.jsonl
- 1,008 findings + 1,008 decisions + 2 applications = 2,018 eventos.
- event_id únicos y validación de lectura completada.
- SHA-256: 791de720de2ce5e8e0c4d10eaf018a436d9711bcd84f69b90bac25bf7f0e548e

## Verificación

- Dry-run posterior: 1,296 snapshots y 418 observaciones; 1,008 grupos.
- Pruebas focales: 29 passed (reconciliation ledger, experiment log sync y snapshot reconciliation).
- Diff-check focal: limpio.
- Fuentes preservadas:
  - metrics_snapshot_log.csv: 6e002d566c7709ac33e73491ec9779a3bc27cdb0307860f529fcc98123e808da
  - publication_log_week2.csv: 7fba53f82a407c054db7df5ca96884b1e3efe6a08422f1cf8cf38ff20df5108b
  - hypothesis_bank.csv: d8ab2b2fb25938a33a21e0ed0fac80fe26d05b33cc866fef83a75ce5a8e379d7
- No se hizo dedupe, backfill, sync con Meta, publicación, cambio de hipótesis, overlay ni conexión del ledger a consumidores.
- No commit, push ni deploy.

## Estado de cierre y pendientes conocidos

La reparación E24 autorizada está cerrada. La conciliación tiene clasificación y decisión para los 1,008 hallazgos, pero 408 permanecen diferidos por falta de evidencia suficiente o por ausencia de datos. Por tanto, no se debe declarar que los 1,008 registros históricos están corregidos ni que el sistema de reconciliación ya está integrado a los consumidores.

Para cerrar esos 408 casos se requiere evidencia nueva o revisión individual: resolver 61 identidades ambiguas sin fusionar a ciegas, decidir si se deben crear observaciones para 76 identidades sin registro, y esperar/recuperar evidencia válida para No_Data/Pending. El ledger append-only permanece como auditoría aislada.
