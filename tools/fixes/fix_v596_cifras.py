#!/usr/bin/env python3
"""
fix_v596_cifras.py - Fase 1A + 1B del PLAN_MEJORAS_v6.md (cifras correctas)

1A Dashboard / forecast
  - txAmt(t): monto con signo (reembolso = negativo) -> los reembolsos de voucher ya no suman como gasto
  - inSpend(t): excluye transacciones canceladas/ignoradas de totales, categorias, graficas y presupuestos
  - "Recurrentes mensuales": solo plantillas activas (antes sumaba todas las instancias historicas)
  - Proyeccion de gasto: solo en el mes en curso; compras MSI no se extrapolan
  - MSI "Mes X de N": fecha de inicio leida como fecha local (antes UTC -> mes corrido)
  - Fecha de corte 29-31: se ajusta al ultimo dia del mes (antes saltaba al mes siguiente y el forecast daba $0)
  - Forecast por tarjeta: solo MXN en el total, USD aparte; reembolsos restan; fechas locales
  - Auditoria: cargos no reconocidos contados solo del perfil activo
1B Maquina de estados
  - persist(): status SIEMPRE derivado de lifecycle (la rama de "resync" no hacia nada)
  - Cancelar suscripcion solo apaga la recurrencia; ya no cancela el cargo real original
  - Migracion v5.96: repara suscripciones canceladas con la logica anterior
"""
import re, sys

with open('index.html', 'r', encoding='utf-8') as f:
    c = f.read()
orig_len = len(c)


def rep(old, new, count=1, label='', seg=None):
    """Reemplazo con verificacion. seg=(inicio,fin) limita el reemplazo a una funcion."""
    global c
    if seg:
        a = c.find(seg[0]); b = c.find(seg[1], a + 1)
        if a < 0 or b < 0:
            print(f'FAIL [{label}]: segmento no encontrado'); sys.exit(1)
        part = c[a:b]
        n = part.count(old)
        if n != count:
            print(f'FAIL [{label}]: esperaba {count} en segmento, encontre {n}. Aborto.'); sys.exit(1)
        c = c[:a] + part.replace(old, new) + c[b:]
    else:
        n = c.count(old)
        if n != count:
            print(f'FAIL [{label}]: esperaba {count}, encontre {n}. Aborto.'); sys.exit(1)
        c = c.replace(old, new)
    print(f'OK   [{label}] x{count}')


DASH = ("function rDash(){", "function initCharts(")
CHARTS = ("function initCharts(", "function rSettings(")
FC = ("const _fcRows=_fcCards", "const _nextLabel=")

# ---------------------------------------------------------------- helpers
rep("const td=()=>localISO();",
    "const td=()=>localISO();"
    "const txAmt=t=>{const a=parseFloat(t.amount||0)||0;return t.isRefund?-Math.abs(a):a;};"
    "const inSpend=t=>t.lifecycle!=='cancelled'&&t.lifecycle!=='ignored';"
    "const cutOn=(y,m,d)=>new Date(y,m,Math.min(d,new Date(y,m+1,0).getDate()));",
    label='helpers txAmt/inSpend/cutOn')

# ---------------------------------------------------------------- Dashboard
rep("const mxn=S.txs.filter(t=>t.entity===S.entity&&t.date?.startsWith(dm)&&t.currency==='MXN');"
    "const pmxn=S.txs.filter(t=>t.entity===S.entity&&t.date?.startsWith(dpm)&&t.currency==='MXN');"
    "const usd=S.txs.filter(t=>t.entity===S.entity&&t.date?.startsWith(dm)&&t.currency==='USD');",
    "const mxn=S.txs.filter(t=>t.entity===S.entity&&t.date?.startsWith(dm)&&t.currency==='MXN'&&inSpend(t));"
    "const pmxn=S.txs.filter(t=>t.entity===S.entity&&t.date?.startsWith(dpm)&&t.currency==='MXN'&&inSpend(t));"
    "const usd=S.txs.filter(t=>t.entity===S.entity&&t.date?.startsWith(dm)&&t.currency==='USD'&&inSpend(t));",
    label='dash filtros mxn/pmxn/usd', seg=DASH)
rep("t.entity===S.entity&&t.isRecurring&&t.currency==='MXN')",
    "t.entity===S.entity&&t.isRecurring&&!t.isRecurringInstance&&inSpend(t)&&t.currency==='MXN')",
    label='recurrentes: solo plantillas activas', seg=DASH)
rep("s+parseFloat(t.amount||0)", "s+txAmt(t)", count=7, label='dash sumas con signo', seg=DASH)
rep("const velocity=dayNum>0?Math.round(tot/dayNum*daysInM):0;",
    "const _msiTot=mxn.filter(t=>parseInt(t.msi)>1).reduce((s,t)=>s+txAmt(t),0);"
    "const velocity=(isCurMon&&dayNum>0)?Math.round(_msiTot+(tot-_msiTot)/dayNum*daysInM):0;",
    label='proyeccion solo mes en curso, sin extrapolar MSI', seg=DASH)
rep("new Date(c.startDate||'')", "pDate(c.startDate||'')", count=2, label='dash MSI startDate local', seg=DASH)

# ---------------------------------------------------------------- Graficas
rep("const mxn=S.txs.filter(t=>t.entity===S.entity&&t.date?.startsWith(_dmc)&&t.currency==='MXN');",
    "const mxn=S.txs.filter(t=>t.entity===S.entity&&t.date?.startsWith(_dmc)&&t.currency==='MXN'&&inSpend(t));",
    label='graficas filtro', seg=CHARTS)
rep("s+parseFloat(t.amount||0)", "s+txAmt(t)", count=2, label='graficas sumas con signo', seg=CHARTS)
rep("new Date(_cmt.startDate||'')", "pDate(_cmt.startDate||'')", label='editar MSI startDate local', seg=CHARTS)

# ---------------------------------------------------------------- Fecha de corte + forecast
rep("function nextCutDate(day){const now=new Date();let d=new Date(now.getFullYear(),now.getMonth(),day);"
    "if(d<=now)d=new Date(now.getFullYear(),now.getMonth()+1,day);",
    "function nextCutDate(day){const now=new Date();let d=cutOn(now.getFullYear(),now.getMonth(),day);"
    "if(d<=now)d=cutOn(now.getFullYear(),now.getMonth()+1,day);",
    label='nextCutDate dia 29-31')
rep("let _nextCut=new Date(_now.getFullYear(),_now.getMonth(),_cd);if(_nextCut<=_now)_nextCut=new Date(_now.getFullYear(),_now.getMonth()+1,_cd);"
    "let _prevCut=new Date(_nextCut.getFullYear(),_nextCut.getMonth()-1,_cd);",
    "let _nextCut=cutOn(_now.getFullYear(),_now.getMonth(),_cd);if(_nextCut<=_now)_nextCut=cutOn(_now.getFullYear(),_now.getMonth()+1,_cd);"
    "let _prevCut=cutOn(_nextCut.getFullYear(),_nextCut.getMonth()-1,_cd);",
    label='forecast ventana de corte', seg=FC)
rep("const _td=new Date(t.date);", "const _td=pDate(t.date);", label='forecast fecha local', seg=FC)
rep("const _sum=_wtxs.reduce((a,t)=>a+Math.abs(parseFloat(t.amount||0)),0);",
    "const _sum=_wtxs.filter(t=>(t.currency||'MXN')==='MXN').reduce((a,t)=>a+txAmt(t),0);"
    "const _usdF=_wtxs.filter(t=>t.currency==='USD').reduce((a,t)=>a+txAmt(t),0);",
    label='forecast MXN con signo + USD aparte', seg=FC)
rep("t.card===c.name&&t.isRecurring&&!t.isRecurringInstance)",
    "t.card===c.name&&t.isRecurring&&!t.isRecurringInstance&&inSpend(t)&&(t.currency||'MXN')==='MXN')",
    label='forecast recurrentes activas MXN', seg=FC)
rep("const _tmplMonth=new Date(tmpl.date).getMonth();", "const _tmplMonth=pDate(tmpl.date).getMonth();",
    label='forecast anual fecha local', seg=FC)
rep("'<p style=\"font-size:18px;font-weight:700;margin-top:4px\">'+fS(_sum+_pendRec)+'</p>'",
    "'<p style=\"font-size:18px;font-weight:700;margin-top:4px\">'+fS(_sum+_pendRec)+'</p>'"
    "+(_usdF?'<p style=\"font-size:11px;color:var(--am)\">+ US$'+_usdF.toFixed(2)+'</p>':'')",
    label='forecast muestra USD aparte')

# ---------------------------------------------------------------- Auditoria por perfil
rep("let unrec=0;S.statements.forEach(s=>{if(!s.statement_txs)return;",
    "let unrec=0;S.statements.forEach(s=>{if(!s.statement_txs||(s.entity&&s.entity!==S.entity))return;",
    label='auditoria: no reconocidos del perfil activo')

# ---------------------------------------------------------------- FSM
rep("else{const _exp=txStatus(t);if(t._fsmTouched){t.status=_exp;}else if(t.status&&t.status!==_exp){t.lifecycle=deriveLifecycle(t);}else{t.status=_exp;}}",
    "else{t.status=txStatus(t);}",
    label='persist: status derivado de lifecycle')
rep("isRecurring:false,lifecycle:'cancelled',cancelledAt:new Date().toISOString(),cancelReason:'userCancelledRecurring',status:'pending'}",
    "isRecurring:false,recurringCancelledAt:new Date().toISOString()}",
    label='cancelar suscripcion no cancela el cargo')
rep("processRecurring();try{const _gmr=",
    "if(!localStorage.getItem('vp_v596_unc_fix')){let _fx=0;S.txs.forEach(t=>{if(t.cancelReason==='userCancelledRecurring'&&t.lifecycle==='cancelled'){"
    "t.lifecycle=t.statementRef?'reconciled':'captured';t.recurringCancelledAt=t.cancelledAt||null;delete t.cancelReason;delete t.cancelledAt;"
    "t.status=txStatus(t);_fx++;}});console.log('[VoucherPro] v5.96: '+_fx+' cargo(s) de suscripcion cancelada restaurado(s)');"
    "try{persist();}catch(_pe){}localStorage.setItem('vp_v596_unc_fix','1');}"
    "processRecurring();try{const _gmr=",
    label='migracion v5.96 suscripciones canceladas')

# ---------------------------------------------------------------- version
m = re.search(r"APP_VERSION='v[\d.]+ · [^']+'", c)
c = c.replace(m.group(0), "APP_VERSION='v5.96 · 28 Nov 2026'", 1)
print('OK   [version] -> v5.96')

with open('index.html', 'w', encoding='utf-8') as f:
    f.write(c)
print(f'Escrito index.html: {orig_len:,} -> {len(c):,} bytes')
