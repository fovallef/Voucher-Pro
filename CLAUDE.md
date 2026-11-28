# CLAUDE.md — VoucherPro Project Context

> This file is the authoritative context document for Claude Code.  
> Read this entirely before making any changes to the codebase.

---

## Project Overview

**VoucherPro** is a personal + business expense tracking PWA for Francisco Ovalle Félix (CDMX, México).  
- Scans physical payment vouchers via camera (Claude Vision API)
- Imports transactions from Gmail (Rappi, Uber Eats, DiDi Food, Amazon)
- Reconciles bank statements (PDF → Claude AI)
- Hosted on GitHub Pages: `https://fovallef.github.io/Voucher-Pro/`
- Installed as PWA on iPhone 17 Pro Max (iOS 18, Safari)

---

## Repository

```
github.com/fovallef/Voucher-Pro  (public, branch: main → GitHub Pages)
├── index.html          (~228KB) TODA la app: CSS + 4 bloques <script> inline + Chart.js CDN
├── validate_deploy.py  Gate pre-deploy (9 checks, incluye la suite de pruebas)
├── tests/              Suite Playwright (python3 tests/run_all.py) — simula Claude/Gmail/Google
├── tools/fixes/        Scripts de cambio históricos (uno por versión, se corren desde la raíz)
├── sw.js               "Kill switch": desregistra el Service Worker viejo (v5.85–5.89)
├── PLAN_MEJORAS_v6.md  Plan de mejoras vigente (auditoría nov 2026)
├── BRIEF_*/BUG_HUNT_*  Briefs de producto (Sebastián) y bug hunts (Kai)
├── README.md           Documentación para el usuario
└── CLAUDE.md           Este archivo
```

**Live URL:** `https://fovallef.github.io/Voucher-Pro/` · **Deploy:** ~2 min después del push a main

---

## CRITICAL — Safari iOS Constraints

> Violar estas reglas puede causar pantalla en blanco silenciosa en el iPhone de Francisco.

1. **Nunca pedir desinstalar/re-anclar la PWA** — se pierde localStorage (todos los datos).
2. **Template literals anidados** — la regla histórica era evitarlos; hoy existen ~37 y la app funciona en iOS 18. No agregar nuevos: usar helpers o concatenación.
3. **Destructuring en parámetros de arrow** (`([k,v])=>`) — prohibido (crash confirmado en IIFE). `validate_deploy.py` lo bloquea.
4. **Service Worker** — NO funciona en iOS PWA standalone; se usa el banner de versión (fetch de `index.html?_t=` cada 3 min).
5. **Tamaño de scripts inline** — la regla vieja de "<80KB" ya no aplica: el bloque principal mide ~135KB y funciona. El loader `text/plain` ya no se usa.
6. **Chart.js** se carga por CDN (cdnjs 4.4.0) antes del código de la app. Las gráficas reciben el *context* 2D.
7. **CSP** (v5.94): `connect-src` limitado a api.anthropic.com, gmail/googleapis, accounts.google.com, api.frankfurter.app. Un host nuevo debe agregarse ahí.
8. **`focus()` fuera de un gesto del usuario no abre el teclado en iOS** — por eso `_vpSetRoot` conserva el input enfocado en vez de re-crearlo.

---

## Architecture

### index.html
- `<head>`: metas PWA + CSP + `<style>` (tokens en `:root`, `--tx3:#8080a8`)
- Bloque 1 (~135KB): handlers globales de error/log, constantes, estado `S`, `persist`/`loadState`, cliente Claude, FSM, conciliación, render y pantallas
- Bloques 2–3: escaneo (imágenes), conciliación/PDF, CSV, Gmail
- Bloque 4: banner "Nueva versión" (compara `APP_VERSION` con el servidor)

### Render
- `render()` → `requestAnimationFrame(_doRender)`; `_doRender` arma el HTML de la pantalla y llama `_vpSetRoot(root, html)`, que guarda/restaura el scroll por pantalla y conserva el input enfocado si está en `_VP_KEEP_FOCUS`.
- `attachEvents()` re-engancha listeners en cada render (los que van a nodos persistentes deben usar `{signal:getSig()}` o un guard).
- Las gráficas se destruyen en cada render y `initCharts` las recrea (60 ms después).

### State Object `S`
```javascript
S = {
  tab, screen, entity,                 // navegación ('personal' | 'empresarial')
  apiKey, gmailClientId, gmailToken, gmailTokenExp,
  txs, statements, msiCommitments,     // datos
  pCards, eCards, msiCards, pCats, eCats, budgets,
  reconRes, cur, manualForm, txDetail, editModal, disputeModal,
  gmailResults, importedEmailIds, dismissedDupes, frictionLog,
  hFilter, histMonth, histSearch, dashMonth,
  loading, error, charts, _loaded      // _loaded: persist() se bloquea hasta terminar de cargar
}
```
Transacción: `lifecycle` es la fuente de verdad (`captured|matched|reconciled|disputed|resolved|cancelled|ignored`); `status` se deriva con `txStatus()` en cada `persist`. Cambios de estado → `transitionTx()`. Reembolso = `isRefund` (montos con signo vía `txAmt()`).

### localStorage Keys
| Key | Contenido |
|---|---|
| `vp_k` | API key de Anthropic (no va en el respaldo JSON) |
| `vp_t` | Transacciones (incluye imágenes b64) |
| `vp_st` | Estados de cuenta (con `statement_txs`, `msi_charges`, `paidAt`) |
| `vp_pc` / `vp_ec` | Categorías personal / empresarial |
| `vp_pcd` / `vp_ecd` | Tarjetas personal / empresarial (`{name,cutDay}`) |
| `vp_msi` | Tarjetas con MSI |
| `vp_msic` | Compromisos MSI |
| `vp_bg` | Presupuestos por categoría |
| `vp_en` | Perfil activo |
| `vp_gcid` / `vp_emids` / `vp_gmr` | Gmail: Client ID / IDs procesados / resultados pendientes |
| `vp_recon` | Conciliación en curso |
| `vp_dd` | Duplicados descartados (`p:idA|idB` por par; llaves viejas `comercio|monto`) |
| `vp_ac` | `'0'` desactiva la alta automática de cargos del estado de cuenta (por defecto activa) |
| `vp_cls` / `vp_clw` / `vp_cls_snz` | Cierres de mes registrados (`{month,entity,closedAt,minutes,daysAfter,total}`) / wizard en curso / "Ahora no" del banner |
| `vp_insd` | Insights ocultados (`tipo|id|mes`) |
| `vp_ndr` | "Gastos que se repiten": `{m,a,label}` nunca se marcan como duplicados (ej. donación semanal) |
| `vp_fl` | Diario de fricción |
| `vp_hf` / `vp_hm` / `vp_hs` | Filtros del Historial |
| `vp_log` | Últimos 100 logs `[VoucherPro]` (diagnóstico) |
| `vp_last_audit*` | Throttle de la auditoría de invariantes |
| `vp_v5xx_*`, `vp_v596_unc_fix`, `vp_v62_cleanup`, `vp_gv8` | Banderas de migraciones ya ejecutadas — NO borrar (evitan re-ejecución si se regresa a una versión vieja) |

## Credentials & Config

| Item | Value |
|---|---|
| Google OAuth Client ID | `497771173219-3nimahamn6rb2jtnmlvc0nru1btbjrqk.apps.googleusercontent.com` |
| Google OAuth authorized origin | `https://fovallef.github.io` |
| Google OAuth test user | `frovfe@gmail.com` |
| Google OAuth status | Testing mode (not published) |
| WhatsApp facturación Clara | `+525629152062` |
| Anthropic models (v5.95+) | `claude-sonnet-5-5` (scan, PDF) · `claude-haiku-5-5` (Gmail, test) — ver `VP_AI` |

---

## Personal Cards
`American Express, BBVA, Santander, Banamex, Morgan Stanley`

## Business Cards
`Clara`

## MSI Cards (Meses Sin Intereses)
`American Express, BBVA, Banamex`

---

## Key Functions

| Función | Propósito |
|---|---|
| `_claudeReq(task,msgs,maxTok,schema)` | Cliente Claude: modelo/effort por tarea (`VP_AI`), reintentos, timeout, structured outputs, red de seguridad |
| `callClaude` / `callClaudePDF` | Envoltorios de `_claudeReq` (`VP_SCHEMA.scan/pdf/email`) |
| `doImg(e)` | Escaneo de voucher (`resizeForAPI` 1568px para Claude, `compressImage` 720px para guardar) |
| `doPDF(e)` | Estado de cuenta → `reconMatch()` (puntuación + 1:1 + sugerencias) |
| `_vpToast(msg)` | Aviso flotante reutilizable (v6.6.1) |
| `_rcPrep` / `_rcPickRows` / `_rcMsiN` | Vinculación manual (v6.6): MSI por proporción, alias `tx.stmtAlias` |
| `reconMatch` / `_rcEval` / `_rcLoose` | Motor de conciliación: vínculos automáticos con `conf` %, top-3 `cands` con %, parcialidad MSI `msi_of`; `doPDF` da de alta lo que no tiene candidatos (`needsReview`, `autoCreated:'stmt'`) |
| `doGmailImport()` | Gmail paginado y en paralelo (`_pool`, 4), marca procesado solo si la clasificación es válida |
| `parseEmail(em)` | Clasificación de correo (Haiku 5.5, esquema con enum) |
| `transitionTx` / `applyEffects` | Máquina de estados de transacciones |
| `auditInvariants` / `repairInvariants` | Invariantes I1–I5 de vínculos tx ↔ estado de cuenta |
| `processRecurring()` | Instancias mensuales/anuales de recurrentes (persiste si crea) |
| `detectDupes` / `_dupPair` | Duplicados: mismo perfil, tarjeta, moneda, signo, monto exacto, comercio y ≤2 días; excluye recurrentes, conciliados a renglones distintos, reglas `S.dupRules` y pares descartados |
| `rSubs` / `_subsList` / `_subsMonthly` / `_subsLast` / `_subsNext` | Pantalla Mis suscripciones (v6.7) |
| `_rcSubSuggest` / `_rcSubInstance` / `_rcDoLink` | Sugerencias de suscripción en Conciliar y vínculo creando el cargo del mes (v6.8.1–v6.9) |
| `_subPrice` / `_subApplyPrice` / `_subTmplOf` | Precio vigente por mes, cambio retroactivo, plantilla de una instancia (v6.8) |
| `_insList` / `_insCard` | Tarjeta "Insights del mes" del Dashboard |
| `rClose` / `attachClose` / `_mcReport` | Wizard de cierre de mes y reporte ejecutivo (`_mcReportMD` para Markdown) |
| `rDupReview` / `_dupGroups` | Pantalla Config → Revisar duplicados (decisión por grupo; nada se borra en bloque) |
| `isDupe` | Anti-duplicado al importar (Gmail/recurrentes), ventana de 3 días |
| `txAmt` / `inSpend` / `cutOn` | Monto con signo / si cuenta como gasto / fecha de corte ajustada a fin de mes |
| `localISO` / `pDate` / `td` / `cm` / `pm` | Fechas en hora local (NUNCA `toISOString()` para fechas de calendario) |
| `doBackupJSON` / `doRestoreJSON` | Respaldo completo de todas las llaves `vp_*` |
| `_vpSetRoot` / `_vpMorph` | Render que conserva foco y scroll |
| `sj(raw)` | Parser JSON tolerante (fences y prosa) |
| `esc(s)` / `h(s)` | Escape HTML — usar en TODO dato que venga de Claude, correo, PDF o usuario |

---

## Release Protocol

```bash
# NUNCA pedir a Francisco desinstalar o re-anclar la PWA — se pierden los datos
# 1. Escribir tools/fixes/fix_vX_Y.py (reemplazos exactos con verificación de conteo) y correrlo desde la raíz
python3 tools/fixes/fix_vX_Y.py
# 2. Gate: sintaxis, patrones Safari, tamaño y suite de pruebas (23 pruebas, ~1.5 min)
python3 validate_deploy.py          # EXIT 1 = bloqueado
# 3. Commit en la rama de trabajo; publicar a main solo con aprobación explícita de Francisco
git push origin HEAD:main
# 4. Francisco: tocar "Actualizar" en el banner (o cerrar y reabrir) y verificar APP_VERSION
```
Si un cambio toca datos del usuario: pedir primero un respaldo JSON (⚙️ Config → 🛟 Respaldo completo).

## v4.5 Features (implemented May 9, 2026)

- **Dashboard tab primero** — reordenado como tab default
- **FAB escaneo persistente** — botón flotante 📷 siempre visible, abre cámara directamente
- **Navegador de mes en historial** — botones ‹ › para navegar entre meses, label con nombre del mes
- **Resumen mensual** — card con total MXN/USD y número de transacciones por mes
- **Buscador en historial** — input de búsqueda por nombre de comercio o tarjeta
- **Swipe-to-delete** — deslizar fila en historial revela botón 🗑️ (touch events)
- **Estados :active CSS** — feedback táctil en filas, botones nav, stats boxes
- **Monto más prominente** — refunds en verde, montos visualmente resaltados
- **Header gradiente** — fondo degradado indigo en header
- **Velocidad de gasto** — Dashboard muestra proyección al cierre del mes
- **Presupuestos por categoría** — Config permite definir límites; Dashboard muestra barra de progreso por categoría con colores semáforo
- **Fix Amex PDF** — pdfPrompt ahora incluye instrucción JSON-only crítica + formato narrativo Amex MX explícito → Claude siempre devuelve JSON válido

## v4.6 Features (implemented May 10, 2026)

- **Gmail: fallthrough a prompt completo si fast-path devuelve amount=0** — antes devolvía cargo_real con monto 0; ahora cae al prompt completo para extraer monto correctamente
- **Gmail: prompt mejorado** — amtQ usa `150.00` como ejemplo numérico (antes `monto_numerico` literal confundía a Claude); instrucción explícita para buscar monto
- **Gmail: FORMATOS ampliados** — agrega secciones Amazon y Stripe/Servicios con patrones de clasificación; reglas más estrictas para evitar false positives (shipping, order received, etc.)
- **Gmail: extractAmount +6 patrones** — order total, grand total, importe, monto, subtotal, amount charged
- **Gmail: 60 días** — window de búsqueda extendido de 45 a 60 días
- **Gmail: reset automático historial en v4.6** — `vp_gv6` key: primer load limpia `vp_emids` para re-parsear todos los correos con la lógica mejorada
- **Duplicados: dismiss por par** — banner interactivo con "✓ No es duplicado" (persiste en `vp_dd`) y "🗑 Eliminar el más nuevo"
- **Chart Por Tarjeta: brace fix** — `bChart` estaba fuera de `initCharts()` por llave extra; resuelto

---

## Known Issues / Watch Out

- **Tamaño de index.html** — ~307KB (314,200 bytes) tras v6.9; el gate avisa a 400KB (límite propio, no de iOS). Mover estilos inline repetidos a clases ahorraría solo ~3KB.
- **Imágenes en localStorage** — desde v6.0 cada voucher guarda ~30–80KB; la cuota de iOS es ~5MB. Pendiente opcional: mover imágenes a IndexedDB (v6.1b).
- **Estado de cuenta repetido**: si Claude lee distinto la tarjeta o el corte, los cargos ya conciliados se marcan `dupOf` en vez de duplicarse (v6.5.1). Límite: un cargo idéntico (monto, comercio, ≤5 días) anterior al corte del otro estado se asume repetido; el usuario lo corrige con "Es nuevo".
- **Sugerencias rechazadas** ("No es") en conciliación reaparecen si se vuelve a subir el mismo estado de cuenta.
- **Propagación MSI estado→tx** (`tx.msi` desde `msi_charges`) no es automática en `doPDF`; la parcialidad sí se reconoce (`msi_of`), y desde v6.6.2 también en estados ya cargados.
- **Gmail**: correos con fallo se reintentan en la próxima importación; los clasificados como "otro" quedan marcados (borrar `vp_emids` para re-procesar todo).
- **`r.children.length===0`** en el handler de `unhandledrejection` puede no mostrar el error si el root tiene contenido.
- **Advertencias conocidas de validate_deploy**: template literal dentro de `${}` y una asignación directa de `t.lifecycle` (re-subida de estado, intencional).

---

## Email Samples Seen (Rappi MX)

### Type: pedido_programado (IGNORE)
- From: "Recibos de Rappi"  
- Subject: "Order Programada"  
- Body: "tu pedido ha sido creado con éxito", "Total costos: $592.90", "Descuentos: $21.90"  
- → NOT charged yet. Correctly ignored.

### Type: cargo_real (IMPORT)
- From: "Recibos de Rappi"  
- Subject: "Tu pedido de OFFICE DEPOT, 110 - SANTA FE fue entregado"  
- Body: "Pedido entregado", "Total pagado: $571.00"  
- → Actually charged. **Fixed in v4.4** via `preClassifySubject` (subject contains "fue entregado" → cargo_real without Claude) and `cleanEmailBody` (strips promo banner HTML before sending to Claude).

**Root cause of past misclassification:** HTML body started with ChatGPT promo banner, diluting the signal before Claude read the order data. Now resolved.

---

## Voucher Scanning — Terminals Known to Work

| Terminal | Merchant field | Amount field | Date field |
|---|---|---|---|
| Getnet | Line 1-3 (NOT "Getnet") | "Importe $X MXN" | "Fecha: DD/MM/AAAA HH:MM:SS" |
| Clip | Business name at top | "Monto $X" | "Fecha" |
| iZettle/Zettle | Business name | "Total $X" | Date field |
| Amex/bank vouchers | Merchant line | "Importe"/"Total" | Date line |

**TECH/MasterCard** in card type → Clara corporate card (empresarial profile)

---

## Development Workflow for Claude Code

```bash
# Los cambios se hacen con un script Python de reemplazos exactos (el código está minificado en index.html)
python3 tools/fixes/fix_vX_Y.py      # aborta sin escribir si un reemplazo no coincide
python3 validate_deploy.py            # incluye tests/run_all.py
# Para leer el código: extraer los <script> y formatear con prettier (instalado en las sesiones de Claude Code)
```
Las pruebas (`tests/*.js`) levantan Chromium headless contra `http://127.0.0.1:8765` (run_all.py inicia el servidor) y simulan Claude/Gmail/Google con `page.route`, así que no gastan tokens ni requieren llaves.

---

## Team & Deploy Process (as of May 10, 2026)

All changes to VoucherPro go through this mandatory 4-step gate:

```
1. Alex    — Implements the change via Python fix script (string replacement in index.html)
2. Valentina — Runs: python validate_deploy.py
              → EXIT 1 (errors) = BLOCKED, Alex must fix
              → EXIT 0 with warnings = Marco reviews flagged patterns
              → EXIT 0 clean = proceed
3. Marco   — Reviews any Safari/iOS warnings from Valentina's report (APROBADO / RECHAZADO / CONDICIONAL)
4. Watson  — Logic & QA review (semantic correctness, edge cases, regressions)
5. Deploy  — git push origin main → GitHub Pages (~2 min)
```

### AI Team Members

| Member | Role | Activates when |
|---|---|---|
| **Jarvis** | Orchestrator | Always — coordinates all tasks |
| **Alex** | Senior Developer | Any code change in index.html |
| **Valentina** | DevOps & QA | After every Alex implementation, before deploy |
| **Marco** | Safari/iOS Specialist | Valentina flags Safari pattern warnings |
| **Watson** | Senior Researcher / QA | Logic review, deep investigation, pre-deploy semantic check |
| **Lucy** | HR | New team member recruitment |

### validate_deploy.py

Pre-deploy gate — runs 9 checks on index.html:
1. Extracts `<script>` blocks
2. Node.js syntax check (`node --check`) — skipped if Node not available
3. Brace balance `{` / `}`
4. Safari-forbidden pattern scan (errors block, warnings require Marco review)
5. Backtick balance in `rReconResult`
6. `APP_VERSION` present
7. File size < 400KB
8. Migration blocks sin persist
9. Suite de pruebas automáticas (`tests/run_all.py`, requiere Node + Playwright; `--sin-pruebas` la omite con advertencia)

**Safari-forbidden patterns (ERROR level — always block deploy):**
- `const const` / `let let` / `var var` — double declaration SyntaxError
- `([k,v])=>` destructuring inside IIFE `+(()=>{...})()` — confirmed Safari crash

**Warning patterns (require Marco review before deploy):**
- `([x,y])=>` general destructuring — safe in `return\`...\`` context, crash in IIFE context
- Template literal inside `${}` — check for true nesting
- `async *` generators — iOS support varies
- `import()` dynamic — not supported in PWA context

---

## Francisco's Profile (for context)

- **Role:** Director General, ONESEC (ciberseguridad CDMX/LATAM)
- **Device:** iPhone 17 Pro Max, iOS 18
- **Technical level:** Non-developer — cannot run local dev tools
- **Language:** Spanish preferred, technical English OK
- **Preference:** Decisive, structured, actionable responses
- **App usage:** Personal finance tracking, both personal and business expenses

---

## Version History

| Version | Date | Key changes |
|---|---|---|
| v6.9 | Nov 28, 2026 | Vincular a una suscripción aunque no exista el registro de ese mes (caso "MERCADOPAGO*MAX" en estado de mayo; `processRecurring` solo crea el mes en curso). `_rcSubSuggest`: palabra exacta del nombre/alias de una suscripción activa (sin intermediarios `_RC_AGG`: Mercado Pago, PayPal, Clip…) y sin registro a ≤12 días → candidato `sub:<id>` (`subNew`). `_rcDoLink('sub:…')` usa el registro del mes o crea la instancia (`_rcSubInstance`, provisional `_tmpNew` hasta vincular; se descarta al cancelar/salir/arrancar). Alias también en la plantilla. Buscador 🔗: sección "🔁 Tus suscripciones". Botón "Es una suscripción recurrente" ofrece la existente para no duplicar. |
| v6.8.2 | Nov 28, 2026 | Conciliar: al vincular un cargo de suscripción con monto distinto se abre un panel en la tarjeta (`_rcSubPanel`, `S._rcSubAsk`) en lugar de diálogos: "Cambió el precio a $X desde [mes ▾]" (del mes del cargo hacia atrás hasta el inicio de la suscripción → `_subApplyPrice` retroactivo) o "Fue solo este cargo". Flujo único `_rcDoLink` para "Sí" y buscador 🔗. Gate: límite propio de tamaño 300KB → 400KB. |
| v6.8.1 | Nov 28, 2026 | Conciliar sugiere la suscripción del mismo nombre con monto distinto (`_rcSubSuggest`: plantilla/instancia no conciliada, mismo perfil/moneda, tarjeta si se identifica, ≤12 días, nombre o alias, cualquier diferencia de monto; marca "🔁 Suscripción · monto distinto"). Corre al final de `reconMatch` (antes de la alta automática) y al abrir un estado ya cargado; "Ninguno de estos" se recuerda (`candNo`). Al vincular: Aceptar = cambió el precio (v6.8, desde el mes del cargo); Cancelar = solo este cargo toma el monto del estado. |
| v6.8 | Nov 28, 2026 | Cambiar precio de suscripción con vigencia (pedido de Francisco): `tx.prices=[{from:'YYYY-MM',amount}]` en la plantilla y `_subPrice(t,mes)`; `processRecurring` genera con el precio del mes. `_subApplyPrice` retroactivo: desde el mes elegido, cargos no conciliados → nuevo precio; conciliados → monto de su renglón si coincide (±1%); meses anteriores intactos; bitácora `priceLog`. UI "✏️ Cambiar precio" en Mis suscripciones y en el detalle; Conciliar pregunta "¿X cambió de precio?" si el cargo difiere. Bug corregido: editar el monto de la plantilla generaba una instancia duplicada del mes (`_same` exigía mismo monto) → instancias con `recurringParentId` (las viejas se etiquetan solas). |
| v6.7 | Nov 28, 2026 | Pantalla "🔁 Mis suscripciones" (`rSubs`/`attachSubs`, `S.tab='settings'`, `S.screen='subs'`): plantillas recurrentes activas del perfil ordenadas por costo mensual, totales mes/año por moneda (anuales 1/12), próximo cargo (`_subsNext`), último cargo real visto (`_subsLast`: estado de cuenta/Gmail/voucher; ⚠️ >60 días, >400 si anual), canceladas plegables; fila → detalle con "← Mis suscripciones" (`S._fromSubs`). Acceso: tarjeta del Dashboard (tocable) y botón en Config. Dashboard: total mensual cuenta anuales como 1/12 (`_subsMonthly`). Solo lectura. |
| v6.6.2 | Nov 28, 2026 | Compra MSI conciliada → sus mensualidades en estados de cuenta YA cargados y pendientes se vinculan solas (`_rcMsiPropagate`: mismo perfil/tarjeta/moneda, monto total/N ±1%, comercio o alias `stmtAlias`, fecha entre compra−3 días y N+1 meses, 1 por estado). Corre al vincular (el aviso dice cuántas) y en cada arranque (`_rcPropagateAll`, vía setTimeout porque vive en el bloque 3; idempotente). |
| v6.6.1 | Nov 28, 2026 | Aviso flotante "✅ Vinculado: cargo → registro (· N MSI)" al vincular desde el buscador 🔗, el "Sí" de candidatos o la sugerencia "¿Es este?" (`_vpToast`, `_rcToast`; 4 s, fuera del root). Pedido de Francisco. |
| v6.6 | Nov 28, 2026 | Conciliar: vincular manualmente un cargo con un registro de otro nombre (terminal Mercado Pago/Clip/Getnet): botón "🔗 Es un registro que ya tengo" en no reconocidos y "Era un registro que ya tenía" en altas automáticas (la borra y vincula); buscador por comercio/monto (`_rcPickRows`/`_rcPickPanel`); si el total = N × cargo pregunta y marca N MSI (`_rcMsiN`, tolerancia 0.2%/máx $1); aprende el nombre del estado en `tx.stmtAlias` → las siguientes mensualidades se concilian solas; candidato automático total = N × mensualidad. |
| v6.5.2 | Nov 28, 2026 | Conciliar: estados de cuenta en dos secciones ordenadas por fecha de corte (`_stmtSections`): "⏳ Pendientes de conciliar" del más antiguo al más reciente y "📄 Historial" del más reciente al más antiguo (pedido de Francisco). |
| v6.5.1 | Nov 28, 2026 | Protección contra estado de cuenta subido dos veces sin reconocerse como el mismo (tarjeta o corte mal leídos): cargo no reconocido con registro conciliado en OTRO estado (monto exacto, ≤5 días, comercio o ≤2 días, misma tarjeta si se identifica, fecha no posterior al corte del otro estado) se marca `ignored` + `dupOf`; sección "ya registrados" con "Es nuevo"; si son ≥50%, aviso y "Quitar esta subida duplicada". Corre con o sin alta automática. |
| v6.5 | Nov 28, 2026 | Insights del mes (Brief 3, Pilar 3), cálculo local: categoría que crece >30% (mín. $500 y +$300; mes en curso vs mismos días del anterior), MSI en su última mensualidad (capacidad liberada), suscripción sin cargo real 60+ días con estado de cuenta reciente de su tarjeta; máx. 3, "Ocultar" (`vp_insd`). Se descartó mover estilos inline a clases (ahorro ~3KB, 1%). |
| v6.4 | Nov 28, 2026 | Cierre de mes (Brief 3, Pilar 2): wizard `rClose` de 4 pasos (Verificar · Conciliar · Categorizar · Confirmar) en Dashboard; banner días 1–5 con "Ahora no" (`vp_cls_snz`) y liga permanente con métrica; categorías sugeridas por historial (`_mcSuggest`) + IA (`VP_AI.cat`, Haiku 5.5); reporte ejecutivo con descarga Markdown e impresión/PDF (`body.vp-print`); cierres en `vp_cls`, avance en `vp_clw`. |
| v6.3 | Nov 28, 2026 | Conciliación automática (Brief 3, Pilar 1): confianza % en vínculos; top-3 candidatos con % (`_rcLoose`: con nombre común hasta 30% de diferencia, sin nombre ≤2% y ≤5 días; otra tarjeta solo con coincidencia fuerte, máx. 55%); alta automática de cargos sin candidatos como `needsReview` (excepto parcialidades MSI, créditos y posibles disputas), interruptor `vp_ac`, deshacer; Historial: insignia y filtro "📋 Por verificar", verificar todos. Prueba de 60 cargos: 7 toques. |
| v6.2.1 | Nov 28, 2026 | Duplicados (reporte de Francisco: VEA Ministries, donación semanal): criterio único `_dupPair` (monto exacto, ≤2 días, tarjeta/moneda/signo, no recurrentes, no conciliados a renglones distintos); Config abre revisión caso por caso (ya no borra en bloque); "Gastos que se repiten" (`vp_ndr`); descarte por par en Historial. |
| v6.2 | Nov 28, 2026 | Limpieza: −30 migraciones (~35KB, 13% del archivo), lecturas duplicadas fuera, dedup de estados ya no fusiona estados sin fecha de corte, borrado único de respaldos internos v1–v3 (`vp_v62_cleanup`), SW viejo desregistrado + `sw.js` kill switch; `tests/run_all.py` (11 pruebas) como check 9 de validate_deploy; fix scripts a `tools/fixes/`; `app.js` (diagnóstico v3) eliminado. |
| v6.1 | Nov 28, 2026 | UX/rendimiento: gráficas destruidas en cada render; render `_vpSetRoot` conserva el input enfocado (`_VP_KEEP_FOCUS`, morph sin sacarlo del DOM → teclado iOS no se cierra) y el scroll por pantalla; `detectDupes` agrupado (3000 txs: 29s → 54ms); safe-area iOS; una sola confirmación al borrar; WhatsApp sin abrir detalle; áreas táctiles ampliadas; `--tx3` #8080a8 (WCAG AA). |
| v6.0.1 | Nov 28, 2026 | Hotfix: botón "✖ Cancelar" de Revisar extracción no respondía (dos botones con `id="cancelBtn"` desde v5.50). Nueva prueba `tests/ids_duplicados.js`. |
| v6.0 | Nov 28, 2026 | Eficiencia: structured outputs (`VP_SCHEMA` scan/pdf/email vía `output_config.format`, con reintento sin esquema si la API lo rechaza); imagen a Claude redimensionada 1568px q0.85 (`resizeForAPI`), guardada 720px q0.5; Gmail en paralelo (`_pool`, 4 a la vez, renovación de sesión compartida); prompt PDF solo pendientes de 120 días. |
| v5.98 | Nov 28, 2026 | (Validado en iPhone) Conciliación: motor `reconMatch` (perfil+tarjeta+moneda+signo, ±$1/1%, stopwords, puntuación y asignación 1:1); matches de Claude validados o convertidos en sugerencia "¿Es este?" (Sí/No); excluye disputados/ignorados/cancelados y conciliados con otro estado; parcialidad MSI reconocida (`msi_of`) sin alta doble; re-subida conserva `paidAt` y re-vincula; compromisos MSI sin duplicados con inicio desde corte; Alta/Recurrente/Disputa heredan tarjeta y moneda. |
| v5.97 | Nov 28, 2026 | (Validado en iPhone) Gmail: marcar procesado solo con clasificación válida; token con expiración + reintento 401; error real si todas las búsquedas fallan; paginación; UTF-8; moneda detectada en cuerpo; fecha del encabezado; prioridad de montos; perfil activo y categoría válida; cancelar detiene la corrida; EUR→MXN. |
| v5.96 | Nov 28, 2026 | Cifras: reembolsos restan (`txAmt`), canceladas/ignoradas fuera (`inSpend`), recurrentes solo plantillas, proyección solo mes en curso sin extrapolar MSI, corte 29–31 (`cutOn`), forecast MXN/USD separado; FSM status derivado; cancelar suscripción ya no cancela el cargo (migración `vp_v596_unc_fix`). Validado en iPhone. |
| v5.95 | Nov 28, 2026 | Modelos por tarea: Sonnet 5.5 (vouchers, PDF) y Haiku 5.5 (Gmail, prueba de key) vía `_claudeReq` (lee solo bloques text, stop_reason, reintentos/backoff, timeout, fallback de servidor). Validado en iPhone. |
| v5.94 | Nov 28, 2026 | Hotfix integridad (PLAN_MEJORAS_v6 Fase 0): carga de llaves antes del persist global + guard `S._loaded`; XSS esc()+CSP; fechas locales `localISO`/`pDate`; processRecurring sin duplicados; respaldo JSON completo. Validado en iPhone. |
| v4.9–v5.93 | May 2026 | Ver BRIEF_2/3/4_SEBASTIAN.md y BUG_HUNT_KAI_00x.md |
| v4.8 | May 11, 2026 | Fix: eliminate ALL arrow destructuring params (([,l])=>, ([k,v])=>, ([v,l])=>); no-cache meta tags for PWA; Sofía onboarded as Lead UX/UI Designer |
| v4.7 | May 10, 2026 | MSI tracking (pdfPrompt detection, reconciliation section, dashboard card, persistence); card filter History; fix: reconciled txs in PDF context; fix: double-const Safari crash; fix: ([k,v])=> IIFE Safari crash; validate_deploy.py pre-deploy gate |
| v4.6 | May 10, 2026 | Gmail: amount fallthrough, prompt mejorado, +Amazon/Stripe formats, extractAmount+6, 60 días, auto-reset historial; duplicate dismiss; chart fix |
| v4.5 | May 9, 2026 | Dashboard first, FAB escaneo, month nav + search + summary in history, swipe-to-delete, spending velocity, budgets per category, Amex PDF fix |
| v4.4 | May 9, 2026 | PDF beta header fix, API widget (test/tokens/billing), history editing, Gmail expanded (Stripe/1Password/Amazon refined), email pre-classification, regex amount extraction |
| v4.3 | Apr 13, 2026 | Gmail OAuth, statement history, Meli+, Safari fix |
| v4.2 | Apr 2026 | Gmail foundation, refund detection |
| v4.1 | Apr 2026 | Statement history log, interest categories |
| v4.0 | Apr 2026 | Two-pass scanning, Getnet/iZettle prompt |
| v3.x | Apr 2026 | Split architecture (index.html + app.js) |
| v2.x | Apr 2026 | Single-file, Gmail integration start |
| v1.x | Apr 2026 | Initial version |
