# Gobernanza Growth OS - Dual Track

## Principio Fundamental

**Dos tracks, dos workflows, dos criterios de aprobación:**

| Track | Tenants | Gobernanza | Publicación |
|-------|---------|------------|-------------|
| **Native Digital** | universe | Canon-governed | Requiere: Claude (canon) + Fernando (estrategia) |
| **Physical CRO** | flexi, la-cupula, firma-bordados, micas-art-deco, bam-in-a-can | CRO Audit | Requiere: tenant-auditor (GPT-OSS 120B) |

---

## Canon Track (Solo universe)

### Qué es Canon
- Contenido narrativo del universo `universe-sent-me` (personajes: Universe, Wilfred, Fantasma, Elara, etc.)
- Reglas de continuidad visual y narrativa
- Monetización nativa (merch, afiliados, contenido premium)

### Flujo de Aprobación
```
Idea → Backlog → Production Queue → Approval Queue → Calendar → Publish
              ↑                    ↑
         CGO planifica        Claude valida canon
                              Fernando aprueba estrategia
```

### Gates
1. **Canon Validator** (GPT-OSS 20B) - Pre-check automático
2. **Claude** (externo) - Validación final de canon
3. **Fernando** - Aprobación estratégica/narrativa

---

## CRO Track (5 Physical Tenants)

### Qué es CRO
- Conversion Rate Optimization para negocios físicos
- Funnels de venta (no canon)
- Métricas: leads, cotizaciones, ventas, unit economics

### Flujo de Aprobación
```
Lead → CRO Audit → Funnel Config → Content → tenant-auditor → Publish
                    ↑
              tenant-auditor valida
              (GPT-OSS 120B)
```

### Gates
1. **Tenant Auditor** (GPT-OSS 120B) - Audit completa onboarding + pre-publish
2. **Meta Token Valid** - Verificación técnica antes de publish
3. **Brand Compliance** - Brand Voice Agent valida copy

---

## Separación Estricta

| Aspecto | Native Digital | Physical CRO |
|---------|---------------|--------------|
| Calendario | Semanal (calendar-planner) | Diario (Plan Diario) |
| Aprobación canon | SÍ (Claude) | NO |
| Aprobación CRO | NO | SÍ (tenant-auditor) |
| Monetización | Nativa (merch, afiliados) | Ventas directas, B2B |
| WhatsApp | Soporte comunidad | Conversión 5 pasos + CRM |
| Meta Ads | Brand awareness | Performance (ventas) |

---

## Roles

| Rol | Responsabilidad | Track |
|-----|-----------------|-------|
| **CGO (Orquestador)** | Daily pipeline, calendar, onboarding, reporting | Ambos |
| **Brand Voice Agent** | Copywriting, compliance voz | Ambos |
| **Meta Ads Agent** | Campañas, creativas, budget | Ambos |
| **WhatsApp Agent** | Conversión, CRM | Ambos |
| **Content Writer** | Generación piezas | Native |
| **Calendar Planner** | Slots semanales | Native |
| **Canon Validator** | Pre-check canon | Native |
| **Tenant Auditor** | CRO audit | Physical |
| **Claude (externo)** | Canon approval final | Native |
| **Fernando (humano)** | Estrategia, canon, claims | Ambos |

---

*Actualizado: 15 Octubre 2026*

---

## Ciclo de cambios, commits y sincronización remota

Esta política aplica al trabajo rutinario de mantenimiento y desarrollo en ramas de trabajo del repositorio Growth OS. No autoriza operaciones sobre Canon ni despliegues.

1. **Cerrar por unidades pequeñas.** Al completar una unidad funcional coherente, ejecutar sus pruebas focales, validaciones pertinentes y revisión del diff. No acumular varias tareas terminadas en un único commit grande.
2. **Stage selectivo obligatorio.** Añadir únicamente archivos o hunks pertenecientes a esa unidad. Está prohibido usar `git add -A` o `git add .` en un workspace con cambios preexistentes, de otros tenants o de otros autores.
3. **Separar cambios mezclados.** Si un archivo contiene cambios propios y ajenos, usar staging por hunks solo cuando la separación sea inequívoca y verificable. Si no es seguro, dejar el archivo fuera del commit y documentar el bloqueo; nunca descartar ni reformatear cambios ajenos.
4. **Revisar antes de confirmar.** Ejecutar y revisar `git diff --cached --name-status`, `git diff --cached --check` y el diff staged completo. Confirmar que no haya secretos, credenciales, archivos temporales, assets no autorizados ni datos operativos que no deban versionarse.
5. **Commit incremental.** Tras validación satisfactoria, crear un commit con formato `type(scope): description`, limitado a la unidad terminada. Si las pruebas fallan, no presentar la unidad como cerrada ni crear un commit de cierre.
6. **Push rutinario autorizado.** El push a la rama de trabajo actual está autorizado como parte del ciclo ordinario después del commit. Antes de empujar, comprobar upstream y divergencia; después, verificar que HEAD y upstream estén sincronizados. No usar force push ni reescritura destructiva de historia.
7. **Preservación del workspace.** Los cambios no terminados o ajenos permanecen intactos y fuera del staging. Un workspace con cambios pendientes no se considera limpio aunque el commit propio esté sincronizado.
8. **Operaciones que siguen requiriendo autorización específica.** Merge a Canon, deploy, cambios de configuración/credenciales, publicación o programación externa, borrado de datos, migraciones destructivas, force push y cualquier acción irreversible de negocio. La autorización general de commit/push no se extiende a estas operaciones.
9. **Trazabilidad.** Registrar en la bitácora existente el alcance, pruebas, commit y resultado del push. Mantener los pendientes no resueltos identificados con dueño, dependencia y siguiente paso; no ocultarlos mediante commits parciales.

**Criterio de cierre:** una unidad se considera cerrada cuando sus pruebas y controles pasan, su commit contiene solo el cambio previsto y el push rutinario queda verificado. El resto del backlog continúa abierto y debe permanecer visible.
