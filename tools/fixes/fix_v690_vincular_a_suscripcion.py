#!/usr/bin/env python3
"""
fix_v690_vincular_a_suscripcion.py - Vincular un cargo del estado de cuenta a una SUSCRIPCION aunque no exista el
registro de ese mes (caso de Francisco: "MERCADOPAGO*MAX $167" en el estado Amex de mayo; Max dada de alta despues).

Causa: processRecurring solo crea el cargo del mes en curso (al abrir la app); meses pasados o no abiertos no tienen
registro, asi que el motor no tenia con que vincular y el buscador excluia la plantilla.

1. _rcSubSuggest: si el nombre del cargo contiene una palabra exacta del nombre (o alias) de una suscripcion activa
   (sin contar intermediarios: Mercado Pago, PayPal, Clip...) y no hay registro de esa suscripcion a <=12 dias ->
   candidato {id:'sub:<plantilla>', subNew} "🔁 Tu suscripción · se registra el cargo de <mes>".
2. _rcDoLink('sub:...'): usa el registro del mes si existe sin vincular; si no, crea la instancia (precio vigente de
   ese mes, recurringParentId) y la vincula. Si el monto difiere, abre el panel de cambio de precio (v6.8.2).
   La instancia es provisional (_tmpNew) hasta vincular: se descarta si se cancela, al salir o al arrancar.
3. Alias: el nombre del estado se guarda tambien en la plantilla (stmtAlias) -> las instancias futuras lo heredan.
4. Buscador 🔗: seccion "🔁 Tus suscripciones" (coincidencia por nombre o por lo que se escriba).
5. "Es una suscripción recurrente": si ya existe una con ese nombre, ofrece vincular a ella en vez de duplicarla.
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


rep("const _RC_MSIN=[", "const _RC_AGG=['mercadopago','mercado','merpago','paypal','clip','getnet','zettle','izettle','stripe','sumup','openpay','conekta','dlocal','payu','srpago','billpocket','netpay'];"
    "function _rcSubTok(tm){return _rcTok(tm.merchant).concat(tm.stmtAlias||[]).filter(w=>_RC_AGG.indexOf(w)<0);}"
    "function _rcSubInstance(tm,l){const sd=pDate(l.date||'');if(isNaN(sd))return null;const ex=S.txs.find(x=>x.id!==tm.id&&(x.recurringParentId===tm.id||(x.isRecurringInstance&&!x.recurringParentId&&x.merchant===tm.merchant&&x.card===tm.card))&&['captured','resolved'].indexOf(x.lifecycle||'captured')>=0&&!x.statementRef&&Math.abs(pDate(x.date||'')-sd)/864e5<=12);if(ex)return ex.id;"
    "const ds=localISO(sd);const nt2=Object.assign({},tm,{id:'r_'+Date.now()+'_'+Math.random().toString(36).slice(2),date:ds,status:'pending',lifecycle:'captured',createdAt:new Date().toISOString(),isRecurringInstance:true,recurringParentId:tm.id,amount:_subPrice(tm,ds.slice(0,7)),fromStmt:1,_tmpNew:1});"
    "['prices','priceLog','b64','mime','scanRaw','statementRef','reconciledAt','_fsmTouched','_legacyReconciled','paidAt','disputeDate','disputeNotes','needsReview','autoCreated'].forEach(k=>{delete nt2[k];});S.txs.unshift(nt2);return nt2.id;}"
    "function _rcDropTmp(){const n=S.txs.length;S.txs=S.txs.filter(x=>!x._tmpNew);if(S.txs.length!==n)persist();}"
    "const _RC_MSIN=[", label='helpers: intermediarios, instancia del mes, descartar provisional')

# 1. sugerencia aunque no exista el registro del mes
rep("if(ch){s.cands=C.sort((a,b)=>b.pct-a.pct).slice(0,3);n++;}});if(n)console.log('[Recon] v6.8.1:",
    "const swx=sw.filter(w=>_RC_AGG.indexOf(w)<0);if(swx.length)S.txs.forEach(tm=>{if(tm.entity!==S.entity||!tm.isRecurring||tm.isRecurringInstance||!inSpend(tm)||(tm.currency||'MXN')!==(s.currency||'MXN'))return;"
    "if(card&&tm.card){const tc=canonicalCard(tm.card,{entity:S.entity})||tm.card;if(tc!==card)return;}const tw=_rcSubTok(tm);if(!swx.some(w=>tw.indexOf(w)>=0))return;"
    "if(S.txs.some(x=>x.entity===tm.entity&&(x.id===tm.id||x.recurringParentId===tm.id||(x.isRecurringInstance&&!x.recurringParentId&&x.merchant===tm.merchant&&x.card===tm.card))&&inSpend(x)&&!isNaN(pDate(x.date||''))&&Math.abs(pDate(x.date)-sd)/864e5<=12))return;"
    "const k='sub:'+tm.id;if(C.some(x=>x.id===k))return;C.push({id:k,tmpl:tm.id,pct:72,subNew:1});ch=true;});"
    "if(ch){s.cands=C.sort((a,b)=>b.pct-a.pct).slice(0,3);n++;}});if(n)console.log('[Recon] v6.8.1:",
    label='_rcSubSuggest: suscripcion sin registro del mes')

# tarjeta del candidato
rep("const cs=(t.cands||[]).map(x=>({x:x,tx:S.txs.find(y=>y.id===x.id)})).filter(o=>o.tx);",
    "const cs=(t.cands||[]).map(x=>({x:x,tx:S.txs.find(y=>y.id===(x.subNew?x.tmpl:x.id))})).filter(o=>o.tx);const _lm=String(t.date||'').slice(0,7);", label='candidatos: plantilla')
rep("+esc(o.tx.merchant)+' · '+fS(o.tx.amount)+(o.x.sub?'</p>",
    "+esc(o.tx.merchant)+' · '+fS(o.x.subNew?_subPrice(o.tx,_lm):o.tx.amount)+(o.x.subNew?'</p><p style=\"font-size:10px;color:#a5b4fc;font-weight:700\">🔁 Tu suscripción · se registra el cargo de '+_mcLabel(_lm)+(Math.abs(_subPrice(o.tx,_lm)-Math.abs(parseFloat(t.amount||0)))>0.004?' ('+fS(t.amount)+' en el estado)':''):'')+(o.x.sub?'</p>",
    label='candidatos: texto suscripcion')
rep("+'</p><p style=\"font-size:10px;color:var(--tx2)\">'+esc(o.tx.date)+' · '+esc(o.tx.card||'')+'</p></div>'+'<span style=\"font-size:11px;font-weight:700;color:'+(o.x.pct",
    "+'</p><p style=\"font-size:10px;color:var(--tx2)\">'+(o.x.subNew?'Suscripción '+(o.tx.recurringPeriod==='annual'?'anual':'mensual'):esc(o.tx.date))+' · '+esc(o.tx.card||'')+'</p></div>'+'<span style=\"font-size:11px;font-weight:700;color:'+(o.x.pct",
    label='candidatos: renglon suscripcion')

# 2. _rcDoLink con 'sub:'
rep("const _rcDoLink=(sid,tid,ask)=>{const t=(r.statement_txs||[]).find(x=>x.id===sid);const tx=S.txs.find(x=>x.id===tid);if(!t||!tx)return;\nif(!_rcPrep(t,tx.id,ask))return;",
    "const _rcDoLink=(sid,tid,ask)=>{if(String(tid).indexOf('sub:')===0){const _l=(r.statement_txs||[]).find(x=>x.id===sid);const _tm=S.txs.find(x=>x.id===String(tid).slice(4));if(!_l||!_tm)return;tid=_rcSubInstance(_tm,_l);if(!tid)return;}"
    "const t=(r.statement_txs||[]).find(x=>x.id===sid);const tx=S.txs.find(x=>x.id===tid);if(!t||!tx)return;\nif(!_rcPrep(t,tx.id,ask)){if(!S._rcSubAsk)_rcDropTmp();return;}",
    label='_rcDoLink: suscripcion')
rep("document.getElementById('rcsaNo')?.addEventListener('click',()=>{S._rcSubAsk=null;window._rcPendPrice=null;render();});",
    "document.getElementById('rcsaNo')?.addEventListener('click',()=>{S._rcSubAsk=null;window._rcPendPrice=null;_rcDropTmp();render();});", label='panel cancelar: descartar provisional')
rep("function _rcToast(stx,txId){const tx=S.txs.find(x=>x.id===txId);if(!tx)return;", "function _rcToast(stx,txId){const tx=S.txs.find(x=>x.id===txId);if(!tx)return;if(tx._tmpNew){delete tx._tmpNew;persist();}", label='vinculado: confirmar instancia')
rep("function setTab(t){S.tab=t;S.screen='main';S._fromClose=false;S._fromSubs=false;S._subPriceOpen=null;S._rcSubAsk=null;",
    "function setTab(t){S.tab=t;S.screen='main';S._fromClose=false;S._fromSubs=false;S._subPriceOpen=null;if(S._rcSubAsk&&typeof _rcDropTmp==='function')_rcDropTmp();S._rcSubAsk=null;", label='setTab: descartar provisional')
rep("document.getElementById('reconBack')?.addEventListener('click',()=>{S._rcSubAsk=null;", "document.getElementById('reconBack')?.addEventListener('click',()=>{if(S._rcSubAsk)_rcDropTmp();S._rcSubAsk=null;", label='volver: descartar provisional')
rep("let _nNew=0,_nLab=0;recurring.forEach(tmpl=>{", "let _nNew=0,_nLab=0;{const _tl=S.txs.length;S.txs=S.txs.filter(t=>!t._tmpNew);_nLab+=_tl-S.txs.length;}recurring.forEach(tmpl=>{", label='arranque: limpiar provisionales')

# 3. alias tambien en la plantilla
rep("if(al.length){tx.stmtAlias=(tx.stmtAlias||[]).concat(al.filter(w=>(tx.stmtAlias||[]).indexOf(w)<0)).slice(-10);}",
    "if(al.length){tx.stmtAlias=(tx.stmtAlias||[]).concat(al.filter(w=>(tx.stmtAlias||[]).indexOf(w)<0)).slice(-10);if(_tmR&&_tmR!==tx){_tmR.stmtAlias=(_tmR.stmtAlias||[]).concat(al.filter(w=>(_tmR.stmtAlias||[]).indexOf(w)<0)).slice(-10);}}",
    label='alias en la plantilla')
# _tmR solo se calculaba si N==0; asegurar que exista siempre en ese punto (ya existe: const _tmR=...)

# 4. buscador: seccion suscripciones
rep("+(L.length?L.map(o=>'<div style=\"display:flex;align-items:center;gap:8px;padding:7px 0;border-top:1px solid rgba(99,102,241,.2)\"><div style=\"flex:1;min-width:0\"><p style=\"font-size:12px;font-weight:600\">'+esc(o.t.merchant)",
    "+(function(){const q=_rcNorm(_rcPickQ).trim();const sw=_rcTok(stx.merchant).filter(w=>_RC_AGG.indexOf(w)<0);const lm=String(stx.date||'').slice(0,7);"
    "const SB=S.txs.filter(tm=>tm.entity===S.entity&&tm.isRecurring&&!tm.isRecurringInstance&&inSpend(tm)&&(tm.currency||'MXN')===(stx.currency||r.currency||'MXN')).filter(tm=>q?_rcNorm(tm.merchant).indexOf(q)>=0:_rcSubTok(tm).some(w=>sw.indexOf(w)>=0)).slice(0,5);"
    "if(!SB.length)return'';return'<p style=\"font-size:11px;color:#a5b4fc;font-weight:700;margin:4px 0 2px\">🔁 Tus suscripciones</p>'+SB.map(tm=>'<div style=\"display:flex;align-items:center;gap:8px;padding:7px 0;border-top:1px solid rgba(99,102,241,.2)\"><div style=\"flex:1;min-width:0\"><p style=\"font-size:12px;font-weight:600\">'+esc(tm.merchant)+' · '+fS(_subPrice(tm,lm))+'<span style=\"font-size:10px;color:var(--tx3);font-weight:500\">/'+(tm.recurringPeriod==='annual'?'año':'mes')+'</span></p><p style=\"font-size:10px;color:var(--tx2)\">'+esc(tm.card||'')+' · cargo de '+_mcLabel(lm)+'</p></div><button class=\"btn be\" style=\"margin:0;width:auto;padding:7px 10px;font-size:11px\" data-rclink=\"'+esc(stx.id)+'|sub:'+esc(tm.id)+'\">Vincular</button></div>').join('')+'<p style=\"font-size:11px;color:#a5b4fc;font-weight:700;margin:10px 0 2px\">📄 Otros registros</p>';})()"
    "+(L.length?L.map(o=>'<div style=\"display:flex;align-items:center;gap:8px;padding:7px 0;border-top:1px solid rgba(99,102,241,.2)\"><div style=\"flex:1;min-width:0\"><p style=\"font-size:12px;font-weight:600\">'+esc(o.t.merchant)",
    label='buscador: seccion suscripciones')
rep("function _rcPickPanel(stx,r){", "function _rcPickPanel(stx,r){r=r||S.reconRes||{};", label='buscador: r por defecto')

# 5. evitar suscripcion duplicada
rep("querySelectorAll('[data-recur]').forEach(b=>b.addEventListener('click',()=>{const t=unrecog[parseInt(b.dataset.recur)];if(!t)return;",
    "querySelectorAll('[data-recur]').forEach(b=>b.addEventListener('click',()=>{const t=unrecog[parseInt(b.dataset.recur)];if(!t)return;"
    "const _sw=_rcTok(t.merchant).filter(w=>_RC_AGG.indexOf(w)<0);const _ex=S.txs.find(tm=>tm.entity===S.entity&&tm.isRecurring&&!tm.isRecurringInstance&&inSpend(tm)&&_rcSubTok(tm).some(w=>_sw.indexOf(w)>=0));"
    "if(_ex&&confirm('Ya tienes la suscripción \"'+_ex.merchant+'\" ('+fS(_subPrice(_ex,cm()))+(_ex.recurringPeriod==='annual'?'/año':'/mes')+').\\n\\nAceptar: vincular este cargo a esa suscripción.\\nCancelar: crear una suscripción nueva.')){_rcDoLink(t.id,'sub:'+_ex.id,false);return;}",
    label='boton suscripcion: evitar duplicado')

m = re.search(r"APP_VERSION='v[\d.]+ · [^']+'", c)
c = c.replace(m.group(0), "APP_VERSION='v6.9 · 28 Nov 2026'", 1)
print('OK   [version] -> v6.9')
with open('index.html', 'w', encoding='utf-8') as f:
    f.write(c)
print(f'Escrito index.html: {orig_len:,} -> {len(c):,} bytes')
