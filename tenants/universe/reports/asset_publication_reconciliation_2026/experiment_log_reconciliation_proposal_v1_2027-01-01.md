# Propuesta v1 — conciliación segura del Experiment Log

**Fecha:** 2027-01-01
**Tenant:** universe
**Estado:** propuesta y pruebas de concepto aisladas; no aprobada para migración
**Fuentes activas y auxiliares:** `experiment_log.csv`, `data/experiment_log.csv`, `experiments/experiment_log.csv`, `experiments/hypothesis_bank.csv`, `hypothesis_bank_v2_proposal_2026-12-16.csv`.

## 1. Decisión de diseño propuesta

1. La identidad de publicación es `(plataforma normalizada, identidad Meta normalizada)`. La equivalencia corto/compuesto solo aplica a Facebook. Instagram y otras plataformas conservan IDs literales.
2. `sync_observation()` debe buscar **todos** los candidatos, no usar `next()` sobre la primera coincidencia.
3. Cero candidatos: crear una observación nueva, como hoy.
4. Un candidato: actualizarlo y conservar el ID entrante como alias cuando difiera del `meta_id` almacenado.
5. Más de un candidato: fallar de forma cerrada con resultado explícito de conflicto; no actualizar, no crear otra fila y no elegir por orden, fecha, estado ni máximo de métricas. Registrar en el resultado los `observacion_id` candidatos y la identidad normalizada. El llamador debe enviar el caso a conciliación.
6. No fusionar métricas de observaciones históricas. Una futura conciliación puede generar un manifiesto append-only que relacione `canonical_identity`, `source_observacion_id`, `source_meta_id`, `source_file`, `source_line`, `conflict_fields`, `resolution_status`, `reviewer`, `reviewed_at` y `evidence_ref`. Las observaciones originales permanecen preservadas.
7. No promover hipótesis ni reescribir bancos como parte de la conciliación de observaciones.

## 2. Evidencia de la prueba de concepto

En un directorio temporal se crearon dos observaciones Facebook que normalizan a la misma identidad: `OBS-A` con ID compuesto y E24=3; `OBS-B` con ID corto y E24=16. Al llamar la implementación actual con el ID corto y E24=22, `sync_observation()` devolvió `OBS-A` y actualizó esa fila; `OBS-B` quedó intacta. Esto confirma que `next()` selecciona la primera coincidencia sin detectar multiplicidad. No se tocó el log real.

## 3. Tratamiento del crosswalk

El crosswalk v1 contiene 553 filas y clasifica:
- Log activo: 418 filas, 418 `observacion_id` únicos.
- 61 grupos activos con identidad Meta normalizada repetida (122 filas); 55 grupos difieren en `interacciones_totales`, 49 en E72 y 43 en E24. Los campos en conflicto se solapan.
- `data/experiment_log.csv`: 26 filas con match ambiguo por alias, 10 filas con candidato único pero diferencias de campos, 93 sin candidato activo y 3 sin Meta ID.
- `experiments/experiment_log.csv`: 3 filas históricas duplicadas sustantivamente en `data/experiment_log.csv`; no son evidencia de publicación confirmada.

Política para los 26 ambiguos: mantener en cuarentena de conciliación; no anexar ni descartar. Para los 10 matches únicos con diferencias: mantener separados y documentar campo por campo; un match de identidad no autoriza sobrescribir valores. Para las 93 filas sin match: no importar en bloque; requieren clasificación individual (histórico válido, observación no publicada, duplicado fuera de identidad o fuente auxiliar). Para las 3 sin Meta ID: tratarlas como observaciones editoriales/históricas no verificadas; no convertirlas en publicaciones.

## 4. OBS-UNI-001/002/003

La simulación de `consolidate_legacy_experiment_log(..., dry_run=True)` sobre copias temporales del log activo y el archivo `experiments/experiment_log.csv` detectó las tres como candidatas nuevas. El log activo copiado permaneció en 418 filas y el legado en 3. La simulación no demuestra que deban anexarse: los tres registros tienen Meta ID vacío y estado `Programada` en la fuente `data/experiment_log.csv`; representan observaciones editoriales planificadas, no publicaciones verificadas. Además, `experiments/experiment_log.csv` es una copia histórica y no debe considerarse una segunda fuente de autoridad. Recomendación: no anexarlas al log activo de publicaciones. Si se necesita preservar su valor histórico, diseñar un registro separado de observaciones planificadas o un estado explícito de no verificada, con aprobación antes de migrar.

## 5. Hypothesis Bank — decisión separada

El banco activo contiene 5 hipótesis. La propuesta v2 contiene 4:
- HB-UNI-001: Activa vs En_espera; misma descripción, métrica, criterio y vínculos.
- HB-UNI-002: Activa vs Rediseño_pendiente; misma descripción, métrica, criterio y vínculos.
- HB-UNI-003: Activa vs Candidata; misma descripción, métrica y criterio; sin vínculos en ambos.
- HB-UNI-004: Activa vs Pausada; misma descripción, métrica y criterio; sin vínculos en ambos.
- HB-UNI-PLAT-001 solo existe en el banco activo (`En_prueba`) y debe preservarse.

No promover la propuesta v2. La diferencia es de estado/gobernanza, no una discrepancia técnica que el sistema pueda resolver. Requiere decisión humana por hipótesis. Mantener `HB-UNI-PLAT-001` intacta.

## 6. Plan de pruebas de regresión antes de un patch

Las pruebas deben ejecutarse con `tmp_path` y archivos CSV temporales:
1. Sin candidato: crea exactamente una observación.
2. Un candidato Facebook: actualiza el mismo `observacion_id` y agrega alias sin duplicar.
3. Dos candidatos Facebook corto/compuesto: devuelve conflicto explícito y deja byte-identico el CSV.
4. Dos candidatos con el mismo ID literal: también bloquea; no elegir el primero.
5. Dos candidatos Instagram con IDs distintos: no normalizar ni colisionar.
6. Mismo ID en plataformas distintas: no colisionar.
7. Alias repetido en `meta_id_aliases`: idempotencia y no duplicación del alias.
8. Conflicto no modifica Hypothesis Bank ni agrega vínculos.
9. Resolución posterior con manifiesto aprobado conserva todas las filas originales y registra trazabilidad; no suma métricas.
10. Consolidación legacy dry-run no escribe ni en log activo ni en Hypothesis Bank; segunda simulación mantiene el mismo resultado.
11. El importador debe considerar equivalencia de alias antes de importar, no solo igualdad literal de `meta_id`, para evitar duplicar una publicación ya presente bajo el otro formato.
12. Los tres OBS sin Meta ID no se importan como publicaciones verificadas.

## 7. Gates y alcance

Esta propuesta no modifica código, ledgers, bancos, estado de hipótesis ni fuentes. No ejecuta migración ni backfill. Cualquier patch a `sync_observation()`, cambio de contrato de retorno, manifiesto o importador requiere revisión de compatibilidad de callers, pruebas, Graphify y aprobación separada antes de aplicarse a la fuente activa. No commit, push ni deploy.


## 8. Guard preventivo implementado y validado en código local

Se aplicó un cambio acotado a `sync_observation()` sin alterar el contrato de retorno para el flujo normal:
- Reúne todos los candidatos de la misma plataforma e identidad normalizada, considerando `meta_id` y `meta_id_aliases`.
- Cero candidatos: crea una observación como antes.
- Un candidato: actualiza la observación como antes y conserva el alias entrante.
- Más de un candidato: lanza `AmbiguousObservationError` con plataforma, Meta ID y todos los `observacion_id`; no escribe el CSV, no cambia métricas ni enlaza hipótesis.
- El consumidor de `run_capture_cycle()` ya captura excepciones del sync y registra `observations_error`, por lo que la captura de métricas no se interrumpe por este conflicto.

Pruebas añadidas: dos candidatos corto/compuesto bloquean sin cambio byte a byte; IDs literales duplicados también bloquean; un alias ya almacenado se reconoce como candidato único. Las pruebas previas de alias y plataforma se conservan.

Validación: `tests/test_experiment_log_sync.py` 19 passed; suite completa 744 passed, 294 warnings, 35.29s; `py_compile` limpio. Graphify actualizado: 6,881 nodos, 17,915 raw edges; diagnose con 0 unverified nodes, 0 non-object edges, 0 missing/dangling endpoints; 13 self-loops y 322 directed same-endpoint collapsed. Siete archivos SQL siguen sin extracción por dependencia opcional ausente; no se instaló.

Este patch solo protege la sincronización futura; no resuelve ni consolida retrospectivamente los 61 grupos existentes. Los ledgers y bancos canónicos no fueron modificados.
