#!/usr/bin/env python3
"""
fix_v660_vincular_manual.py - Conciliar: vincular un cargo del estado de cuenta con un registro que ya existe aunque el nombre sea distinto

Caso (Francisco): compra a MSI el 19 may pagada en terminal Mercado Pago. El voucher dice el comercio; el estado de Amex
dice "MERCADO PAGO". No se proponia el voucher (sin nombre en comun y el monto del estado es la mensualidad, no el total),
y solo quedaba "dar de alta" o "ignorar".

1. Boton "🔗 Es un registro que ya tengo (con otro nombre)" en cada cargo no reconocido y en las altas automaticas:
   buscador por comercio o monto; sin texto muestra los mas probables (monto igual, total = N x mensualidad, fecha cercana).
2. Al vincular: si el total del registro es N veces el cargo -> pregunta y marca la compra como N MSI;
   si los montos no cuadran -> confirma (el monto del registro no cambia); si era alta automatica -> la borra y vincula.
   Si el registro ya estaba conciliado y es MSI -> se reconoce como parcialidad (msi_of).
3. Aprende el nombre: tx.stmtAlias guarda el nombre del estado (p. ej. "mercadopago") para que las siguientes
   mensualidades de ESA compra se concilien solas.
4. Candidatos automaticos: un registro sin MSI cuyo total es N x el cargo (tolerancia 0.2%, max $1) (N tipico, total >= $600, <=14 dias) se
   propone como "¿Es alguno de tus registros?"; al confirmarlo pregunta si es N MSI.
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


# 3. alias aprendido en el motor (ambas funciones)
rep("const sw=_rcTok(stx.merchant),tw=_rcTok(tx.merchant);",
    "const sw=_rcTok(stx.merchant),tw=_rcTok(tx.merchant).concat(tx.stmtAlias||[]);", count=2, label='alias en _rcEval/_rcLoose')

# 4. candidato por proporcion MSI
rep("if(_cm&&!(wOk&&rel<=0.01&&days<=5))return null;if(!((wOk&&rel<=0.30)",
    "if(_cm&&!(wOk&&rel<=0.01&&days<=5))return null;if(!_cm&&!(parseInt(tx.msi)>1)&&ta>=600&&days<=14&&_RC_MSIN.indexOf(_rcMsiN(ta,sa))>=0)return Math.max(30,Math.min(65,55+(wOk?10:0)-Math.round(days)));if(!((wOk&&rel<=0.30)",
    label='_rcLoose: candidato total = N x mensualidad')

HELP = r"""const _RC_MSIN=[3,6,9,10,12,13,15,18,20,24,36,48];let _rcPick=null,_rcPickQ='';
function _rcMsiN(ta,sa){if(!(sa>0)||!(ta>sa*1.5))return 0;const n=Math.round(ta/sa);return(n>=2&&n<=48&&Math.abs(ta/n-sa)<=Math.max(0.05,Math.min(1,sa*0.002)))?n:0;}
function _rcNorm(s){return String(s||'').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g,'');}
function _rcPickRows(stx,r){const sa=Math.abs(parseFloat(stx.amount||0));const sd=pDate(stx.date||'');const cur=stx.currency||r.currency||'MXN';const q=_rcNorm(_rcPickQ).trim();const tol=Math.max(1,sa*0.01);
return S.txs.filter(t=>{if(t.entity!==S.entity||t.id===stx.matched_id||txAmt(t)<=0||(t.currency||'MXN')!==cur||t.isRecurring&&!t.isRecurringInstance)return false;if(t.autoCreated==='stmt'&&t.statementRef&&t.statementRef.statementId===r._stmtId)return false;
const lc=t.lifecycle||'captured';const n=parseInt(t.msi)||0;if(lc==='captured'||lc==='resolved')return true;return(lc==='reconciled'||lc==='matched')&&n>1&&Math.abs(Math.abs(parseFloat(t.amount||0))/n-sa)<=tol;}).map(t=>{
const ta=Math.abs(parseFloat(t.amount||0));const n=parseInt(t.msi)||0;const dd=pDate(t.date||'');const days=(isNaN(sd)||isNaN(dd))?999:Math.abs(sd-dd)/864e5;let tag='',sc=0;
if(Math.abs(ta-sa)<=tol){tag='monto igual';sc=100;}else if(n>1&&Math.abs(ta/n-sa)<=tol){tag=n+' MSI';sc=90;}else{const N=_rcMsiN(ta,sa);if(N){tag='¿'+N+' MSI?';sc=80;}else sc=Math.max(0,40-Math.abs(ta-sa)/sa*40);}
return{t:t,tag:tag,sc:sc-Math.min(60,days/3),days:days};}).filter(o=>q?(_rcNorm(o.t.merchant+' '+(o.t.card||'')).indexOf(q)>=0||String(o.t.amount).indexOf(q.replace(/[$,\s]/g,''))>=0):(o.tag||o.days<=60)&&(o.days<=120||o.tag.indexOf('MSI')>=0)).sort((a,b)=>b.sc-a.sc).slice(0,q?15:8);}
function _rcPickPanel(stx,r){const L=_rcPickRows(stx,r);return'<div style="background:rgba(99,102,241,.08);border:1px solid rgba(99,102,241,.4);border-radius:12px;padding:10px;margin:8px 0">'
+'<p style="font-size:12px;font-weight:700;margin-bottom:2px">🔗 ¿Con cuál de tus registros va este cargo?</p><p style="font-size:10px;color:var(--tx2);margin-bottom:8px">Útil cuando el banco muestra la terminal (Mercado Pago, Clip, Getnet…) y no el comercio.</p>'
+'<div class="srch-wrap" style="margin-bottom:6px"><span class="srch-ico">🔍</span><input class="srch" id="rcPickQ" placeholder="Comercio o monto…" value="'+esc(_rcPickQ)+'" autocomplete="off" autocorrect="off" spellcheck="false"></div>'
+(L.length?L.map(o=>'<div style="display:flex;align-items:center;gap:8px;padding:7px 0;border-top:1px solid rgba(99,102,241,.2)"><div style="flex:1;min-width:0"><p style="font-size:12px;font-weight:600">'+esc(o.t.merchant)+' · '+fS(o.t.amount)+(o.tag?' <span style="font-size:10px;color:#a5b4fc;font-weight:700">'+esc(o.tag)+'</span>':'')+'</p><p style="font-size:10px;color:var(--tx2)">'+esc(o.t.date)+' · '+esc(o.t.card||'')+((o.t.lifecycle==='reconciled'||o.t.lifecycle==='matched')?' · ya conciliado':'')+'</p></div><button class="btn be" style="margin:0;width:auto;padding:7px 10px;font-size:11px" data-rclink="'+esc(stx.id)+'|'+esc(o.t.id)+'">Vincular</button></div>').join('')
:'<p style="font-size:11px;color:var(--tx3);padding:6px 0">'+(_rcPickQ?'Sin resultados. Prueba con otra palabra o el monto total.':'No hay registros cercanos. Busca por comercio o monto.')+'</p>')
+'<button class="btn bs" style="margin:6px 0 0;padding:7px;font-size:11px" data-rcpickclose="1">Cancelar</button></div>';}
"""
rep("function rReconUnrecogCard(t,i){", HELP + "function rReconUnrecogCard(t,i){", label='helpers del buscador')

# 1. boton + panel en no reconocidos
rep("'<p style=\"font-size:11px;color:var(--tx2);margin-bottom:8px\">&#xBF;Qu&#xE9; es este cargo?</p>'+'<div style=\"display:flex;flex-direction:column;gap:6px\">'+'<button class=\"btn be\"style=\"margin:0;padding:10px;font-size:12px\"data-alta=\"'+i+'\">&#x2705; Darlo de alta como gasto nuevo</button>'",
    "(_rcPick===t.id?_rcPickPanel(t,S.reconRes):'')+'<p style=\"font-size:11px;color:var(--tx2);margin-bottom:8px\">&#xBF;Qu&#xE9; es este cargo?</p>'+'<div style=\"display:flex;flex-direction:column;gap:6px\">'+(_rcPick===t.id?'':'<button class=\"btn\"style=\"margin:0;padding:10px;font-size:12px;background:rgba(99,102,241,.15);border:1px solid rgba(99,102,241,.4);color:#a5b4fc\"data-rcpick=\"'+esc(t.id)+'\">&#x1F517; Es un registro que ya tengo (con otro nombre)</button>')+'<button class=\"btn be\"style=\"margin:0;padding:10px;font-size:12px\"data-alta=\"'+i+'\">&#x2705; Darlo de alta como gasto nuevo</button>'",
    label='no reconocido: boton vincular + panel')

# 1b. altas automaticas
rep("function rReconMatchedCard(t){return '<div style=\"background:rgba(16,185,129,.06);border:1px solid rgba(16,185,129,.2);border-radius:12px;padding:11px;margin-bottom:7px;display:flex;justify-content:space-between;align-items:center\">'+'<div>",
    "function rReconMatchedCard(t){return '<div style=\"background:rgba(16,185,129,.06);border:1px solid rgba(16,185,129,.2);border-radius:12px;padding:11px;margin-bottom:7px\"><div style=\"display:flex;justify-content:space-between;align-items:center\">'+'<div>",
    label='matched card: contenedor')
rep("+'<p style=\"font-size:13px;font-weight:700\">'+fS(t.amount)+'</p></div>';}function rReconCreditCard",
    "+'<p style=\"font-size:13px;font-weight:700\">'+fS(t.amount)+'</p></div>'+(t.auto&&t.id?(_rcPick===t.id?_rcPickPanel(t,S.reconRes):'<button class=\"rib\" data-rcpick=\"'+esc(t.id)+'\" style=\"margin-top:6px\">🔗 Era un registro que ya tenía</button>'):'')+'</div>';}function rReconCreditCard",
    label='alta automatica: boton vincular')

# 2. handlers
HAND = r"""const _rcPrep=(t,txId,ask)=>{const tx=S.txs.find(x=>x.id===txId);if(!tx)return false;const sa=Math.abs(parseFloat(t.amount||0)),ta=Math.abs(parseFloat(tx.amount||0));const tol=Math.max(1,sa*0.01);const n=parseInt(tx.msi)||0;const N=n>1?0:_rcMsiN(ta,sa);
let msg='';if(N)msg='Tu registro "'+tx.merchant+'" es de '+fS(ta)+' y el cargo "'+t.merchant+'" de '+fS(sa)+'.\n\nParece una compra a '+N+' meses sin intereses ('+fS(sa)+' × '+N+').\n¿Vincular y marcarla como '+N+' MSI?';
else if(ask&&Math.abs(ta-sa)>tol&&!(n>1&&Math.abs(ta/n-sa)<=tol))msg='Los montos no coinciden: tu registro "'+tx.merchant+'" es de '+fS(ta)+' y el cargo es de '+fS(sa)+'.\n\n¿Vincular de todos modos? El monto de tu registro no cambia.';
else if(ask)msg='¿Vincular el cargo "'+t.merchant+'" ('+fS(sa)+') con tu registro "'+tx.merchant+'"?';
if(msg&&!confirm(msg))return false;if(N)tx.msi=N;const al=_rcTok(t.merchant).filter(w=>_rcTok(tx.merchant).indexOf(w)<0);if(al.length){tx.stmtAlias=(tx.stmtAlias||[]).concat(al.filter(w=>(tx.stmtAlias||[]).indexOf(w)<0)).slice(-10);}return true;};
document.querySelectorAll('[data-rcpick]').forEach(b=>b.addEventListener('click',()=>{_rcPick=b.dataset.rcpick;_rcPickQ='';render();setTimeout(()=>{const el=document.querySelector('[data-rcpickclose]');if(el&&el.scrollIntoView)el.scrollIntoView({block:'nearest'});},120);}));
document.querySelectorAll('[data-rcpickclose]').forEach(b=>b.addEventListener('click',()=>{_rcPick=null;_rcPickQ='';render();}));
const _rpq=document.getElementById('rcPickQ');if(_rpq&&!_rpq._vpBound){_rpq._vpBound=1;let _rpt=null;_rpq.addEventListener('input',e=>{if(_rpt)clearTimeout(_rpt);_rpt=setTimeout(()=>{_rcPickQ=e.target.value;render();},300);});}
document.querySelectorAll('[data-rclink]').forEach(b=>b.addEventListener('click',()=>{const pr=String(b.dataset.rclink).split('|');const t=(r.statement_txs||[]).find(x=>x.id===pr[0]);const tx=S.txs.find(x=>x.id===pr[1]);if(!t||!tx)return;
if(!_rcPrep(t,tx.id,true))return;if(t.auto&&t.matched_id){const aid=t.matched_id;S.txs=S.txs.filter(x=>x.id!==aid);t.status='unrecognized';t.matched_id=null;delete t.auto;delete t.conf;}
const lc=tx.lifecycle||'captured';let ok=false;if(lc==='reconciled'||lc==='matched'){t.status='matched';t.msi_of=tx.id;t.conf=100;delete t.cands;delete t.suggested_id;const _st=S.statements.find(s=>s.id===r._stmtId);if(_st){_st.matched=(_st.statement_txs||[]).filter(x=>x.status==='matched').length;_st.unrecognized=(_st.statement_txs||[]).filter(x=>x.status==='unrecognized').length;}persist();ok=true;}
else ok=_rcConfirm(t,tx.id);if(!ok){persist();render();return;}_rcPick=null;_rcPickQ='';render();}));
"""
rep("document.querySelectorAll('[data-candok]').forEach(", HAND + "document.querySelectorAll('[data-candok]').forEach(", label='handlers vincular')
rep("if(cd&&_rcConfirm(t,cd.id))render();", "if(cd&&_rcPrep(t,cd.id,false)&&_rcConfirm(t,cd.id))render();", label='candidato: pregunta MSI')
rep("_VP_KEEP_FOCUS=['histSearchIn'];", "_VP_KEEP_FOCUS=['histSearchIn','rcPickQ'];", label='foco del buscador')

m = re.search(r"APP_VERSION='v[\d.]+ · [^']+'", c)
c = c.replace(m.group(0), "APP_VERSION='v6.6 · 28 Nov 2026'", 1)
print('OK   [version] -> v6.6')
with open('index.html', 'w', encoding='utf-8') as f:
    f.write(c)
print(f'Escrito index.html: {orig_len:,} -> {len(c):,} bytes')
