# Comparación técnica: reconciliación append-only vs actualización directa — 2027-01-01

## 1. Decisión que se está evaluando

Comparar dos mecanismos para resolver discrepancias entre `metrics_snapshot_log.csv` y `experiment_log.csv`, sin alterar todavía ninguno de esos ledgers:

- **A — Capa append-only:** conservar las filas fuente y registrar por separado cada hallazgo, propuesta, decisión y aplicación.
- **B — Actualización directa:** corregir los campos de la observación canónica en `experiment_log.csv`, conservando evidencia de auditoría en un artefacto auxiliar.

Esta comparación es de diseño. No se implementó ninguna reparación, no se cambió ningún consumidor y no se modificaron ledgers canónicos.

## 2. Evidencia de partida

El dry-run anterior leyó 1,296 snapshots y 418 observaciones y generó 1,008 grupos estándar:

- 382 coincidencias.
- 2 discrepancias cuantitativas con una sola observación candidata.
- 183 grupos con más de una observación candidata.
- 155 grupos sin observación coincidente.
- 54 grupos `No_Data`.
- 16 grupos `Pending`.
- 216 grupos E0 clasificados solo por presencia.

Los dos mismatches E24 son Facebook `122180408325072582` (snapshot 51 vs observación 0) y `122180435619072582` (snapshot 24 vs observación 0). No se ha demostrado qué ejecución produjo los ceros. Los 183 grupos ambiguos no pueden resolverse escogiendo una fila por orden, fecha o máximo. Los 155 sin observación no deben convertirse automáticamente en nuevas observaciones: ausencia de match no prueba que la publicación sea válida ni que deba importarse.

## 3. Comparación

| Criterio | A. Capa append-only | B. Actualización directa |
|---|---|---|
| Preservación de evidencia original | Máxima: las filas fuente permanecen intactas | Depende de un snapshot/backup exacto previo; el CSV canónico cambia |
| Reversibilidad | Alta: se invalida/revoca una resolución sin borrar el historial | Media: exige restaurar el valor anterior y resolver cambios posteriores |
| Compatibilidad con consumidores actuales | Alta mientras la capa no se active como overlay | Inmediata: los consumidores que leen el Experiment Log ven el valor corregido |
| Riesgo de afectar métricas/hipótesis | Bajo si los consumidores ignoran la capa hasta aprobación | Alto: `measurement_coverage`, revisión de hipótesis, reportes y consultas pueden cambiar |
| Ambigüedades | Permite registrar múltiples candidatos y mantener `unresolved` | No debe tocarse hasta resolver identidad con evidencia; una mala elección contamina el registro canónico |
| Trazabilidad | Natural: eventos y decisiones separados, append-only | Requiere auditoría lateral obligatoria con before/after y evidencia |
| Concurrencia | Un writer append-only con lock/ID idempotente; no compite por reescribir el CSV activo | Debe coordinar todos los escritores y lectores del CSV, lock read-modify-write y replace atómico |
| Idempotencia | Clave estable por identidad/ventana/tipo de hallazgo y hash de evidencia | Requiere compare-and-swap del valor esperado y no volver a aplicar una corrección ya hecha |
| Complejidad inicial | Media: esquema, validador, estados y visor/consulta | Media-alta: control de escritura, respaldo, rollback y pruebas de regresión |
| Complejidad operativa a largo plazo | Aumenta si los consumidores necesitan overlay; hay que definir precedencia | Menor para lecturas ordinarias, pero mayor riesgo y costo de auditoría |
| Fuente de verdad | El ledger original más un registro de resoluciones aprobadas; exige contrato explícito | El Experiment Log corregido se vuelve la vista canónica, con auditoría auxiliar |
| Mejor uso | Auditoría histórica, disputas, casos ambiguos y transición gradual | Correcciones confirmadas, simples y con consumidor que necesita valor canónico actualizado |

## 4. Hallazgos de arquitectura que afectan la alternativa B

Graphify y el código identifican:

- `run_capture_cycle()` en `metrics_snapshot.py` invoca `sync_observation()`.
- `sync_observation()` carga observaciones, actualiza valores E24/E72 mediante `max(valor_existente, valor_recibido)` y llama a `save_experiment_log()`.
- `save_experiment_log()` es también usado por `append_observation()`, `sync_platform_observation()`, `update_observation()`, `link_observation_to_hypothesis()` y la consolidación legacy.
- `load_experiment_log()` tiene consumidores adicionales, incluido `measurement_coverage.py`.
- La implementación inspeccionada de `save_experiment_log()` abre el CSV en modo escritura y reescribe el contenido. No se observó en esa función el contrato `exclusive_file_lock` + escritura atómica que sí se implementó para los ledgers de snapshots y publicación.

Por tanto, B no debería consistir en editar dos celdas y guardar. Antes de cualquier actualización directa habría que cerrar el riesgo de escrituras concurrentes y pérdida de filas, migrar de forma controlada el writer a lock + reread + atomic replace, y probar todos sus callers. Además, una corrección directa de E24 podría volver a ser sobreescrita o preservada incorrectamente por el `max()` de `sync_observation()` si la fuente entrante no se distingue de una reparación aprobada. El contrato de reconciliación debe ser explícito y separado de la sincronización ordinaria.

En A, el append-only no elimina el problema de concurrencia si se comparte un único archivo: el nuevo ledger necesitaría también lock, append seguro/atomicidad, ID determinístico y validación de duplicados. Su ventaja es el aislamiento respecto de los consumidores existentes.

## 5. Diseño mínimo recomendado para A

Una fila por decisión de reconciliación, no una fila por snapshot repetido. Campos mínimos:

- `reconciliation_id` determinístico.
- `tenant`, `platform`, `canonical_identity`, `window`.
- `snapshot_ids`, `publication_aliases`, `observation_ids`.
- `snapshot_status`, `snapshot_metric`, `observation_field`, `observed_value`.
- `comparison_status`: `match`, `mismatch`, `ambiguous`, `missing_observation`, `no_data`, `pending`, `failed`, `presence_only`.
- `proposed_action`, `decision_status`: `unreviewed`, `approved`, `rejected`, `deferred`, `applied`, `superseded`.
- `evidence_hash`, `source_hashes`, `detected_at`, `reviewer`, `reviewed_at`, `decision_note`.
- `previous_value`, `proposed_value`, `applied_value` solo cuando corresponda; nunca rellenar por inferencia.

Reglas:

1. El constructor genera hallazgos; no cambia estados a `approved` ni `applied`.
2. `No_Data`, `Pending` y `Failed` nunca se convierten en cero.
3. E0 no se compara con `interacciones_totales`.
4. Más de una observación candidata mantiene el caso `ambiguous`; no se elige por timestamp, orden, ID corto ni máximo.
5. `missing_observation` no autoriza crear filas nuevas.
6. La capa no se incorpora a `load_experiment_log()` ni a `measurement_coverage()` hasta que exista un contrato de overlay aprobado.
7. Cada decisión y aplicación debe apuntar a hashes exactos de snapshots y observaciones que se revisaron.

## 6. Diseño mínimo requerido para B

Si posteriormente se elige la actualización directa:

1. Crear un backup versionado/hash del ledger y verificar su restauración en entorno temporal.
2. Añadir lock común y escritura atómica a `save_experiment_log()`; mantener el lock desde reread hasta replace. Auditar todos los callers y evitar que una caché antigua sobrescriba filas concurrentes.
3. Aplicar cambios solo con una instrucción explícita aprobada, identidad única, estado Captured, ventana exacta y valor actual igual al valor esperado del plan (compare-and-swap).
4. Registrar before/after, observation_id, snapshot_id, source hashes, decisión, reviewer y timestamp en auditoría append-only.
5. Rechazar la operación si el valor actual cambió desde el dry-run, si aparecen candidatos nuevos, si la identidad tiene alias no contemplados o si el estado de snapshot ya no es Captured.
6. No actualizar `interacciones_totales` a partir de E24/E72. No modificar hypothesis bank, veredictos, enlaces de hipótesis ni estado editorial como efecto colateral.
7. Después de aplicar, volver a ejecutar el reconciliador y todos los consumidores/tests afectados; comparar hashes y filas antes/después.

## 7. Aplicación a los hallazgos actuales

- **Dos mismatches únicos E24:** aptos para revisión individual. No se autoriza aún corregir el valor. La discrepancia no prueba por sí sola que el snapshot sea la verdad definitiva ni que la observación sea errónea.
- **183 grupos ambiguos:** no aptos para actualización directa. Requieren una política de identidad y evidencia adicional. A puede registrar el conflicto sin resolverlo.
- **155 sin observación:** mantener como ausencia de vínculo; no crear filas automáticamente.
- **No_Data/Pending:** conservar el estado y no producir valor numérico.
- **382 matches:** no necesitan reparación; son controles positivos para regresión.

## 8. Recomendación técnica

Adoptar A como primera capa de auditoría y decisión, manteniéndola aislada de los consumidores canónicos. No convertirla automáticamente en overlay ni proyectar valores sobre Experiment Log. Una vez que un caso tenga identidad única, evidencia suficiente y aprobación explícita, se puede decidir individualmente si su resolución permanece como capa append-only o se materializa mediante B.

Esto separa tres actos que no deben confundirse: detectar una discrepancia, aprobar una resolución y modificar el dato consumido por el sistema. Para el lote actual, no hay evidencia suficiente para resolver automáticamente los 183 ambiguos ni para corregir en bloque los dos mismatches.

## 9. Estado de ejecución

Solo se realizó investigación y diseño. No se modificaron `metrics_snapshot_log.csv`, `experiment_log.csv`, `hypothesis_bank.csv`, `publication_log_week2.csv` ni consumidores. No se ejecutaron backfills, syncs, migraciones ni reparaciones. No se hizo commit, push o deploy.
