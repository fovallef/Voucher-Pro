#!/usr/bin/env python3
"""
fix_v680_precio_suscripcion.py - Cambiar el precio de una suscripcion con fecha de efecto (retroactivo) — pedido de Francisco

Problema: solo existia "Editar" (cambia el monto sin fecha de efecto) y ademas causaba DUPLICADOS: processRecurring
buscaba la instancia del mes por comercio+tarjeta+MONTO; al cambiar el monto no la encontraba y generaba otra.

1. Precio con vigencia: tx.prices=[{from:'YYYY-MM',amount}] en la plantilla; _subPrice(t,mes) da el precio de ese mes.
   La plantilla conserva su monto (es el cargo de su propio mes); processRecurring genera cada mes con _subPrice.
2. _subApplyPrice(tpl,nuevo,desde): retroactivo desde el mes elegido —
   cargos generados no conciliados -> nuevo precio; conciliados -> toman el monto de su renglon del estado de cuenta
   si coincide con el nuevo (±1%), si no se dejan igual (se informan). Meses anteriores no cambian. Bitacora tx.priceLog.
3. UI: "✏️ Cambiar precio" en Mis suscripciones (nuevo precio + "aplicar desde el cargo de <mes>") y en el detalle del
   cargo recurrente; la lista muestra "antes $X" y precios programados a futuro.
4. Conciliar: al vincular un cargo con una suscripcion y el monto del estado es distinto, pregunta
   "¿<Netflix> cambio de precio?" -> actualiza la suscripcion desde el mes del cargo.
5. Anti-duplicado: instancias con recurringParentId (las viejas se etiquetan solas en processRecurring; idempotente).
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


# 5 + 1: processRecurring
rep("let _nNew=0;recurring.forEach(tmpl=>{", "let _nNew=0,_nLab=0;recurring.forEach(tmpl=>{", label='processRecurring: contador etiquetas')
rep("const _same=t=>t.id!==tmpl.id&&t.merchant===tmpl.merchant&&t.card===tmpl.card&&Math.abs(parseFloat(t.amount||0)-parseFloat(tmpl.amount||0))<0.01;",
    "const _amts=[parseFloat(tmpl.amount||0)].concat((tmpl.prices||[]).map(p=>parseFloat(p.amount)||0));const _same=t=>t.id!==tmpl.id&&(t.recurringParentId===tmpl.id||(!t.recurringParentId&&t.merchant===tmpl.merchant&&t.card===tmpl.card&&_amts.some(a=>Math.abs(parseFloat(t.amount||0)-a)<0.01)));"
    "S.txs.forEach(t=>{if(t.isRecurringInstance&&!t.recurringParentId&&t.entity===tmpl.entity&&_same(t)){t.recurringParentId=tmpl.id;_nLab++;}});",
    label='processRecurring: _same por padre + etiquetado')
rep("createdAt:now.toISOString(),isRecurringInstance:true});['b64','mime','scanRaw','statementRef',",
    "createdAt:now.toISOString(),isRecurringInstance:true,recurringParentId:tmpl.id,amount:_subPrice(tmpl,thisMonth)});['prices','priceLog','b64','mime','scanRaw','statementRef',",
    label='processRecurring: precio vigente del mes')
rep("S.txs.unshift(newTx);_nNew++;});if(_nNew){", "S.txs.unshift(newTx);_nNew++;});if(_nNew||_nLab){", label='processRecurring: persistir etiquetas')

PRICE = r"""function _subPrice(t,m){let a=parseFloat(t.amount||0);(t.prices||[]).forEach(p=>{if(p.from<=m)a=parseFloat(p.amount)||a;});return a;}
function _subTmplOf(x){if(!x)return null;if(x.isRecurring&&!x.isRecurringInstance)return x;if(x.recurringParentId){const p=S.txs.find(y=>y.id===x.recurringParentId&&y.isRecurring);if(p)return p;}
return S.txs.find(y=>y.isRecurring&&!y.isRecurringInstance&&y.entity===x.entity&&y.merchant===x.merchant&&y.card===x.card)||null;}
function _subApplyPrice(tm,na,from){const tol=Math.max(1,na*0.01);const tmM=String(tm.date||'').slice(0,7);let upd=0,keep=0;const old=_subPrice(tm,from);
const lineAmt=x=>{const r=x.statementRef;if(!r)return null;const s=S.statements.find(y=>y.id===r.statementId);const l=s&&(s.statement_txs||[]).find(y=>y.id===r.statementTxId);return l?Math.abs(parseFloat(l.amount||0)):null;};
const fix=x=>{const lc=x.lifecycle||'captured';if(lc==='cancelled'||lc==='ignored')return false;if(lc==='reconciled'||lc==='matched'){const la=lineAmt(x);if(la!==null&&Math.abs(la-na)<=tol){if(Math.abs(parseFloat(x.amount||0)-la)>0.004){x.amount=la;upd++;}return true;}keep++;return false;}
if(Math.abs(parseFloat(x.amount||0)-na)>0.004){x.amount=na;upd++;}return true;};
S.txs.forEach(x=>{if(x.id===tm.id||x.entity!==tm.entity||!x.isRecurringInstance)return;if(!(x.recurringParentId===tm.id||(!x.recurringParentId&&x.merchant===tm.merchant&&x.card===tm.card)))return;if(String(x.date||'').slice(0,7)<from)return;x.recurringParentId=tm.id;fix(x);});
let P=(tm.prices||[]).filter(p=>p.from<from);if(from<=tmM&&fix(tm))P=[];else P.push({from:from>tmM?from:_mcShift(tmM,1),amount:na});
if(P.length)tm.prices=P.sort((a,b)=>a.from.localeCompare(b.from));else delete tm.prices;tm.priceLog=(tm.priceLog||[]).concat([{at:new Date().toISOString(),from:from,old:old,amount:na}]).slice(-20);
console.log('[VoucherPro] v6.8 precio '+tm.merchant+': '+old+' → '+na+' desde '+from+' ('+upd+' actualizados, '+keep+' conciliados sin cambio)');return{upd:upd,keep:keep,old:old};}
function _subPricePanel(t){const cur=cm();const tmM=String(t.date||'').slice(0,7)||cur;let ms=[];for(let m=_mcShift(cur,2);m>=tmM&&ms.length<24;m=_mcShift(m,-1))ms.push(m);if(!ms.length)ms=[cur];
return'<div data-noopen="1" style="margin-top:10px;padding:10px;border:1px solid rgba(99,102,241,.45);border-radius:10px;background:rgba(99,102,241,.08);cursor:default">'
+'<p style="font-size:11px;color:var(--tx2);margin-bottom:4px">Nuevo precio ('+esc(t.currency||'MXN')+(t.recurringPeriod==='annual'?', anual':', mensual')+')</p><input class="inp" type="number" inputmode="decimal" step="0.01" id="spAmt" value="'+esc(String(_subPrice(t,cur)))+'" style="margin-bottom:8px">'
+'<p style="font-size:11px;color:var(--tx2);margin-bottom:4px">Aplicar desde el cargo de</p><select class="inp" id="spFrom" style="margin-bottom:6px">'+ms.map(m=>'<option value="'+m+'"'+(m===cur?' selected':'')+'>'+_mcCap(_mcLabel(m))+'</option>').join('')+'</select>'
+'<p style="font-size:10px;color:var(--tx3);margin-bottom:8px;line-height:1.4">Los cargos de ese mes en adelante se actualizan; los ya conciliados toman el monto de su estado de cuenta. Los meses anteriores conservan el precio anterior.</p>'
+'<div style="display:flex;gap:8px"><button class="btn be" id="spSave" style="margin:0;flex:1;padding:9px;font-size:12px">Guardar</button><button class="btn bs" id="spCancel" style="margin:0;flex:1;padding:9px;font-size:12px">Cancelar</button></div></div>';}
"""
rep("function _subsList(ent){", PRICE + "function _subsList(ent){", label='funciones de precio')

# lista: precio vigente
rep("function _subsMonthly(t){return Math.abs(txAmt(t))/", "function _subsMonthly(t){return Math.abs(_subPrice(t,cm()))/", label='costo mensual = precio vigente')
rep("+_subsFmt(Math.abs(txAmt(t)),t.currency)+'<span style=\"font-size:10px;color:var(--tx3);font-weight:500\">/'+(ann?'año':'mes')+'</span></p></div>'",
    "+_subsFmt(_subPrice(t,cm()),t.currency)+'<span style=\"font-size:10px;color:var(--tx3);font-weight:500\">/'+(ann?'año':'mes')+'</span></p></div>'"
    "+(function(){const fu=(t.prices||[]).filter(p=>p.from>cm())[0];const lg=(t.priceLog||[]).slice(-1)[0];if(fu)return'<p style=\"font-size:11px;color:#a5b4fc\">Cambia a '+_subsFmt(parseFloat(fu.amount),t.currency)+' desde '+_mcLabel(fu.from)+'</p>';if(lg&&Math.abs(lg.old-_subPrice(t,cm()))>0.004)return'<p style=\"font-size:11px;color:#a5b4fc\">Antes '+_subsFmt(lg.old,t.currency)+' · nuevo precio desde '+_mcLabel(lg.from)+'</p>';return'';})()",
    label='lista: precio vigente + cambio')
rep("+'</div></div></div>';}).join('');\nconst C=S.txs.filter(",
    "+(S._subPriceOpen===t.id?_subPricePanel(t):'<button class=\"rib\" data-subprice=\"'+esc(t.id)+'\" style=\"margin-top:6px\">✏️ Cambiar precio</button>')+'</div></div></div>';}).join('');\nconst C=S.txs.filter(",
    label='lista: boton / panel cambiar precio')
rep("document.querySelectorAll('[data-subopen]').forEach(b=>b.addEventListener('click',()=>{S._fromSubs=true;",
    "document.querySelectorAll('[data-subprice]').forEach(b=>b.addEventListener('click',e=>{e.stopPropagation();S._subPriceOpen=b.dataset.subprice;render();setTimeout(()=>{const el=document.getElementById('spAmt');if(el&&el.scrollIntoView)el.scrollIntoView({block:'center'});},120);}));"
    "document.getElementById('spCancel')?.addEventListener('click',e=>{e.stopPropagation();S._subPriceOpen=null;render();});"
    "document.getElementById('spSave')?.addEventListener('click',e=>{e.stopPropagation();const t=S.txs.find(x=>x.id===S._subPriceOpen);if(!t)return;const na=Math.round(parseFloat(document.getElementById('spAmt').value)*100)/100;const fr=document.getElementById('spFrom').value;"
    "if(!(na>0)){alert('Escribe el nuevo precio.');return;}const op=_subPrice(t,fr);if(Math.abs(op-na)<0.005&&!(t.prices||[]).some(p=>p.from>fr)){alert('Ese ya es el precio desde '+_mcLabel(fr)+'.');return;}"
    "if(!confirm(t.merchant+': '+_subsFmt(op,t.currency)+' → '+_subsFmt(na,t.currency)+'\\nDesde el cargo de '+_mcLabel(fr)+'.\\n\\n¿Guardar el nuevo precio?'))return;const rs=_subApplyPrice(t,na,fr);S._subPriceOpen=null;persist();render();"
    "_vpToast('✅ '+t.merchant+': '+_subsFmt(na,t.currency)+' desde '+_mcLabel(fr)+(rs.upd?' · '+rs.upd+' cargo'+(rs.upd===1?'':'s')+' actualizado'+(rs.upd===1?'':'s'):'')+(rs.keep?' · '+rs.keep+' conciliado'+(rs.keep===1?'':'s')+' con otro monto sin cambio':''));});"
    "document.querySelectorAll('[data-subopen]').forEach(b=>b.addEventListener('click',e=>{if(e.target.closest&&e.target.closest('[data-noopen],[data-subprice]'))return;S._fromSubs=true;",
    label='handlers cambiar precio')
rep("function attachSubs(){", "function attachSubs(){", label='attachSubs presente')

# detalle: boton
rep("(t.isRecurring?'<button class=\"btn\" id=\"tdCancelRec\"",
    "((t.isRecurring||t.isRecurringInstance)&&_subTmplOf(t)?'<button class=\"btn bs\" id=\"tdSubPrice\" style=\"width:100%;margin-top:8px\">✏️ Cambiar precio de la suscripción</button>':'')+(t.isRecurring?'<button class=\"btn\" id=\"tdCancelRec\"",
    label='detalle: boton cambiar precio')
rep("document.getElementById('tdCancelRec')?.addEventListener('click',()=>{",
    "document.getElementById('tdSubPrice')?.addEventListener('click',()=>{const t=S.txs.find(x=>x.id===S.txDetail);const tm=_subTmplOf(t);if(!tm)return;if(tm.entity!==S.entity)S.entity=tm.entity;S._fromSubs=false;S.txDetail=null;S._subsFrom='settings';S._subPriceOpen=tm.id;S.tab='settings';S.screen='subs';render();setTimeout(()=>{const el=document.getElementById('spAmt');if(el&&el.scrollIntoView)el.scrollIntoView({block:'center'});},150);});"
    "document.getElementById('tdCancelRec')?.addEventListener('click',()=>{",
    label='detalle: abrir cambio de precio')
rep("function setTab(t){S.tab=t;S.screen='main';S._fromClose=false;S._fromSubs=false;", "function setTab(t){S.tab=t;S.screen='main';S._fromClose=false;S._fromSubs=false;S._subPriceOpen=null;", label='setTab cierra panel')
rep("document.getElementById('subsBack')?.addEventListener('click',()=>{", "document.getElementById('subsBack')?.addEventListener('click',()=>{S._subPriceOpen=null;", label='regresar cierra panel')

# 4. conciliar
rep("const N=n>1?0:_rcMsiN(ta,sa);\nlet msg='';",
    "const N=n>1?0:_rcMsiN(ta,sa);window._rcPendPrice=null;const _tmR=(!N&&(tx.isRecurring||tx.isRecurringInstance))?_subTmplOf(tx):null;\nlet msg='';",
    label='conciliar: detectar suscripcion')
rep("else if(ask&&Math.abs(ta-sa)>tol&&!(n>1&&Math.abs(ta/n-sa)<=tol))msg=", "else if(ask&&Math.abs(ta-sa)>tol&&!(n>1&&Math.abs(ta/n-sa)<=tol)&&!_tmR)msg=", label='conciliar: sin doble pregunta')
rep("if(msg&&!confirm(msg))return false;if(N)tx.msi=N;",
    "if(msg&&!confirm(msg))return false;if(_tmR&&Math.abs(ta-sa)>tol){const fm=String(t.date||tx.date||'').slice(0,7);if(/^\\d{4}-\\d{2}$/.test(fm)&&confirm('¿'+_tmR.merchant+' cambió de precio?\\n\\nEl cargo del estado de cuenta es de '+fS(sa)+' y tu suscripción está en '+fS(_subPrice(_tmR,fm))+'.\\n\\nAceptar: actualizar la suscripción a '+fS(sa)+' desde '+_mcLabel(fm)+'.\\nCancelar: solo vincular, sin cambiar el precio.'))window._rcPendPrice={id:_tmR.id,amt:Math.round(sa*100)/100,from:fm};}if(N)tx.msi=N;",
    label='conciliar: pregunta cambio de precio')
rep("function _rcToast(stx,txId){const tx=S.txs.find(x=>x.id===txId);if(!tx)return;const n=parseInt(tx.msi)||0;let k=0;",
    "function _rcToast(stx,txId){const tx=S.txs.find(x=>x.id===txId);if(!tx)return;const n=parseInt(tx.msi)||0;let k=0;const _pp=window._rcPendPrice;window._rcPendPrice=null;let _pm='';if(_pp){const _tm=S.txs.find(x=>x.id===_pp.id);if(_tm){_subApplyPrice(_tm,_pp.amt,_pp.from);persist();render();_pm=' · '+_tm.merchant+' actualizado a '+fS(_pp.amt)+' desde '+_mcLabel(_pp.from);}}",
    label='aviso: aplicar precio tras vincular')
rep("(k?(k===1?'. También se vinculó 1 mensualidad en otro estado de cuenta.':'. También se vincularon '+k+' mensualidades en otros estados de cuenta.'):''));}",
    "(k?(k===1?'. También se vinculó 1 mensualidad en otro estado de cuenta.':'. También se vincularon '+k+' mensualidades en otros estados de cuenta.'):'')+_pm);}",
    label='aviso: texto precio')

m = re.search(r"APP_VERSION='v[\d.]+ · [^']+'", c)
c = c.replace(m.group(0), "APP_VERSION='v6.8 · 28 Nov 2026'", 1)
print('OK   [version] -> v6.8')
with open('index.html', 'w', encoding='utf-8') as f:
    f.write(c)
print(f'Escrito index.html: {orig_len:,} -> {len(c):,} bytes')
