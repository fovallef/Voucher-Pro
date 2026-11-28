#!/usr/bin/env python3
"""
fix_v670_suscripciones.py - Pantalla "🔁 Mis suscripciones" (pedido de Francisco: ubicar todas las suscripciones dadas de alta)

- Lista todas las plantillas recurrentes activas del perfil (isRecurring, no instancia, no cancelada), ordenadas por costo mensual.
- Totales por mes y por año, separados por moneda (anuales cuentan 1/12 por mes).
- Por suscripcion: monto, tarjeta, mensual/anual, proximo cargo aproximado y ultimo cargo REAL visto
  (estado de cuenta, Gmail o voucher); ⚠️ si no hay cargo real en 60+ dias (400+ si es anual).
- Tocar una fila abre su detalle (editar / cancelar); "← Mis suscripciones" regresa a la lista.
- Seccion plegable "Canceladas".
- Acceso: tarjeta "🔁 Recurrentes mensuales" del Dashboard (ahora tocable) y boton en ⚙️ Config.
- Dashboard: el total mensual ahora cuenta las anuales como 1/12 (antes sumaba el monto anual completo cada mes).
Solo lectura: no modifica datos.
"""
import re, sys

with open('index.html', 'r', encoding='utf-8') as f:
    c = f.read()
orig_len = len(c)


def rep(old, new, count=1, label=''):
    global c
    n = c.count(old)
    if n != count:
        print(f'FAIL [{label}]: esperaba {count}, encontre {n}. Aborto sin escribir.'); sys.exit(1)
    c = c.replace(old, new)
    print(f'OK   [{label}] x{count}')


SUBS = r"""function _subsList(ent){return S.txs.filter(t=>t.entity===ent&&t.isRecurring&&!t.isRecurringInstance&&inSpend(t));}
function _subsMonthly(t){return Math.abs(txAmt(t))/((t.recurringPeriod==='annual')?12:1);}
function _subsLast(t){const k=_dupNorm(t.merchant);if(!k)return null;let best=null;S.txs.forEach(x=>{if(x.entity!==t.entity||_dupNorm(x.merchant)!==k||!inSpend(x))return;const src=x.statementRef?'estado de cuenta':(x.gmailImport?'Gmail':((x.b64||x.scanRaw)?'voucher':''));if(!src)return;const d=pDate(x.date||'');if(isNaN(d))return;if(!best||d>best.d)best={d:d,src:src};});return best;}
function _subsNext(t){const d0=pDate(t.date||'');if(isNaN(d0))return null;const now=new Date();const today=new Date(now.getFullYear(),now.getMonth(),now.getDate());const day=d0.getDate();
const mk=(y,m)=>new Date(y,m,Math.min(day,new Date(y,m+1,0).getDate()));if(t.recurringPeriod==='annual'){let n=mk(today.getFullYear(),d0.getMonth());if(n<today)n=mk(today.getFullYear()+1,d0.getMonth());return n;}
let n=mk(today.getFullYear(),today.getMonth());if(n<today)n=mk(today.getFullYear(),today.getMonth()+1);return n;}
function _subsFmt(v,cur){v=Math.round(v*100)/100;return(cur&&cur!=='MXN'?cur+' ':'')+(Math.round(v*100)%100?'$'+v.toLocaleString('es-MX',{minimumFractionDigits:2,maximumFractionDigits:2}):fS(v));}
function _subsDate(d){return d.toLocaleDateString('es-MX',{day:'numeric',month:'short',year:d.getFullYear()!==new Date().getFullYear()?'numeric':undefined});}
function rSubs(){const ent=S.entity;const L=_subsList(ent).sort((a,b)=>_subsMonthly(b)-_subsMonthly(a));const tot={};L.forEach(t=>{const cu=t.currency||'MXN';tot[cu]=(tot[cu]||0)+_subsMonthly(t);});
const curs=Object.keys(tot).sort((a,b)=>a==='MXN'?-1:(b==='MXN'?1:a.localeCompare(b)));const now=new Date();
let o='<button class="bbk" id="subsBack">← '+(S._subsFrom==='dashboard'?'Dashboard':'Configuración')+'</button><h2 style="font-size:15px;font-weight:700;margin-bottom:4px">🔁 Mis suscripciones</h2>'
+'<p style="font-size:11px;color:var(--tx2);margin-bottom:12px">'+(ent==='personal'?'Perfil personal':'Perfil empresarial')+' · '+L.length+' activa'+(L.length===1?'':'s')+'. Toca una para ver el detalle, editarla o cancelarla.</p>';
if(L.length)o+='<div class="card" style="margin-bottom:12px;display:flex;gap:12px;flex-wrap:wrap">'+curs.map(cu=>'<div style="flex:1;min-width:130px"><p style="font-size:11px;color:var(--tx2)">Total al mes'+(curs.length>1?' · '+cu:'')+'</p><p style="font-size:20px;font-weight:800;color:var(--am)">'+_subsFmt(tot[cu],cu)+'</p><p style="font-size:11px;color:var(--tx3)">'+_subsFmt(tot[cu]*12,cu)+' al año</p></div>').join('')+'</div>';
else o+='<div class="card" style="text-align:center;padding:22px 14px"><p style="font-size:28px;margin-bottom:6px">🔁</p><p style="font-size:13px;font-weight:600;margin-bottom:4px">No tienes suscripciones activas en este perfil</p><p style="font-size:11px;color:var(--tx2)">Se dan de alta al registrar un gasto con "Es recurrente", o en Conciliar con "Es una suscripción recurrente".</p></div>';
o+=L.map(t=>{const cat=catBy(t.category,t.entity)||{};const ann=t.recurringPeriod==='annual';const nx=_subsNext(t);const ls=_subsLast(t);const lim=ann?400:60;const stale=ls?Math.floor((now-ls.d)/864e5)>lim:false;
return'<div class="card" data-subopen="'+esc(t.id)+'" style="margin-bottom:8px;cursor:pointer;padding:12px 14px"><div style="display:flex;gap:10px;align-items:flex-start"><span style="font-size:22px">'+(cat.ic||'🔁')+'</span><div style="flex:1;min-width:0">'
+'<div style="display:flex;justify-content:space-between;gap:8px"><p style="font-size:14px;font-weight:700;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">'+esc(t.merchant)+'</p><p style="font-size:14px;font-weight:700;white-space:nowrap">'+_subsFmt(Math.abs(txAmt(t)),t.currency)+'<span style="font-size:10px;color:var(--tx3);font-weight:500">/'+(ann?'año':'mes')+'</span></p></div>'
+'<p style="font-size:11px;color:var(--tx2)">'+esc(t.card||'Sin tarjeta')+(nx?' · Próximo: '+_subsDate(nx):'')+'</p>'
+'<p style="font-size:11px;color:'+(stale?'#fbbf24':(ls?'var(--tx3)':'var(--tx3)'))+'">'+(ls?(stale?'⚠️ ':'')+'Último cargo visto: '+_subsDate(ls.d)+' ('+ls.src+')'+(stale?' — ¿sigue activa?':''):'Sin cargo confirmado en estado de cuenta, Gmail o voucher')+'</p>'
+'</div></div></div>';}).join('');
const C=S.txs.filter(t=>t.entity===ent&&!t.isRecurring&&!t.isRecurringInstance&&t.recurringCancelledAt).sort((a,b)=>String(b.recurringCancelledAt).localeCompare(String(a.recurringCancelledAt)));
if(C.length)o+='<details style="margin-top:10px"><summary style="font-size:12px;color:var(--tx2);cursor:pointer;padding:8px 0">Canceladas ('+C.length+')</summary>'+C.slice(0,20).map(t=>'<div data-subopen="'+esc(t.id)+'" style="display:flex;justify-content:space-between;gap:8px;padding:8px 0;border-top:1px solid var(--bd);font-size:12px;cursor:pointer"><span style="color:var(--tx2)">'+esc(t.merchant)+'</span><span style="color:var(--tx3);white-space:nowrap">'+_subsFmt(Math.abs(parseFloat(t.amount||0)),t.currency)+' · cancelada '+_subsDate(new Date(t.recurringCancelledAt))+'</span></div>').join('')+'</details>';
return o;}
function attachSubs(){document.getElementById('subsBack')?.addEventListener('click',()=>{const f=S._subsFrom;S._subsFrom=null;S.screen='main';S.tab=f==='dashboard'?'dashboard':'settings';render();});
document.querySelectorAll('[data-subopen]').forEach(b=>b.addEventListener('click',()=>{S._fromSubs=true;S.txDetail=b.dataset.subopen;S.tab='history';S.screen='main';render();}));}
"""
rep("function rDupReview(){", SUBS + "function rDupReview(){", label='pantalla Mis suscripciones')

# rutas
rep("else if(S.tab==='settings'&&S.screen==='dupReview')body=rDupReview();",
    "else if(S.tab==='settings'&&S.screen==='dupReview')body=rDupReview();else if(S.tab==='settings'&&S.screen==='subs')body=rSubs();", label='render: ruta subs')
rep("if(S.tab==='settings'&&S.screen==='dupReview')attachDupReview();else if(S.tab==='settings')attachSettings();",
    "if(S.tab==='settings'&&S.screen==='dupReview')attachDupReview();else if(S.tab==='settings'&&S.screen==='subs')attachSubs();else if(S.tab==='settings')attachSettings();", label='attach: ruta subs')
# regresar del detalle a la lista
rep("const isP=S.entity==='personal';const ac=isP?'ap':'ae';const showNav=S.screen==='main';let body='';",
    "if(S._fromSubs&&!(S.tab==='history'&&S.txDetail)){S._fromSubs=false;if(S.tab==='history'){S.tab='settings';S.screen='subs';}}const isP=S.entity==='personal';const ac=isP?'ap':'ae';const showNav=S.screen==='main';let body='';",
    label='detalle -> regresa a Mis suscripciones')
rep("function setTab(t){S.tab=t;S.screen='main';S._fromClose=false;", "function setTab(t){S.tab=t;S.screen='main';S._fromClose=false;S._fromSubs=false;", label='setTab limpia retorno')
rep("return'<button class=\"bbk\" id=\"tdBack\">← Historial</button>'+", "return'<button class=\"bbk\" id=\"tdBack\">'+(S._fromSubs?'← Mis suscripciones':'← Historial')+'</button>'+", label='detalle: etiqueta regresar')

# Dashboard: total mensual con anuales /12 + tarjeta tocable
rep("const recTot=S.txs.filter(t=>t.entity===S.entity&&t.isRecurring&&!t.isRecurringInstance&&inSpend(t)&&t.currency==='MXN').reduce((s,t)=>s+txAmt(t),0);",
    "const recTot=S.txs.filter(t=>t.entity===S.entity&&t.isRecurring&&!t.isRecurringInstance&&inSpend(t)&&(t.currency||'MXN')==='MXN').reduce((s,t)=>s+_subsMonthly(t),0);", label='dashboard: total mensual')
rep("+(recTot>0?'<div class=\"sbox\"style=\"margin-bottom:12px;display:flex;align-items:center;gap:12px\"><span style=\"font-size:26px\">🔁</span><div><p style=\"font-size:11px;color:var(--tx2)\">Recurrentes mensuales</p>",
    "+(_subsList(S.entity).length?'<div class=\"sbox\" id=\"recCard\" style=\"margin-bottom:12px;display:flex;align-items:center;gap:12px;cursor:pointer\"><span style=\"font-size:26px\">🔁</span><div style=\"flex:1\"><p style=\"font-size:11px;color:var(--tx2)\">Recurrentes mensuales · '+_subsList(S.entity).length+' suscripci'+(_subsList(S.entity).length===1?'ón':'ones')+'</p>",
    label='dashboard: tarjeta recurrentes')
rep("<p style=\"font-size:10px;color:var(--tx3)\">~'+fS(recTot*12)+'/año estimado</p></div></div>':'')",
    "<p style=\"font-size:10px;color:var(--tx3)\">~'+fS(recTot*12)+'/año estimado</p></div><span style=\"font-size:12px;color:var(--tx2);white-space:nowrap\">Ver todas ›</span></div>':'')",
    label='dashboard: ver todas')
rep("if(S.tab==='dashboard'&&S.screen==='main'){attachMcBanner();attachInsights();}",
    "if(S.tab==='dashboard'&&S.screen==='main'){attachMcBanner();attachInsights();document.getElementById('recCard')?.addEventListener('click',()=>{S._subsFrom='dashboard';S.tab='settings';S.screen='subs';render();});}",
    label='dashboard: abrir lista')

# Config
rep("<div class=\"card\" style=\"margin-top:12px\"><p style=\"font-weight:700;font-size:12px;margin-bottom:6px\">&#x1F50D; Auditor&#xED;a de datos</p>",
    "<div class=\"card\" style=\"margin-top:12px\"><p style=\"font-weight:700;font-size:12px;margin-bottom:6px\">&#x1F501; Suscripciones</p><p style=\"font-size:11px;color:var(--tx3);margin-bottom:10px\">Todas tus suscripciones activas con su costo, próximo cargo y último cargo visto.</p><button class=\"btn bs\" id=\"subsBtn\" style=\"font-size:13px\">&#x1F501; Mis suscripciones (${_subsList(S.entity).length})</button></div><div class=\"card\" style=\"margin-top:12px\"><p style=\"font-weight:700;font-size:12px;margin-bottom:6px\">&#x1F50D; Auditor&#xED;a de datos</p>",
    label='config: boton')
rep("document.getElementById('auditDupBtn')?.addEventListener('click',()=>{S.screen='dupReview';render();});",
    "document.getElementById('auditDupBtn')?.addEventListener('click',()=>{S.screen='dupReview';render();});document.getElementById('subsBtn')?.addEventListener('click',()=>{S._subsFrom='settings';S.screen='subs';render();});",
    label='config: abrir lista')

m = re.search(r"APP_VERSION='v[\d.]+ · [^']+'", c)
c = c.replace(m.group(0), "APP_VERSION='v6.7 · 28 Nov 2026'", 1)
print('OK   [version] -> v6.7')
with open('index.html', 'w', encoding='utf-8') as f:
    f.write(c)
print(f'Escrito index.html: {orig_len:,} -> {len(c):,} bytes')
