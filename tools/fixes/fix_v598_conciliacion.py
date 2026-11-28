#!/usr/bin/env python3
"""
fix_v598_conciliacion.py - Fase 1C del PLAN_MEJORAS_v6.md (conciliacion confiable)

Motor nuevo reconMatch() que reemplaza los dos matchers locales de doPDF:
  - Filtra por perfil + tarjeta canonica del estado de cuenta + moneda + signo (reembolsos no empatan cargos)
  - Pool: solo registros pendientes (captured/resolved). Excluye disputados, ignorados, cancelados y
    los ya conciliados con OTRO estado de cuenta (antes se re-usaban o se cerraban disputas solas)
  - Tolerancia de monto: +-$1 o +-1% (antes +-5%); stopwords ('com', 'www', 'pago'...) no cuentan como coincidencia
  - Puntuacion + asignacion 1:1: cada registro se usa para UN solo cargo
  - Los matches que propone Claude se VALIDAN con las mismas reglas; si no pasan quedan como
    sugerencia "¿Es este?" que el usuario confirma o descarta (antes se aplicaban sin revision)
  - MSI: la parcialidad mensual empata contra monto/plazo; si la compra ya se concilio en un estado
    anterior, la parcialidad se marca reconocida (msi_of) sin tocar la compra -> ya no se da de alta doble
Re-subir el mismo estado de cuenta: conserva "pagado" (paidAt) y re-vincula los registros; los que ya no
  aparecen regresan a pendiente (antes quedaban apuntando a un estado borrado)
Compromisos MSI: sin duplicados; fecha de inicio calculada desde la fecha de corte
Alta / Recurrente / Disputa heredan tarjeta y moneda del estado de cuenta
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


# ---------------------------------------------------------------- motor reconMatch
RECON_FNS = r"""const _RC_STOP=['com','www','mex','the','pago','cargo','compra','inc','llc','store','tienda','mexico','cdmx','online','col','servicio','servicios'];
function _rcTok(s){return String(s||'').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g,'').replace(/[^a-z0-9]/g,' ').split(/\s+/).filter(w=>w.length>=3&&_RC_STOP.indexOf(w)<0);}
function _rcEval(stx,tx,ctx){if(tx.entity!==S.entity)return null;const lc=tx.lifecycle||'captured';if(lc==='cancelled'||lc==='ignored'||lc==='disputed')return null;
const n=parseInt(tx.msi)||0;const ref=tx.statementRef;const here=!!(ref&&ctx.prevId&&ref.statementId===ctx.prevId);let msiOnly=false;
if(lc==='reconciled'||lc==='matched'){if(!here){if(n>1&&ref)msiOnly=true;else return null;}}
if(ctx.card&&tx.card){const tc=canonicalCard(tx.card,{entity:S.entity})||tx.card;if(tc!==ctx.card)return null;}
const sa=Math.abs(parseFloat(stx.amount||0));if(!(sa>0))return null;if(txAmt(tx)<0)return null;
const scur=stx.currency||ctx.currency||'MXN';let ta=Math.abs(parseFloat(tx.amount||0));
if((tx.currency||'MXN')!==scur){if(scur==='USD'&&tx.originalUSD)ta=Math.abs(parseFloat(tx.originalUSD));else return null;}
const tol=Math.max(1,sa*0.01);let amt=-1;let inst=false;
if(!msiOnly){if(Math.abs(ta-sa)<=0.01)amt=45;else if(Math.abs(ta-sa)<=tol)amt=30;}
if(amt<0&&n>1&&Math.abs(ta/n-sa)<=tol){amt=30;inst=true;}
if(amt<0)return null;if(msiOnly&&!inst)return null;
const sd=pDate(stx.date||''),dd=pDate(tx.date||'');if(isNaN(sd)||isNaN(dd))return null;const days=Math.abs(sd-dd)/864e5;
if(days>14&&!inst)return null;
const sw=_rcTok(stx.merchant),tw=_rcTok(tx.merchant);const wOk=sw.some(w=>tw.some(t=>t.indexOf(w)>=0||w.indexOf(t)>=0));
const ai=ctx.claude[stx.id]===tx.id;const score=amt+(inst&&days>14?5:Math.max(0,25-days*2))+(wOk?30:0)+(here?5:0)+(ai?20:0);
return{score:score,auto:wOk||(ai&&days<=5)||(here&&amt===45),sug:amt===45&&days<=5,msiOnly:msiOnly,inst:inst,here:here,days:days};}
function reconMatch(stxs,ctx){ctx.claude={};const work=stxs.filter(s=>s.status==='matched'||s.status==='unrecognized');
work.forEach(s=>{if(s.matched_id)ctx.claude[s.id]=s.matched_id;});
const pool=S.txs.filter(t=>t.entity===S.entity);const pairs=[];
work.forEach(s=>{pool.forEach(t=>{const e=_rcEval(s,t,ctx);if(e)pairs.push({s:s,t:t,e:e});});});
pairs.sort((a,b)=>b.e.score-a.e.score);const usedS={},usedT={};const links=[];
pairs.forEach(p=>{if(!p.e.auto||usedS[p.s.id]||usedT[p.t.id])return;usedS[p.s.id]=1;usedT[p.t.id]=1;links.push(p);});
const sugg={};pairs.forEach(p=>{if(usedS[p.s.id]||usedT[p.t.id]||sugg[p.s.id])return;if(!(p.e.sug||ctx.claude[p.s.id]===p.t.id))return;sugg[p.s.id]=p.t.id;usedT[p.t.id]=1;});
work.forEach(s=>{s.status='unrecognized';delete s.matched_id;delete s.msi_of;delete s.suggested_id;if(sugg[s.id])s.suggested_id=sugg[s.id];});
links.forEach(p=>{p.s.status='matched';if(p.e.msiOnly)p.s.msi_of=p.t.id;else p.s.matched_id=p.t.id;});
console.log('[Recon] v5.98: '+links.length+' vinculados, '+Object.keys(sugg).length+' sugerencias, '+work.filter(s=>s.status==='unrecognized').length+' sin reconocer (Claude propuso '+Object.keys(ctx.claude).length+')');
return{links:links};}
"""
rep("async function doPDF(e){", RECON_FNS + "async function doPDF(e){", label='motor reconMatch')

# lista que se envia a Claude: solo pendientes reales
rep("const pend=S.txs.filter(t=>t.entity===S.entity&&t.status!=='reconciled');const sum=pend.map(",
    "const pend=S.txs.filter(t=>t.entity===S.entity&&['captured','resolved'].indexOf(t.lifecycle||'captured')>=0);const sum=pend.map(",
    label='prompt: solo registros pendientes')

# ---------------------------------------------------------------- reemplazo de los dos matchers + aplicacion
a = c.find("if(res.statement_txs){const _pt=S.txs.filter(t=>t.entity===S.entity&&t.status!=='reconciled');")
b = c.find("applyEffects(_fxe);persist();}", a)
if a < 0 or b < 0:
    print('FAIL [matchers]: bloque no encontrado'); sys.exit(1)
old_block = c[a:b + len("applyEffects(_fxe);persist();}")]
if old_block.count("const _pdfStmtId=uid();") != 1 or "[Recon] Already reconciled:" not in old_block:
    print('FAIL [matchers]: forma inesperada'); sys.exit(1)
NEW_BLOCK = (
    "const _pdfStmtId=uid();let _prevStmtId=null;"
    "if(res.statement_txs){res.statement_txs.forEach(stx=>{if(!stx.id)stx.id=uid();});"
    "const _stCard0=canonicalCard(res.card_name,{entity:S.entity})||res.card_name||'';const _cut0=pDate(res.cut_date||td());"
    "const _prev=S.statements.find(s=>{if(s.entity!==S.entity)return false;const _sc=canonicalCard(s.bank,{entity:s.entity})||s.bank;"
    "if(_sc!==(_stCard0||'Desconocido'))return false;return Math.abs(pDate(s.cutDate)-_cut0)/864e5<=3;});_prevStmtId=_prev?_prev.id:null;"
    "const _rm=reconMatch(res.statement_txs,{card:_stCard0,currency:res.currency||'MXN',prevId:_prevStmtId});"
    "const _fxe=[];const _linked={};"
    "_rm.links.forEach(p=>{if(p.e.msiOnly)return;_linked[p.t.id]=1;const _i=S.txs.findIndex(x=>x.id===p.t.id);if(_i<0)return;"
    "if(p.e.here&&(S.txs[_i].lifecycle==='reconciled'||S.txs[_i].lifecycle==='matched')){S.txs[_i]=Object.assign({},S.txs[_i],{statementRef:{statementId:_pdfStmtId,statementTxId:p.s.id}});return;}"
    "const _r=transitionTx(S.txs[_i],'reconciled',{statementId:_pdfStmtId,statementTxId:p.s.id});if(!_r.ok){p.s.status='unrecognized';delete p.s.matched_id;return;}"
    "_fxe.push(..._r.sideEffects);S.txs[_i]=_r.tx;});"
    "if(_prevStmtId){let _rev=0;S.txs.forEach(t=>{if(t.statementRef&&t.statementRef.statementId===_prevStmtId&&!_linked[t.id]){t.lifecycle='captured';delete t.statementRef;delete t.reconciledAt;t.status=txStatus(t);_rev++;}});"
    "if(_rev)console.log('[Recon] v5.98: '+_rev+' registro(s) del estado anterior regresan a pendiente');}"
    "applyEffects(_fxe);persist();}"
)
c = c[:a] + NEW_BLOCK + c[b + len("applyEffects(_fxe);persist();}"):]
print('OK   [matchers reemplazados por reconMatch + aplicacion 1:1]')

# ---------------------------------------------------------------- re-subida: conservar pagado
rep("const _dupIdx=S.statements.findIndex(s=>{if(s.entity!==S.entity)return false;const _sCan=canonicalCard(s.bank,{entity:s.entity})||s.bank;if(_sCan!==_stCan)return false;const _dd=Math.abs(new Date(s.cutDate)-new Date(stmt.cutDate))/864e5;return _dd<=3;});if(_dupIdx>=0)S.statements.splice(_dupIdx,1);",
    "const _dupIdx=_prevStmtId?S.statements.findIndex(s=>s.id===_prevStmtId):S.statements.findIndex(s=>{if(s.entity!==S.entity)return false;const _sCan=canonicalCard(s.bank,{entity:s.entity})||s.bank;if(_sCan!==_stCan)return false;const _dd=Math.abs(pDate(s.cutDate)-pDate(stmt.cutDate))/864e5;return _dd<=3;});"
    "if(_dupIdx>=0){const _old=S.statements[_dupIdx];if(_old&&_old.paidAt&&!stmt.paidAt){stmt.paidAt=_old.paidAt;stmt.paidAmount=_old.paidAmount;}S.statements.splice(_dupIdx,1);}",
    label='re-subida conserva pagado')

# ---------------------------------------------------------------- sugerencias en tarjeta "no reconocido"
rep("'<p style=\"font-size:11px;color:var(--tx2);margin-bottom:8px\">&#xBF;Qu&#xE9; es este cargo?</p>'",
    "(function(){const _sx=t.suggested_id?S.txs.find(x=>x.id===t.suggested_id):null;if(!_sx)return'';"
    "return'<div style=\"background:rgba(99,102,241,.08);border:1px solid rgba(99,102,241,.35);border-radius:12px;padding:10px;margin-bottom:10px\">'"
    "+'<p style=\"font-size:11px;color:#a5b4fc;margin-bottom:4px\">&#x1F4A1; &#xBF;Es este registro tuyo?</p>'"
    "+'<p style=\"font-size:13px;font-weight:600\">'+esc(_sx.merchant)+'</p><p style=\"font-size:11px;color:var(--tx2);margin-bottom:8px\">'+esc(_sx.date)+' · '+esc(_sx.card||'')+' · '+fS(_sx.amount)+'</p>'"
    "+'<div style=\"display:flex;gap:6px\"><button class=\"btn be\" style=\"margin:0;padding:8px;font-size:12px\" data-sugok=\"'+i+'\">&#x2705; S&#xED;, es este</button>'"
    "+'<button class=\"btn bs\" style=\"margin:0;padding:8px;font-size:12px\" data-sugno=\"'+i+'\">No es</button></div></div>';})()"
    "+'<p style=\"font-size:11px;color:var(--tx2);margin-bottom:8px\">&#xBF;Qu&#xE9; es este cargo?</p>'",
    label='tarjeta: sugerencia ¿Es este?')
rep("document.querySelectorAll('[data-ignorar]').forEach(",
    "document.querySelectorAll('[data-sugok]').forEach(b=>b.addEventListener('click',()=>{const t=unrecog[parseInt(b.dataset.sugok)];if(!t)return;"
    "const _i=S.txs.findIndex(x=>x.id===t.suggested_id);if(_i<0){delete t.suggested_id;persist();render();return;}"
    "const _r=transitionTx(S.txs[_i],'reconciled',{statementId:r._stmtId,statementTxId:t.id});"
    "if(!_r.ok){alert('No se pudo vincular: ese registro ya cambió de estado ('+(S.txs[_i].lifecycle||'')+').');return;}"
    "S.txs[_i]=_r.tx;applyEffects(_r.sideEffects);t.status='matched';t.matched_id=_r.tx.id;delete t.suggested_id;"
    "const _st=S.statements.find(s=>s.id===r._stmtId);if(_st){_st.matched=(_st.statement_txs||[]).filter(x=>x.status==='matched').length;_st.unrecognized=(_st.statement_txs||[]).filter(x=>x.status==='unrecognized').length;}"
    "persist();render();}));"
    "document.querySelectorAll('[data-sugno]').forEach(b=>b.addEventListener('click',()=>{const t=unrecog[parseInt(b.dataset.sugno)];if(!t)return;delete t.suggested_id;persist();render();}));"
    "document.querySelectorAll('[data-ignorar]').forEach(",
    label='handlers sugerencia Sí/No')
rep("'<p style=\"font-size:11px;color:var(--tx2)\">'+esc(t.date)+'</p></div>'+'<p style=\"font-size:13px;font-weight:700\">'+fS(t.amount)+'</p></div>';}function rReconCreditCard",
    "'<p style=\"font-size:11px;color:var(--tx2)\">'+esc(t.date)+(t.msi_of?' · parcialidad MSI':'')+'</p></div>'+'<p style=\"font-size:13px;font-weight:700\">'+fS(t.amount)+'</p></div>';}function rReconCreditCard",
    label='tarjeta conciliada: etiqueta parcialidad MSI')

# ---------------------------------------------------------------- Alta / Recurrente / Disputa: tarjeta y moneda del estado
rep("currency:t.currency||'MXN',date:t.date||td(),time:nt(),card:_stmtCard,",
    "currency:t.currency||r.currency||'MXN',date:t.date||td(),time:nt(),card:_stmtCard,", label='alta: moneda del estado')
rep("currency:t.currency||'MXN',date:t.date||td(),time:nt(),card:cds()[0],category:'suscripciones'",
    "currency:t.currency||r.currency||'MXN',date:t.date||td(),time:nt(),card:(r.card_name?(canonicalCard(r.card_name,{entity:S.entity})||cds()[0]):cds()[0]),category:'suscripciones'",
    label='recurrente: tarjeta y moneda del estado')
rep("let newTx={id:uid(),entity:S.entity,card:cds()[0],merchant:m.tx.merchant||'Cargo desconocido',",
    "let newTx={id:uid(),entity:S.entity,card:(S.reconRes&&S.reconRes.card_name?(canonicalCard(S.reconRes.card_name,{entity:S.entity})||cds()[0]):cds()[0]),merchant:m.tx.merchant||'Cargo desconocido',",
    label='disputa: tarjeta del estado')
dm = re.search(r"amount:parseFloat\(m\.tx\.amount\)\|\|0,currency:m\.tx\.currency\|\|'MXN'", c)
if dm:
    rep(dm.group(0), "amount:parseFloat(m.tx.amount)||0,currency:m.tx.currency||(S.reconRes&&S.reconRes.currency)||'MXN'", label='disputa: moneda del estado')
else:
    print('WARN [disputa moneda]: patron no encontrado, se omite')

# ---------------------------------------------------------------- Compromisos MSI: sin duplicados + inicio desde corte
rep("const _eff=new Date();_eff.setMonth(_eff.getMonth()-(_curMonth-1));const _effStr=localISO(_eff);",
    "const _eff=(r.cut_date&&!isNaN(pDate(r.cut_date)))?pDate(r.cut_date):new Date();_eff.setDate(1);_eff.setMonth(_eff.getMonth()-(_curMonth-1));const _effStr=localISO(_eff);",
    label='MSI: inicio desde fecha de corte')
rep("if(!S.msiCommitments)S.msiCommitments=[];S.msiCommitments.push(cmt);",
    "if(!S.msiCommitments)S.msiCommitments=[];"
    "if(S.msiCommitments.some(x=>String(x.merchant||'').toLowerCase()===String(cmt.merchant||'').toLowerCase()&&parseInt(x.installments)===cmt.installments&&Math.abs((parseFloat(x.totalAmount)||0)-cmt.totalAmount)<1&&(x.cardName||'')===cmt.cardName)){"
    "alert('Este compromiso MSI ya estaba registrado.');b.textContent='✅ Ya registrado';b.disabled=true;return;}"
    "S.msiCommitments.push(cmt);",
    label='MSI: sin duplicados')

# ---------------------------------------------------------------- version
m = re.search(r"APP_VERSION='v[\d.]+ · [^']+'", c)
c = c.replace(m.group(0), "APP_VERSION='v5.98 · 28 Nov 2026'", 1)
print('OK   [version] -> v5.98')

with open('index.html', 'w', encoding='utf-8') as f:
    f.write(c)
print(f'Escrito index.html: {orig_len:,} -> {len(c):,} bytes')
