#!/usr/bin/env python3
"""
fix_v630_autoconciliacion.py - Fase 5 / Pilar 1 del Brief 3: Conciliacion automatica

Objetivo del Brief: un estado de cuenta de 60 cargos debe requerir <= 10 toques.
1. Confianza (%) visible en cada vinculo automatico.
2. Top-3 candidatos con % para cada cargo dudoso: incluye montos cercanos pero no exactos
   (p.ej. Liverpool $1,905 vs $2,000) con boton "Sí, es este" por candidato y "Ninguno".
3. Alta automatica: los cargos del estado SIN ningun candidato se crean como transacciones conciliadas
   con la marca "📋 Por verificar" (categoria sugerida por Claude). Excepciones: parcialidades MSI y creditos.
   Se puede desactivar en Config. Boton "Deshacer altas automaticas" en el resultado.
4. Historial: insignia "📋 Verifica", filtro "📋 Por verificar" y "Marcar todos como verificados";
   el detalle tiene "✓ Marcar como verificado".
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


# ---------------------------------------------------------------- categoria sugerida por Claude en el PDF
rep('"statement_txs":[{"merchant":"nombre","amount":0,"date":"YYYY-MM-DD","matched_id":null,"status":"matched|unrecognized|credit"}]',
    '"statement_txs":[{"merchant":"nombre","amount":0,"date":"YYYY-MM-DD","matched_id":null,"status":"matched|unrecognized|credit","category":"restaurante/supermercado/gasolina/salud/entretenimiento/hotel/transporte/ropa/tecnologia/suscripcion/comision/otro"}]',
    label='prompt PDF: categoria por cargo')
rep("statement_txs:{type:'array',items:_S({merchant:_str,amount:_num,date:_str,currency:_nul(_str),matched_id:_nul(_str),status:",
    "statement_txs:{type:'array',items:_S({merchant:_str,amount:_num,date:_str,currency:_nul(_str),category:_nul(_str),matched_id:_nul(_str),status:",
    label='esquema PDF: categoria por cargo')

# ---------------------------------------------------------------- motor: candidatos amplios + confianza
LOOSE = r"""function _rcLoose(stx,tx,ctx){if(tx.entity!==S.entity)return null;const lc=tx.lifecycle||'captured';const ref=tx.statementRef;const here=!!(ref&&ctx.prevId&&ref.statementId===ctx.prevId);
if(!(lc==='captured'||lc==='resolved'||((lc==='reconciled'||lc==='matched')&&here)))return null;
let _cm=false;if(ctx.card&&tx.card){const tc=canonicalCard(tx.card,{entity:S.entity})||tx.card;if(tc!==ctx.card)_cm=true;}
const sa=Math.abs(parseFloat(stx.amount||0));if(!(sa>0)||txAmt(tx)<=0)return null;const scur=stx.currency||ctx.currency||'MXN';if((tx.currency||'MXN')!==scur)return null;
const ta=Math.abs(parseFloat(tx.amount||0));const rel=Math.abs(ta-sa)/sa;const sd=pDate(stx.date||''),dd=pDate(tx.date||'');if(isNaN(sd)||isNaN(dd))return null;const days=Math.abs(sd-dd)/864e5;if(days>14)return null;
const sw=_rcTok(stx.merchant),tw=_rcTok(tx.merchant);const wOk=sw.some(w=>tw.some(t=>t.indexOf(w)>=0||w.indexOf(t)>=0));
if(_cm&&!(wOk&&rel<=0.01&&days<=5))return null;if(!((wOk&&rel<=0.30)||(rel<=0.02&&days<=5)))return null;return(_cm?v=>Math.min(55,v):v=>v)(Math.max(5,Math.round(45*(1-Math.min(rel,0.3)/0.3)+Math.max(0,20-days*1.5)+(wOk?30:0))));}
function _rcIsInstallment(stx,res){const m=String(stx.merchant||'');if(/\b\d{1,2}\s*\/\s*\d{1,2}\b|parcialidad|\(\d{3}:\d{3}\)|pago\s+\d+\s+de\s+\d+|\bmsi\b|meses sin/i.test(m))return true;
const a=Math.abs(parseFloat(stx.amount||0));const sw=_rcTok(m);return(res.msi_charges||[]).some(x=>Math.abs((parseFloat(x.monthly_amount)||0)-a)<=1&&_rcTok(x.merchant).some(w=>sw.some(t=>t.indexOf(w)>=0||w.indexOf(t)>=0)));}
"""
rep("function reconMatch(stxs,ctx){", LOOSE + "function reconMatch(stxs,ctx){", label='candidatos amplios + deteccion de parcialidades')
rep("links.forEach(p=>{p.s.status='matched';if(p.e.msiOnly)p.s.msi_of=p.t.id;else p.s.matched_id=p.t.id;});",
    "links.forEach(p=>{p.s.status='matched';p.s.conf=Math.min(99,Math.round(Math.min(p.e.score,120)/120*100));if(p.e.msiOnly)p.s.msi_of=p.t.id;else p.s.matched_id=p.t.id;});"
    # top-3 candidatos por cargo dudoso (pares estrictos no usados + amplios)
    "work.filter(s=>s.status==='unrecognized').forEach(s=>{const C={};"
    "pairs.forEach(p=>{if(p.s===s&&!_linkedIds[p.t.id]&&!p.e.msiOnly){const v=Math.min(98,Math.round(Math.min(p.e.score,120)/120*100));if(!C[p.t.id]||C[p.t.id]<v)C[p.t.id]=v;}});"
    "pool.forEach(t=>{if(_linkedIds[t.id])return;const v=_rcLoose(s,t,ctx);if(v!==null){const pc=Math.min(90,v);if(!C[t.id]||C[t.id]<pc)C[t.id]=pc;}});"
    "s.cands=Object.keys(C).map(id=>({id:id,pct:C[id]})).sort((a,b)=>b.pct-a.pct).slice(0,3);if(!s.cands.length)delete s.cands;});",
    label='confianza + top-3 candidatos')
rep("work.forEach(s=>{s.status='unrecognized';delete s.matched_id;delete s.msi_of;delete s.suggested_id;",
    "const _linkedIds={};links.forEach(p=>{_linkedIds[p.t.id]=1;});work.forEach(s=>{s.status='unrecognized';delete s.matched_id;delete s.msi_of;delete s.suggested_id;delete s.cands;delete s.conf;delete s.auto;",
    label='limpieza de campos al recalcular')

# ---------------------------------------------------------------- alta automatica en doPDF
rep("applyEffects(_fxe);persist();}",
    "if(localStorage.getItem('vp_ac')!=='0'){const _cts=cats();const _cdl=cds();const _acCard=(_stCard0&&_cdl.indexOf(_stCard0)>=0)?_stCard0:(_cdl[0]||'');let _na=0;"
    "const _disp=S.txs.filter(t=>t.entity===S.entity&&t.lifecycle==='disputed');res.statement_txs.forEach(stx=>{if(stx.status!=='unrecognized'||(stx.cands&&stx.cands.length)||_rcIsInstallment(stx,res))return;const _amt=Math.abs(parseFloat(stx.amount||0));if(!(_amt>0))return;if(_disp.some(t=>Math.abs(Math.abs(parseFloat(t.amount||0))-_amt)<=1&&Math.abs(pDate(t.date)-pDate(stx.date))/864e5<=60)){stx.disputeHint=true;return;}"
    "const _nt={id:'a_'+uid(),entity:S.entity,card:_acCard,merchant:stx.merchant||'Cargo',category:mCat(stx.category||'',_cts,S.entity),amount:_amt,currency:stx.currency||res.currency||'MXN',"
    "date:/^\\d{4}-\\d{2}-\\d{2}$/.test(stx.date||'')?stx.date:(res.cut_date||td()),time:'',msi:null,cfdi:S.entity==='empresarial'?{rfc:'',folio:''}:null,status:'pending',lifecycle:'captured',"
    "needsReview:true,autoCreated:'stmt',notes:'Alta automática desde estado de cuenta '+(res.card_name||'')+' (corte '+(res.cut_date||'?')+')',createdAt:new Date().toISOString()};"
    "const _r2=transitionTx(_nt,'reconciled',{statementId:_pdfStmtId,statementTxId:stx.id});const _fin=_r2.ok?_r2.tx:_nt;S.txs.unshift(_fin);if(_r2.ok)_fxe.push(..._r2.sideEffects);"
    "stx.status='matched';stx.matched_id=_fin.id;stx.auto=true;_na++;});if(_na)console.log('[Recon] v6.3: '+_na+' alta(s) automática(s) por verificar');}"
    "applyEffects(_fxe);persist();}",
    label='alta automatica de cargos sin candidatos')

# ---------------------------------------------------------------- tarjeta de cargo dudoso: top-3 con %
a = c.find("(function(){const _sx=t.suggested_id?S.txs.find(x=>x.id===t.suggested_id):null;if(!_sx)return'';")
end_marker = "data-sugno=\"'+i+'\">No es</button></div></div>';})()"
b = c.find(end_marker, a)
if a < 0 or b < 0:
    print('FAIL [tarjeta candidatos]'); sys.exit(1)
c = c[:a] + (
    "(function(){if(t.disputeHint&&!(t.cands&&t.cands.length))return'<p style=\"font-size:11px;color:#fbbf24;margin-bottom:8px\">⚠️ Parece un cargo que tienes en disputa — revísalo antes de darlo de alta.</p>';const cs=(t.cands||[]).map(x=>({x:x,tx:S.txs.find(y=>y.id===x.id)})).filter(o=>o.tx);if(!cs.length)return'';"
    "return'<div style=\"background:rgba(99,102,241,.08);border:1px solid rgba(99,102,241,.35);border-radius:12px;padding:10px;margin-bottom:10px\">'"
    "+'<p style=\"font-size:11px;color:#a5b4fc;margin-bottom:6px\">&#x1F4A1; &#xBF;Es alguno de tus registros?</p>'"
    "+cs.map((o,j)=>'<div style=\"display:flex;align-items:center;gap:8px;padding:6px 0;border-top:1px solid rgba(99,102,241,.2)\"><div style=\"flex:1;min-width:0\"><p style=\"font-size:12px;font-weight:600\">'+esc(o.tx.merchant)+' · '+fS(o.tx.amount)+'</p><p style=\"font-size:10px;color:var(--tx2)\">'+esc(o.tx.date)+' · '+esc(o.tx.card||'')+'</p></div>'"
    "+'<span style=\"font-size:11px;font-weight:700;color:'+(o.x.pct>=70?'#34d399':(o.x.pct>=45?'#fbbf24':'var(--tx3)'))+'\">'+o.x.pct+'%</span>'"
    "+'<button class=\"btn be\" style=\"margin:0;width:auto;padding:7px 10px;font-size:11px\" data-candok=\"'+i+':'+j+'\">S&#xED;</button></div>').join('')"
    "+'<button class=\"btn bs\" style=\"margin:6px 0 0;padding:7px;font-size:11px\" data-candno=\"'+i+'\">Ninguno de estos</button></div>';})()"
) + c[b + len(end_marker):]
print('OK   [tarjeta: top-3 candidatos con %]')
rep("document.querySelectorAll('[data-sugok]').forEach(",
    "const _rcConfirm=(t,txId)=>{const _i=S.txs.findIndex(x=>x.id===txId);if(_i<0)return false;const _r=transitionTx(S.txs[_i],'reconciled',{statementId:r._stmtId,statementTxId:t.id});"
    "if(!_r.ok){alert('No se pudo vincular: ese registro ya cambió de estado ('+(S.txs[_i].lifecycle||'')+').');return false;}S.txs[_i]=_r.tx;applyEffects(_r.sideEffects);const _scd=r.card_name?canonicalCard(r.card_name,{entity:S.entity}):null;if(_scd&&cds().indexOf(_scd)>=0&&_r.tx.card!==_scd){S.txs[_i]=Object.assign({},_r.tx,{card:_scd});}"
    "t.status='matched';t.matched_id=_r.tx.id;t.conf=100;delete t.cands;delete t.suggested_id;(r.statement_txs||[]).forEach(o=>{if(o.cands){o.cands=o.cands.filter(c=>c.id!==txId);if(!o.cands.length)delete o.cands;}});const _st=S.statements.find(s=>s.id===r._stmtId);"
    "if(_st){_st.matched=(_st.statement_txs||[]).filter(x=>x.status==='matched').length;_st.unrecognized=(_st.statement_txs||[]).filter(x=>x.status==='unrecognized').length;}persist();return true;};"
    "document.querySelectorAll('[data-candok]').forEach(b=>b.addEventListener('click',()=>{const pr=String(b.dataset.candok).split(':');const t=unrecog[parseInt(pr[0])];if(!t||!t.cands)return;const cd=t.cands[parseInt(pr[1])];if(cd&&_rcConfirm(t,cd.id))render();}));"
    "document.querySelectorAll('[data-candno]').forEach(b=>b.addEventListener('click',()=>{const t=unrecog[parseInt(b.dataset.candno)];if(!t)return;delete t.cands;delete t.suggested_id;persist();render();}));"
    "document.getElementById('undoAutoBtn')?.addEventListener('click',()=>{const ids=S.txs.filter(x=>x.autoCreated==='stmt'&&x.needsReview&&x.statementRef&&x.statementRef.statementId===r._stmtId).map(x=>x.id);if(!ids.length)return;"
    "if(!confirm('¿Deshacer '+ids.length+' alta(s) automática(s)? Esos cargos regresan a \"no reconocidos\" para que decidas cada uno.'))return;const set=new Set(ids);"
    "(r.statement_txs||[]).forEach(s=>{if(s.auto&&set.has(s.matched_id)){s.status='unrecognized';s.matched_id=null;delete s.auto;delete s.conf;}});S.txs=S.txs.filter(x=>!set.has(x.id));"
    "const _st=S.statements.find(s=>s.id===r._stmtId);if(_st){_st.matched=(_st.statement_txs||[]).filter(x=>x.status==='matched').length;_st.unrecognized=(_st.statement_txs||[]).filter(x=>x.status==='unrecognized').length;}persist();render();});"
    "document.querySelectorAll('[data-sugok]').forEach(",
    label='handlers: confirmar candidato, ninguno, deshacer altas')

# ---------------------------------------------------------------- resumen del resultado
rep("'<div class=\"sbox\"style=\"text-align:center\"><div class=\"sv\"style=\"font-size:16px\">'+fS(r.total_balance||0)+'</div><div class=\"sl\">Saldo</div></div>'+'</div>'+summaryBlock",
    "'<div class=\"sbox\"style=\"text-align:center\"><div class=\"sv\"style=\"font-size:16px\">'+fS(r.total_balance||0)+'</div><div class=\"sl\">Saldo</div></div>'+'</div>'"
    "+(function(){const st=r.statement_txs||[];const nAuto=st.filter(x=>x.status==='matched'&&!x.auto).length;const nNew=st.filter(x=>x.auto).length;const nAsk=st.filter(x=>x.status==='unrecognized').length;"
    "return'<div style=\"background:var(--bg2);border:1px solid var(--bd);border-radius:12px;padding:10px 12px;margin-bottom:14px;font-size:12px;line-height:1.7\">'"
    "+'✅ <b>'+nAuto+'</b> conciliado'+(nAuto===1?'':'s')+' automáticamente<br>📋 <b>'+nNew+'</b> dado'+(nNew===1?'':'s')+' de alta — por verificar en Historial<br>❓ <b>'+nAsk+'</b> por decidir'"
    "+(nNew?'<button class=\"btn bs\" id=\"undoAutoBtn\" style=\"margin:8px 0 0;padding:7px;font-size:11px\">↩︎ Deshacer altas automáticas</button>':'')+'</div>';})()"
    "+summaryBlock", label='resumen: automaticos / altas / por decidir')
rep("(t.msi_of?' · parcialidad MSI':'')", "(t.msi_of?' · parcialidad MSI':'')+(t.auto?' · 📋 alta automática':(t.conf?' · '+t.conf+'%':''))", label='tarjeta conciliada: confianza / alta')

# ---------------------------------------------------------------- Historial: por verificar
rep("t.editedAt?'<span class=\"badge\"style=\"background:rgba(99,102,241,.15);color:#a5b4fc\">✏ editado</span>':''].filter(Boolean)",
    "t.editedAt?'<span class=\"badge\"style=\"background:rgba(99,102,241,.15);color:#a5b4fc\">✏ editado</span>':'',t.needsReview?'<span class=\"badge\"style=\"background:rgba(245,158,11,.18);color:#fbbf24\">📋 Verifica</span>':''].filter(Boolean)",
    label='insignia 📋 Verifica')
rep("const _primary=['all','pending','msi'];const _allPills=[['all','Todos'],",
    "const _primary=['all','review','pending','msi'];const _allPills=[['all','Todos'],['review','📋 Por verificar'],", label='filtro Por verificar')
rep("return'<button class=\"fp '+(S.hFilter===v?'fa':'')+'\"data-hf=\"'+v+'\">'+l+' ('+n+')</button>';",
    "if(v==='review'&&!n&&S.hFilter!=='review')return'';return'<button class=\"fp '+(S.hFilter===v?'fa':'')+'\"data-hf=\"'+v+'\">'+l+' ('+n+')</button>';", label='filtro oculto si no hay pendientes')
rep("(S.hFilter==='closed'&&isTxClosed(t)));", "(S.hFilter==='closed'&&isTxClosed(t))||(S.hFilter==='review'&&t.needsReview));", label='filtro: logica')
rep("closed:_bsc.filter(isTxClosed).length};", "closed:_bsc.filter(isTxClosed).length,review:_bsc.filter(t=>t.needsReview).length};", label='filtro: contador')
rep("(S.hFilter==='closed'?'Cerrados':S.hFilter)", "(S.hFilter==='closed'?'Cerrados':(S.hFilter==='review'?'Por verificar':S.hFilter))", label='filtro: etiqueta')
rep("const pills='<div class=\"fpills\">'+_pillsHtml+_toggleBtn+'</div>';",
    "const pills='<div class=\"fpills\">'+_pillsHtml+_toggleBtn+'</div>'+(S.hFilter==='review'&&_hc.review?'<button class=\"btn be\" id=\"verifyAllBtn\" style=\"margin:6px 0 10px;padding:9px;font-size:12px\">✓ Marcar los '+_hc.review+' como verificados</button>':'');",
    label='verificar todos')
rep("const _hsi=document.getElementById('histSearchIn');",
    "document.getElementById('verifyAllBtn')?.addEventListener('click',()=>{const L=S.txs.filter(t=>t.entity===S.entity&&t.needsReview);if(!L.length)return;"
    "if(!confirm('¿Marcar '+L.length+' alta(s) automática(s) como verificadas?'))return;L.forEach(t=>{delete t.needsReview;});S.hFilter='all';persist();render();});"
    "const _hsi=document.getElementById('histSearchIn');", label='handler verificar todos')
rep("'<div style=\"display:grid;grid-template-columns:1fr 1fr;gap:8px\">'+\n'<button class=\"btn bs\" id=\"tdDel\" style=\"margin:0\">🗑️ Eliminar</button>'",
    "(t.needsReview?'<div style=\"background:rgba(245,158,11,.1);border:1px solid rgba(245,158,11,.35);border-radius:12px;padding:10px;margin-bottom:8px\"><p style=\"font-size:12px;color:#fbbf24;margin-bottom:6px\">📋 Alta automática desde tu estado de cuenta. Revisa la categoría y los datos.</p><button class=\"btn be\" id=\"tdVerify\" style=\"margin:0;padding:9px;font-size:12px\">✓ Marcar como verificado</button></div>':'')+"
    "'<div style=\"display:grid;grid-template-columns:1fr 1fr;gap:8px\">'+\n'<button class=\"btn bs\" id=\"tdDel\" style=\"margin:0\">🗑️ Eliminar</button>'",
    label='detalle: verificar')
rep("document.getElementById('tdDel')?.addEventListener(",
    "document.getElementById('tdVerify')?.addEventListener('click',()=>{const t=S.txs.find(x=>x.id===S.txDetail);if(!t)return;delete t.needsReview;persist();render();});"
    "document.getElementById('tdDel')?.addEventListener(", label='detalle: handler verificar')

# ---------------------------------------------------------------- Config: interruptor
rep("&#x1F50D; Revisar duplicados</button>",
    "&#x1F50D; Revisar duplicados</button><label style=\"display:flex;gap:10px;align-items:flex-start;font-size:12px;color:var(--tx2);margin:12px 0 4px;line-height:1.4\">"
    "<input type=\"checkbox\" id=\"autoCreateChk\" style=\"margin-top:2px;width:18px;height:18px;flex-shrink:0\" ${localStorage.getItem('vp_ac')!=='0'?'checked':''}>"
    "<span>Al conciliar, dar de alta automáticamente los cargos del estado de cuenta que no tengas registrados (quedan como 📋 por verificar)</span></label>",
    label='Config: interruptor alta automatica')
rep("document.getElementById('auditDupBtn')?.addEventListener(",
    "document.getElementById('autoCreateChk')?.addEventListener('change',e=>{try{localStorage.setItem('vp_ac',e.target.checked?'1':'0');}catch(_e){}});"
    "document.getElementById('auditDupBtn')?.addEventListener(", label='Config: handler interruptor')

m = re.search(r"APP_VERSION='v[\d.]+ · [^']+'", c)
c = c.replace(m.group(0), "APP_VERSION='v6.3 · 28 Nov 2026'", 1)
print('OK   [version] -> v6.3')
with open('index.html', 'w', encoding='utf-8') as f:
    f.write(c)
print(f'Escrito index.html: {orig_len:,} -> {len(c):,} bytes')
