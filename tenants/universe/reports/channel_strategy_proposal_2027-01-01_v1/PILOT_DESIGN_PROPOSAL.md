# Propuesta de diseño de pilotos por plataforma — 2027-01-01

**Tenant:** Universe Sent Me
**Estado:** DRAFT_FOR_OPERATOR_REVIEW
**Aprobación estratégica:** distribución de funciones por canal aprobada por Fernando
**Activación:** no autorizada
**Publicación/programación:** no autorizada
**Registro canónico:** no se modifican todavía `hypothesis_bank.csv`, `experiment_log.csv`, `meta_import.csv` ni `publication_log_week2.csv`.

## 1. Objetivo y alcance

Traducir la dirección estratégica por canal en pilotos medibles, sin confundir señales históricas con evidencia experimental ni lanzar cuatro pruebas simultáneas.

Orden recomendado:

1. TikTok: identificación personal / relatable frente a humor observacional.
2. YouTube Shorts: humor cotidiano con remate frente a contenido musical/ambiental.
3. Instagram: preparación editorial y validación de medición; todavía no experimento.
4. Facebook: bloqueado hasta resolver cobertura comparable de shares y vistas.

Los resultados se interpretan dentro de cada plataforma. No se comparan vistas absolutas entre plataformas.

## 2. Reglas comunes de diseño

- Unidad: una publicación individual, identificada por su ID nativo y vinculada a su pieza/asset.
- Ventana primaria: 7 × 24 horas desde la hora real de publicación. La hora de captura debe quedar registrada; una captura tardía no se etiqueta como exacta de 7 días.
- Diagnóstico: capturas a 24 h y 72 h cuando la fuente lo permita. No sustituyen la ventana primaria.
- Cohortes: categorías, inclusión, exclusión, emparejamiento y fecha de cierre definidos antes de publicar.
- Muestra: mínimo exploratorio de 6 publicaciones válidas por grupo; objetivo 8 por grupo. Con menos de 6 por grupo, solo se reporta descripción y no se declara ganador.
- Comparabilidad: mismo canal, formato, condición nuevo/reuse, familia editorial, banda de duración y ventana. Emparejar por personaje/presencia de personaje, complejidad de edición y franja horaria cuando sea viable.
- Evitar confusores: no mezclar música con humor si el audio y el formato son parte de la diferencia; no cambiar deliberadamente horarios entre grupos; distribuir ambos grupos por las mismas franjas.
- Clasificación: asignar grupo y etiquetas antes de publicar. Conservar clasificación original; cualquier corrección posterior debe quedar auditada y no basarse en rendimiento.
- Faltantes: métricas ausentes son `missing`, nunca cero. Excluir de la comparación primaria la pieza sin métrica primaria válida y reportarla en faltantes.
- Análisis: mostrar cada publicación, n válido, mediana, rango, dispersión y faltantes. No usar un p-value aislado ni afirmar causalidad con una comparación orgánica no aleatorizada.
- Gobierno: CGO prepara y analiza; Fernando aprueba cambios L2/L3. La aprobación de diseño no autoriza producción, programación ni publicación.

## 3. Piloto A — TikTok

**Prioridad:** primero, sujeto a validación técnica de captura.

**Pregunta:** ¿Las piezas de identificación personal/relatable consiguen mayor interacción por vista que las piezas de humor observacional?

**Grupo A — relatable:** experiencias reconocibles en primera persona o identificación directa (hábitos, sobrepensar, adultez, TDAH, situaciones cotidianas). El tema debe ser el eje, no solo una etiqueta o personaje.

**Grupo B — observacional:** observación general de una conducta o situación compartida, con remate humorístico; la identificación autobiográfica no es el eje.

**Métrica primaria:** `(likes + shares) / views`, usando contadores capturados a 7 × 24 h. Mantener numerador y denominador por separado en los datos.

**Guardrails (máximo dos):**
1. `comments / views` no debe mostrar deterioro material frente al grupo comparador; interpretar con cautela por volumen bajo y moderación.
2. Integridad editorial y de comunidad: ninguna infracción de canon/marca ni incidente grave de moderación atribuible al contenido.

**Tamaño:** mínimo 6 publicaciones válidas por grupo; objetivo 8 por grupo (12–16 en total). No declarar ganador si no se alcanza el mínimo.

**Emparejamiento:** pares aproximados por banda de duración, presencia/personaje, nivel de edición, audio y franja. Cada bloque de publicación debe contener ambos grupos; evitar que un grupo quede concentrado en días u horarios distintos.

**Antecedente que no debe confundirse con el piloto:** `HB-UNI-PLAT-001` figura actualmente como `En_prueba` y tiene vinculada `OBS-D896FB8D`, cuyo registro indica `pre_registered=false`. Esa observación sirve como antecedente descriptivo, no como pre-registro prospectivo ni como evidencia suficiente para declarar ganador. No sobrescribirla ni convertirla retrospectivamente en pre-registrada. Si se aprueba el piloto nuevo, crear una hipótesis/experimento prospectivo con identidad propia y enlazar el antecedente solo como contexto.

**Dependencia previa:** confirmar que TikTok ofrece views, likes, shares y comments de forma trazable por publicación y que puede recuperarse una observación próxima a 7 × 24 h. Los snapshots automáticos disponibles no deben suponerse exactos sin revisar timestamp y cobertura.

## 4. Piloto B — YouTube Shorts

**Prioridad:** segundo; no iniciar hasta validar que Analytics permite recuperar la misma métrica y ventana para todas las piezas.

**Pregunta:** ¿Los Shorts de humor cotidiano con remate mantienen una mayor proporción media vista que los Shorts musicales/ambientales?

**Grupo A — humor cotidiano:** situación reconocible, progresión y remate narrativo claro.

**Grupo B — musical/ambiental:** pieza cuyo atractivo principal sea musical o atmosférico, sin remate humorístico narrativo como eje.

**Métrica primaria:** `average_view_percentage` a 7 × 24 h, con definición y extracción homogéneas para todas las piezas. Conservar valores superiores a 100% si así los devuelve Analytics.

**Guardrails (máximo dos):**
1. `engaged_views / views`, si la definición y disponibilidad son consistentes en toda la cohorte.
2. Integridad editorial y de comunidad: cero bloqueos de canon/marca o incidentes graves atribuibles a la pieza.

**Tamaño:** mínimo 6 Shorts válidos por grupo; objetivo 8 por grupo.

**Emparejamiento:** bandas de duración 15–25 s y 26–35 s; comparar dentro de cada banda o balancearlas en ambos grupos. Mantener franja y complejidad visual comparables. No mezclar Shorts con videos estándar.

**Dependencia previa:** resolver la anomalía de paginación/ventana observada en la extracción histórica y confirmar que `average_view_percentage`, `engaged_views` y `views` se pueden obtener para las mismas publicaciones y la misma ventana. Si no se puede reconstruir una ventana exacta, no iniciar el piloto confirmatorio.

## 5. Instagram — preparación, sin piloto todavía

Antes de experimentar:

1. Definir taxonomía editorial mutuamente distinguible: cute/afectivo, romance pícaro, musical/ambiental y humor.
2. Etiquetar cada pieza antes de publicación, con revisión humana.
3. Verificar disponibilidad y timestamp de views, likes, comments, shares y saves en una ventana común de 7 días.
4. Determinar qué métrica primaria representa mejor afinidad/compartidos y qué baseline comparable existe.

No fijar aún umbral, hipótesis activa ni tamaño de muestra hasta comprobar la cobertura. El aprendizaje actual sobre piezas cute/afectivas es conocimiento reportado por el operador, no un resultado cuantitativo validado.

## 6. Facebook — bloqueado por calidad de medición

No diseñar ni activar una prueba de formatos o familias editoriales hasta contar con:

- shares verificables por publicación;
- vistas/alcance en la misma ventana de 7 días;
- timestamps y origen de cada métrica;
- identificación consistente de publicación y asset.

Los contadores actuales no deben compararse con vistas históricas de otra ventana. El conocimiento de que Facebook responde a humor más pesado es una señal reportada por el operador, no una conclusión experimental.

## 7. Umbral de decisión y pre-registro

Los umbrales numéricos finales **no se fijan en este borrador**. Antes de publicar se requiere:

1. Auditar baseline histórico comparable por plataforma y métrica, descartando lifetime y ventanas mezcladas.
2. Definir el efecto mínimo que justificaría cambiar la operación (umbral de adopción y descarte).
3. Elegir los guardrails definitivos y confirmar su cobertura.
4. Completar una Decision Card por hipótesis conforme a `docs/DECISION_LEDGER.md`, incluyendo `min_n`, `expires_at`, exclusiones, regla adoptar/descartar/repetir y limitaciones.
5. Obtener aprobación de Fernando para L2/L3 y autorización separada de producción/publicación.

Si no existe baseline defendible, el primer ciclo debe etiquetarse como exploratorio L0/L1 y no podrá producir un cambio permanente de estrategia. No inventar un umbral después de ver los resultados.

## 8. Registro y trazabilidad cuando se autorice

- Asignar IDs nuevos y distintos para cada hipótesis/experimento prospectivo.
- Escribir la Decision Card y marcar `pre_registered=true` antes de la primera publicación.
- Insertar `Hypothesis ID` y `Experiment ID` en el slot de `meta_import.csv`; verificar su propagación al publication log.
- Registrar IDs nativos, fecha/hora real, plataforma, grupo, familia, formato, duración, nuevo/reuse y audio.
- Capturar E24/E72 y 7 × 24 h con timestamps. No sobrescribir snapshots originales.
- Vincular observaciones por el flujo de Intelligence; no duplicar filas ni fabricar IDs.
- No incorporar cambios a `hypothesis_bank.csv` o `experiment_log.csv` hasta la aprobación explícita correspondiente.
- Cerrar al expirar si no se alcanza `min_n`; no dejar tarjetas abiertas indefinidamente.

## 9. Secuencia de ejecución propuesta

| Etapa | Entregable | Gate |
|---|---|---|
| 0 | Validación de cobertura y baseline TikTok | Confirmar métricas y ventana |
| 1 | Decision Card TikTok | Aprobación de diseño y pre-registro |
| 2 | Producción de 12–16 piezas etiquetadas | Autorización de producción |
| 3 | Publicación y captura | Autorización explícita de programación/publicación |
| 4 | Análisis de cohorte TikTok | Cerrar L0/L1; elevar L2 solo con regla cumplida |
| 5 | Validación de medición YouTube | Confirmar ventana y extracción |
| 6 | Decision Card YouTube y piloto | Aprobación independiente |
| 7 | Preparación Instagram / desbloqueo Facebook | Evidencia de medición suficiente |

No lanzar ambos pilotos a la vez. TikTok va primero; YouTube espera a que se valide la medición y se cierre la capacidad operativa del primer piloto.

## 10. Decisiones solicitadas a Fernando

1. Aprobar o ajustar el alcance y la secuencia TikTok → YouTube.
2. Confirmar si el mínimo de 6 por grupo y objetivo de 8 por grupo es viable.
3. Autorizar, por separado, la auditoría de baseline/cobertura necesaria para completar las Decision Cards.

**Este documento es una propuesta. No activa experimentos, no cambia la estrategia vigente, no modifica calendario ni ledgers canónicos y no autoriza publicaciones.**
