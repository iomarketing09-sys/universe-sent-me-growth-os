# Universe Sent Me — propuesta de estrategia operativa por canal

**Versión:** 1.0
**Fecha de preparación:** 2027-01-01
**Estado:** `DRAFT_FOR_OPERATOR_REVIEW`
**Autoridad:** propuesta CGO; no aprobada ni activada
**Ámbito:** distribución orgánica de Facebook, Instagram, TikTok y YouTube Shorts.

> Este documento propone roles y prioridades de trabajo por canal. No cambia el calendario, la frecuencia de publicación, el presupuesto, las hipótesis del banco, las reglas editoriales CANON ni los permisos de publicación. Cualquier cambio L2/L3 requiere Decision Card y aprobación de Fernando.

## 1. Resumen ejecutivo

Universe Sent Me debe operar como un mismo universo narrativo con cuatro funciones de distribución distintas, no como cuatro copias idénticas del mismo feed:

- **Facebook:** descubrimiento y conversación mediante humor existencial/absurdo, remates compartibles y piezas que inviten a comentar o compartir.
- **Instagram:** reconocimiento de personajes y afinidad visual/emocional; priorizar piezas cute, afectivas, románticas o pícaras cuando la pieza lo sostenga.
- **TikTok:** descubrimiento mediante identificación personal, situaciones reconocibles, humor y piezas musicales; probar el gancho y la respuesta proporcional, no perseguir vistas aisladas.
- **YouTube Shorts:** consumo de piezas con una idea narrativa clara, humor cotidiano o construcción musical; aprender de retención y duración media vista.

Estos roles son una hipótesis de distribución que debe validar el operador. Los aprendizajes editoriales citados provienen en parte de observaciones reportadas por Fernando. Los inventarios históricos no tienen ventanas ni cobertura equivalentes, por lo que no se declara una plataforma ganadora.

## 2. Objetivo común y objetivos por canal

**Objetivo común propuesto:** aumentar el descubrimiento y la afinidad con el universo de personajes, convirtiendo la exposición en señales de interés (compartidos, conversación, seguimiento o consumo sostenido), sin sacrificar coherencia narrativa ni calidad de interacción.

| Canal | Papel propuesto | Resultado que debe buscar | Prioridad editorial |
|---|---|---|---|
| Facebook | Descubrimiento + conversación | Compartidos y comentarios relevantes por alcance; distribución sin depender de un outlier | Humor existencial/absurdo, ironía y remate compartible |
| Instagram | Afinidad + reconocimiento de personajes | Compartidos/guardados por alcance, visitas al perfil y crecimiento de seguidores | Personajes cute, afectivos, amorosos y pícaros; composición visual cuidada |
| TikTok | Descubrimiento + identificación | Interacción por vista y compartidos; probar capacidad de identificación | Relatable/primera persona, humor observacional y música con sentido narrativo |
| YouTube Shorts | Consumo + retención | Porcentaje visto, duración media y engaged views cuando estén disponibles | Humor cotidiano con remate y piezas musicales/narrativas |

Los indicadores son objetivos de medición propuestos, no métricas ya aprobadas ni promesas de resultado. Deben confirmarse según permisos y disponibilidad real de cada API.

## 3. Guía editorial por canal

### Facebook — humor compartible y conversación

- Priorizar humor existencial, absurdo, ironía y situaciones con un remate fácil de reconocer y compartir.
- Mantener variedad de personajes; no atribuir el outlier de Fantasma (23,406 vistas en el inventario histórico) a una categoría de humor: el contexto no permite clasificarlo con seguridad.
- Revisar compartidos y comentarios reales antes de decidir qué subgénero escalar. El extractor histórico dejó algunos de esos campos como cero sin haberlos consultado.
- Evitar que la página duplique la pregunta cuando el caption ya invita naturalmente a comentar; respetar la regla editorial existente de no saturar imagen, caption y comentario.

### Instagram — afinidad visual y personajes

- Dar prioridad creativa a personajes y situaciones afectivas, románticas, cute o pícaras, de acuerdo con el aprendizaje reportado por el operador.
- Reforzar reconocimiento visual y consistencia del personaje; probar secuencias y microhistorias cuando el asset lo permita.
- No declarar ganadora esta línea todavía: el inventario contiene 22 Reels, pero no hay duración/retención y la clasificación de contenido es incompleta.
- Antes de experimentar, ampliar la clasificación humana y verificar la captura de métricas de Reels, incluidos guardados/compartidos si la fuente los permite.

### TikTok — identificación y música

- Mantener dos rutas creativas: (a) identificación personal/relatable y (b) humor observacional; la música puede ser una tercera familia si se define de forma consistente (no agrupar todo lo musical/ambiental en una sola etiqueta).
- Abrir con una situación reconocible y hacer que el remate o giro sea comprensible sin contexto externo.
- El caso TDAH/Silvio merece revisión como señal: la observación registrada es de una sola publicación y fue incorporada después de publicar; no prueba una hipótesis ni valida el formato.
- Usar vistas, likes y compartidos de la misma captura/ventana. No afirmar resultados de guardados o retención mientras la fuente no los entregue.

### YouTube Shorts — historia breve y retención

- Priorizar piezas con una premisa clara y desarrollo/remate, incluyendo humor cotidiano y narrativas musicales.
- Tratar los videos musicales como línea que merece prueba, no como categoría automáticamente superior.
- Usar duración media y porcentaje visto con la ventana de Analytics documentada; revisar anomalías y no mezclar ventanas mensuales con lifetime.
- Mantener los videos estándar fuera de la estrategia principal hasta contar con una muestra suficiente; el inventario revisado solo contiene uno.

## 4. Reglas transversales de producción y distribución

1. **Una idea, adaptación nativa.** Una pieza puede reutilizar el concepto o asset, pero ajustar gancho, edición, duración, texto en pantalla y cierre al lenguaje del canal. No publicar copias mecánicas como supuesto aprendizaje multiplataforma.
2. **Clasificar antes de publicar.** Registrar plataforma, personaje, familia editorial, formato, duración, condición nuevo/reuse, audio y fecha. Las etiquetas inferidas por título/caption deben quedar como candidatas hasta validación humana.
3. **No mezclar unidades.** Comparar dentro de cada plataforma y cohortes con formato, familia, condición nuevo/reuse y ventana equivalentes. No comparar vistas absolutas entre plataformas.
4. **No confundir alcance con afinidad.** Un post con muchas vistas y pocos likes/compartidos no es automáticamente una pieza ganadora.
5. **Datos ausentes no son cero.** Mantener `unavailable`, `not_collected` y `zero` separados. No usar los ceros históricos de shares/comments de Facebook como ausencia real.
6. **Mantener la voz y el canon.** La adaptación de canal no autoriza alterar identidad, personajes, tono o reglas CANON.
7. **No fijar cadencia todavía.** No se propone un número de posts por semana ni horarios permanentes hasta revisar capacidad de producción, baseline actual y objetivos de negocio.

## 5. Marco de medición propuesto

| Canal | Métrica primaria candidata | Diagnósticos | Guardrails candidatos | Brecha actual |
|---|---|---|---|---|
| Facebook Reels | Compartidos por alcance (si shares y reach están capturados de forma fiable) | Reach, comentarios, reproducciones y distribución de vistas | Calidad de conversación; integridad de shares/comments | Corregir extracción de shares/comments y validar reach por publicación |
| Instagram Reels | (Compartidos + guardados) por alcance, si ambos están disponibles | Alcance, interacciones, visitas al perfil y seguidores | Coherencia de personaje/brand; no caída marcada de interacción | Captura insuficiente de retención y datos incompletos de Reels |
| TikTok | (Likes + compartidos) / vistas en ventana definida | Vistas, likes y compartidos por publicación | No deteriorar la distribución/visualizaciones; calidad de comentarios revisada aparte | Guardados y retención no disponibles en la extracción revisada |
| YouTube Shorts | Porcentaje medio visto, acompañado de engaged views | Duración media, vistas y likes válidos | Integridad de datos y revisión de valores anómalos | Paginación/ventana de Analytics y anomalía de likes pendiente de resolver |

No se fijan umbrales numéricos en este documento. Para cada prueba, CGO debe calcular una línea base reciente dentro de la plataforma, definir una métrica primaria, máximo dos guardrails, ventana, `min_n`, exclusiones y regla de decisión antes de publicar.

## 6. Secuencia de validación recomendada

### Fase 0 — calidad de datos y etiquetas

- Facebook: corregir captura de shares/comments y verificar métricas por publicación.
- Instagram: ampliar cobertura y revisar manualmente categorías/personajes; confirmar qué métricas de Reels se pueden recuperar.
- TikTok: conservar capturas con timestamp y aclarar ventanas acumuladas; no inferir guardados/retención.
- YouTube: resolver paginación y revisar la anomalía de likes antes de calcular engagement.
- Clasificar manualmente una cohorte de publicaciones por familia editorial, formato, personaje, duración y audio.

### Fase 1 — pilotos acotados

- **Primer candidato: TikTok.** Comparar identificación personal/relatable frente a humor observacional, con grupos definidos antes de publicar y al menos cinco piezas comparables por grupo según el mínimo L2 del Decision Ledger. La métrica candidata es (likes + compartidos) / vistas en una ventana idéntica.
- **Segundo candidato: YouTube Shorts.** Comparar humor cotidiano con remate frente a piezas musicales/narrativas. La métrica candidata es porcentaje medio visto; engaged views y duración media son diagnósticos.
- Ejecutar un piloto a la vez para evitar sobrecargar producción y mezclar cambios.
- Los dos diseños ya existentes en `PLATFORM_EXPERIMENT_DESIGN_V1.md` sirven como punto de partida; deben revalidarse y pre-registrarse. No están activados.

### Fase 2 — preparar Instagram y Facebook

- Instagram: no activar prueba de personajes cute/afectivos hasta que la clasificación y la medición permitan cohortes comparables.
- Facebook: no activar prueba de humor fuerte/doble sentido/albur hasta corregir shares/comments y clasificar manualmente los casos relevantes.

### Fase 3 — revisión y decisión

- CGO presenta resultados por plataforma, piezas individuales, muestra válida, ventanas, faltantes, mediana/rango y guardrails.
- L0/L1 permiten aprender y ajustar la siguiente prueba, no cambiar reglas permanentes.
- L2 requiere Decision Card y aprobación de Fernando; L3 requiere replicación y aprobación.
- No crear ni modificar hipótesis en el banco, ni programar/publicar piezas de prueba, hasta obtener la aprobación correspondiente.

## 7. Decisiones solicitadas al operador

Para pasar de propuesta a estrategia vigente, Fernando debe confirmar o corregir:

1. Si acepta los cuatro papeles propuestos por canal.
2. Si la prioridad inicial de validación debe ser TikTok y después YouTube Shorts.
3. Si Instagram debe permanecer en preparación de datos y Facebook bloqueado hasta corregir métricas.
4. Si el objetivo común de crecimiento debe priorizar descubrimiento, afinidad de personajes o una combinación explícita de ambos.

La aprobación de esta dirección estratégica no equivale a aprobar experimentos, publicaciones ni cambios de calendario. Esos pasos conservan sus gates individuales.

## 8. Evidencia, autoridad y límites

**Fuentes consultadas:**

- `tenants/universe/reports/video_history_analysis_2026-12-21_v1/PLATFORM_ANALYSIS_REPORT.md`
- `tenants/universe/reports/video_history_analysis_2026-12-21_v1/PLATFORM_DEEP_DIVE_REPORT.md`
- `tenants/universe/reports/video_history_analysis_2026-12-21_v1/PLATFORM_EXPERIMENT_DESIGN_V1.md`
- `tenants/universe/reports/video_history_analysis_2026-12-21_v1/PLATFORM_HYPOTHESES_PROPOSAL_V1.md`
- `tenants/universe/reports/video_history_analysis_2026-12-21_v1/platform_baseline_summary.csv`
- `tenants/universe/experiment_log.csv`, `tenants/universe/experiments/hypothesis_bank.csv`
- `tenants/universe/publication_log_week2.csv`, `tenants/universe/metrics/page_insights_daily_2026-12-22_2026-12-28.json`
- `docs/DECISION_LEDGER.md` y `skills/growth-cgo/SKILL.md`
- Aprendizajes editoriales reportados por Fernando en conversaciones previas; identificados como `operator_reported`, no como medición independiente.

**Limitaciones:** el inventario histórico contiene 101 videos, grupos pequeños y ventanas desiguales; algunas etiquetas son heurísticas; no existe demografía verificada; no hay una estrategia de distribución anterior revalidada; la cobertura de métricas no es homogénea. Por eso este documento es una propuesta y no una conclusión causal.

**Estado final:** `DRAFT_FOR_OPERATOR_REVIEW`. No se ha activado estrategia, experimento, frecuencia, calendario ni regla permanente.
