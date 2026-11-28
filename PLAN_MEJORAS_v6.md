# Plan de Mejoras VoucherPro → v6.x
**Fecha:** 2026-11-28 · **Versión auditada:** v5.93 (index.html 249KB, ~8,800 líneas formateadas)
**Método:** auditoría estática completa en 4 frentes paralelos (datos/estado, IA/integraciones, UI/rendimiento, lógica contable) + verificación manual de los hallazgos críticos contra el código.
**Prioridad:** 1) corrección de bugs (especialmente pérdida/corrupción de datos) → 2) eficiencia → 3) funcionalidad.

> ⚠️ Los hallazgos vienen de leer el código, no de ejecutar la app en el iPhone. Los marcados ✔️ fueron re-verificados línea por línea.

---

## Resumen ejecutivo

| Frente | Crítico | Alto | Medio | Bajo |
|---|---|---|---|---|
| Datos / estado / migrations | 1 | 4 | 7 | 2 |
| IA, Gmail, PDF, escaneo | — | 9 | 8 | 3 |
| Render / UI / rendimiento | — | 3 | 8 | 7 |
| Conciliación y dinero | — | 8 | 6 | 2 |

**Los 5 hallazgos más graves:**
1. ✔️ **Cada arranque borra presupuestos, compromisos MSI, diario de fricción y la conciliación en curso.** Un `persist()` global (migration v5.61) corre ANTES de cargar `vp_bg`, `vp_msic`, `vp_fl`, `vp_recon` desde localStorage y los sobrescribe con valores vacíos.
2. ✔️ **XSS vía correo → Claude → innerHTML.** `r.date`, `r.tipo`, `r.time` (Gmail) y fechas de PDF se insertan sin `esc()`. No hay CSP. Un correo malicioso podría leer la API key.
3. ✔️ **Fechas en UTC, no CDMX.** `td()`, `cm()`, `pm()` usan `toISOString()`: después de las 18:00 "hoy" es mañana; el último día del mes después de las 18:00 la app salta al mes siguiente y registra recurrentes del mes equivocado.
4. ✔️ **La migración a modelos Claude 5.5 rompería todo hoy:** `callClaude` lee `content[0].text`, pero en los modelos 5.5 el primer bloque es `thinking` (vacío) → todas las respuestas parsearían a `{}`.
5. **Conciliación puede vincular la transacción equivocada:** el matcher no filtra tarjeta/moneda/signo, no es 1:1, aplica matches de Claude antes de que revises, y re-subir un estado rompe los vínculos y borra el "pagado".

---

## FASE 0 — Hotfix de integridad (v5.94) · URGENTE · 1 deploy

| # | Fix | Ubicación | Por qué primero |
|---|---|---|---|
| 0.1 | **Export/Import JSON completo** (respaldo real de todo `vp_*`) | nuevo, en Config | Red de seguridad antes de tocar datos. El CSV actual pierde id, lifecycle, statementRef, notas. |
| 0.2 | Mover TODAS las lecturas de localStorage al inicio de `loadState`; bandera `S._loaded` que impida `persist()` antes de cargar | `loadState` L1502, L2432–2488 | Pérdida de datos en cada apertura |
| 0.3 | `esc()` en todo campo que venga de Claude/email/PDF; validar `date` con regex y `tipo` contra lista blanca; meta CSP con `connect-src` restringido | `rGmail`, `rGmailDetail`, `rReconUnrecogCard`, `rReview`, `rTxRow`, `stmtCard` | Seguridad de la API key |
| 0.4 | Helper `localISO()` con zona `America/Mexico_City`; reemplazar `td/cm/pm`; parsear fechas `YYYY-MM-DD` como locales en `processRecurring`; `pm()` con `setDate(1)` | L2627–2640, L2495–2530 | Fechas y meses corridos |
| 0.5 | `processRecurring`: no duplicar si la plantilla es del mes actual; no copiar `b64`, `statementRef`, `reconciledAt`, `_fsmTouched` a instancias | L2518–2537 | Doble registro + imágenes duplicadas cada mes |

**Validación de Francisco tras v5.94:** definir un presupuesto → cerrar app → reabrir → debe seguir ahí.

---

## FASE 1 — Corrección contable (v5.95–v5.97)

### 1A. Dashboard y totales
- "Recurrentes mensuales" suma también las instancias históricas (Netflix $299 aparece como ~$2,000/mes) → filtrar `!isRecurringInstance && lifecycle!=='cancelled'`.
- **Reembolsos:** dos convenciones (voucher positivo + `isRefund`, Gmail negativo) → unificar a monto negativo; el forecast usa `Math.abs` y los suma como gasto.
- Proyección de gasto: solo en el mes en curso; usar mensualidad MSI, no el total (una compra de $24k a 12 MSI hoy proyecta $360k).
- `nextCutDate` con corte 29–31 → `Math.min(día, díasDelMes)` (hoy forecast da $0 en noviembre con corte 31).
- Forecast mezcla USD con MXN → convertir o separar. EUR/GBP/CAD no aparecen en ningún total.
- Auditoría (`getAuditSummary`, `auditInvariants`) filtrada por perfil activo.

### 1B. Máquina de estados (FSM)
- `persist`: la rama de "resync" no hace nada (`deriveLifecycle` devuelve el lifecycle existente) → `status` siempre derivado de `lifecycle`.
- Cancelar suscripción asigna `lifecycle` directo → usar `transitionTx('cancelled')` (hoy queda cancelado pero contado como pendiente).
- Permitir re-vincular `reconciled→reconciled` cuando cambia el statement.

### 1C. Conciliación (prerrequisito del auto-match, Pilar 1)
- Matcher local: filtrar por entidad + tarjeta canónica + moneda + signo; puntuar candidatos; **asignación 1:1**; tolerancia ±$1 o ±1% (hoy ±5% y basta el token "com").
- Matches propuestos por Claude: **no aplicar hasta que confirmes** en la pantalla de resultado.
- Excluir del pool `disputed`, `ignored`, `cancelled` (hoy una disputa se cierra sola al subir el estado siguiente) y txs ya vinculados a OTRO statement.
- Re-subir el mismo estado: conservar `paidAt`, reasignar `statementRef`; ids estables por cargo (hash fecha+monto+comercio).
- **MSI:** extraer `propagateMSI(stmt)` como función normal llamada en cada `doPDF` (hoy solo corrió una vez como migration); comparar la parcialidad contra `monto/msi`; evitar compromisos MSI duplicados; `startDate` desde `cut_date`.
- "Darlo de alta", "Disputar" y "Recurrente" heredan moneda y tarjeta del estado de cuenta (hoy fijan MXN y `cds()[0]`).

### 1D. Gmail
- Marcar un email como procesado **solo** si se clasificó con éxito (hoy un 401/429/error de Claude lo marca como procesado para siempre).
- Token OAuth: guardar expiración, renovar al recibir 401, y mostrar error real (hoy dice "Sin emails nuevos" cuando el token expiró).
- Paginación `nextPageToken` (hoy máximo 50 por query).
- Decodificar UTF-8 (hoy "Devolución" → "DevoluciÃ³n").
- Moneda detectada del cuerpo, no por remitente (Stripe/PayPal en MXN se toman como USD ×18).
- Fecha del header del email, no la primera fecha del cuerpo.
- `extractAmount`: priorizar "total pagado" sobre "importe/subtotal".
- "Registrar todo" respeta la entidad activa (hoy siempre `personal`).
- Cancelar import detiene el proceso real (token de cancelación).

---

## FASE 2 — Migración a modelos Claude 5.5 (v6.0)

### 2A. Reescritura de `callClaude` / `callClaudePDF` (prerrequisito)
- Leer solo bloques `type:"text"`; revisar `stop_reason` (`max_tokens`, `refusal`).
- Reintentos con backoff para 429/5xx/529 respetando `retry-after`; timeout con `AbortController`.
- **Structured outputs** (`output_config.format` con JSON schema): JSON garantizado → elimina `sj()`, la 2ª pasada del voucher y enums inválidos.
- Sin `temperature` ni prefill (rechazados en 5.x); quitar el beta `pdfs-2024-09-25` (PDF ya es GA).
- Prompt de email envuelto en `<email>…</email>` como dato (anti prompt-injection).

### 2B. Modelo por tarea (propuesta — decisión de Francisco)

| Tarea | Modelo propuesto | Precio entrada/salida por 1M tokens | Notas |
|---|---|---|---|
| Escaneo de voucher | `claude-sonnet-5-5`, effort `low` | $2 / $10 | Una sola pasada con schema |
| Estado de cuenta PDF | `claude-sonnet-5-5`, effort `medium` (subir a `claude-opus-5-5` si Amex falla) | $2 / $10 ($4 / $20 Opus) | max_tokens ~16K |
| Clasificar email | `claude-haiku-5-5`, effort `low` | $0.10 / $0.50 | ~20× más barato que hoy |

Hoy todo usa `claude-sonnet-4-20250514` ($3/$15).

### 2C. Eficiencia
- **Escaneo:** hoy se envía la foto original del iPhone (varios MB, riesgo de error 400 por límite de 5MB). Redimensionar a 1568px q0.85 para la API; guardar ~1000px (la versión actual de 480px gris q0.35 es ilegible como evidencia).
- Gmail: búsquedas en paralelo y análisis con concurrencia 4 (hoy todo en serie; con 100 correos son minutos y iOS mata la PWA en segundo plano).
- PDF: enviar solo txs de la tarjeta detectada y ±45 días.

---

## FASE 3 — Rendimiento y UX (v6.1)

| Hallazgo | Fix |
|---|---|
| Gráficas del Dashboard en blanco al cambiar de mes/perfil (y fuga de instancias Chart.js) | Destruir charts siempre al re-render |
| El buscador del Historial cierra el teclado en cada pausa | Re-renderizar solo la lista, no la pantalla |
| Scroll vuelve arriba en cada acción | Guardar/restaurar `scrollTop` |
| `detectDupes` O(n²) en cada render del Historial | Memoizar + agrupar por comercio\|monto |
| `persist()` reescribe ~25 llaves con todas las imágenes en cada cambio (67 llamadas) | Persistir solo llaves modificadas; imágenes a **IndexedDB** |
| `console.log` escribe `vp_log` en localStorage en cada log | Buffer en memoria, guardar al final |
| Sin `env(safe-area-inset-*)` → título bajo la Dynamic Island | Safe-area en header, nav y FAB |
| Confirmación doble al borrar; botón WhatsApp abre también el detalle | Quitar un `confirm`; `stopPropagation` |
| Áreas táctiles < 44pt; contrastes 1.9:1–2.6:1 | Ajustar CSS |
| 479 `style=""` inline repetidos | Extraer a clases |

---

## FASE 4 — Limpieza de deuda técnica (v6.2)

- **Retirar ~1,700 líneas de migrations** (≈90% de `loadState`): todas ya corrieron en el único dispositivo. Varias tuvieron efecto nulo (v5.44, v5.75, v5.78 corrieron sobre arreglos vacíos por el mismo bug 0.2).
- Borrar `vp_t_backup_v1/v2/v3` y `vp_st_backup_v1/v2/v3` (pueden ocupar ~4× la cuota con imágenes).
- Dedup de statements: no correr en cada arranque; no fusionar statements sin `cutDate`.
- Llave de duplicados descartados: incluir fechas/ids (hoy descartar "Starbucks $85" oculta todos los futuros).
- `purgeOldImages`: purgar por antigüedad sin importar lifecycle.
- Repo: mover los ~45 `fix_*.py` de un solo uso a `tools/archive/`; borrar `sw.js` huérfano y desregistrar cualquier SW viejo; `app.js` es un diagnóstico de v3.0, no la app.
- **Actualizar CLAUDE.md:** ya no existe el loader `text/plain`; el bloque principal pesa 162KB y funciona (la regla de 80KB no aplica hoy); hay 37 template literals anidados funcionando → re-evaluar las reglas Safari; version history desde v4.9.
- **Prueba automática de humo** (Playwright headless con datos de ejemplo): abre cada tab, verifica 0 errores JS → se agrega como paso en `validate_deploy.py`.

---

## FASE 5 — Funcionalidad (roadmap Brief 3, sobre base ya corregida)

1. **Auto-match por confianza (Pilar 1):** score (monto, días, comercio, tarjeta, moneda) ≥95% concilia solo; top-3 sugerencias; requiere Fase 1C.
2. **Wizard de Cierre de Mes (Pilar 2):** verificar → conciliar → categorizar en lote → reporte exportable; registro de cierre por ciclo de corte. Requiere 0.4, 1A.
3. **Card "Insights del mes" (Pilar 3)** con `claude-haiku-5-5` (costo marginal ~centavos/mes).

---

## Secuencia de deploys propuesta

| Versión | Contenido | Riesgo |
|---|---|---|
| ✅ v5.94 | Fase 0 completa — **desplegada y validada 28-nov** | Bajo |
| ✅ v5.95 | Fase 2A/2B (modelos 5.5) — **adelantada por decisión de Francisco, desplegada y validada 28-nov** | Medio |
| ✅ v5.96 | 1A + 1B — **desplegada y validada 28-nov** | Medio |
| ✅ v5.97 | 1D Gmail — **desplegada y validada 28-nov** | Bajo |
| ✅ v5.98 | 1C Conciliación — **desplegada y validada 28-nov** | Alto |
| ✅ v6.0 | Resto de Fase 2 — **desplegada y validada 28-nov** (+ hotfix v6.0.1 botón Cancelar) | Medio |
| ✅ v6.1 | Fase 3 — **desplegada y validada 28-nov** (IndexedDB queda como v6.1b opcional) | Bajo |
| ✅ v6.2 / v6.2.1 | Fase 4 limpieza + duplicados — **desplegadas y validadas 28-nov** | Medio |
| ✅ v6.3 | Fase 5 · Pilar 1: conciliación automática (60 cargos = 7 toques) — **desplegada 28-nov** | Medio |
| ✅ v6.4 | Fase 5 · Pilar 2: cierre de mes (wizard 4 pasos + reporte) — **desplegada 28-nov** | Medio |
| ✅ v6.5 | Fase 5 · Pilar 3: insights del mes — lista para desplegar | Bajo |
| (opcional) | v6.1b imágenes a IndexedDB | Medio |

## Decisiones pendientes de Francisco
1. Aprobar el orden de fases (¿arrancamos con v5.94?).
2. Modelos por tarea (tabla 2B) — balance costo/precisión.
3. ¿Migrar imágenes a IndexedDB (Fase 3)? Libera la cuota de localStorage pero es una migración de datos.
4. ¿Confirmas que tus presupuestos / MSI comprometidos desaparecen al reabrir la app? (valida el hallazgo #1 en campo).
