#!/usr/bin/env python3
"""
fix_v681_sugerir_suscripcion.py - Conciliar sugiere la suscripcion con el mismo nombre aunque el monto sea distinto
(pedido de Francisco), al subir un estado de cuenta y al abrir uno ya cargado.

1. _rcSubSuggest(renglones, tarjeta): para cada cargo no reconocido busca cargos de suscripcion (plantilla o instancia)
   no conciliados, mismo perfil/moneda, misma tarjeta si se identifica, fecha a <=12 dias y nombre en comun (o alias),
   CUALQUIER diferencia de monto -> candidato con marca "🔁 suscripción · monto distinto".
   Corre al final de reconMatch (antes de la alta automatica: con candidato ya no se da de alta como gasto nuevo) y al
   abrir un estado ya cargado (data-resumestmt). "Ninguno de estos" lo recuerda (candNo) y no vuelve a sugerirlo.
2. Al vincular con monto distinto pregunta "¿X cambió de precio?":
   Aceptar = la suscripcion cambio -> se actualiza desde el mes del cargo (este y los siguientes, v6.8);
   Cancelar = fue solo este cargo -> el registro toma el monto del estado de cuenta, la suscripcion no cambia.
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


SUG = r"""function _rcSubSuggest(L,card){let n=0;const linked={};S.txs.forEach(t=>{if(t.statementRef)linked[t.id]=1;});(L||[]).forEach(s=>{if(s.status!=='unrecognized'||s.candNo)return;const sa=Math.abs(parseFloat(s.amount||0));const sd=pDate(s.date||'');if(!(sa>0)||isNaN(sd))return;
const sw=_rcTok(s.merchant);if(!sw.length)return;const C=(s.cands||[]).slice();let ch=false;
S.txs.forEach(t=>{if(t.entity!==S.entity||!(t.isRecurring||t.isRecurringInstance)||linked[t.id]||!inSpend(t))return;const lc=t.lifecycle||'captured';if(!(lc==='captured'||lc==='resolved'))return;if((t.currency||'MXN')!==(s.currency||'MXN'))return;
if(card&&t.card){const tc=canonicalCard(t.card,{entity:S.entity})||t.card;if(tc!==card)return;}const dd=pDate(t.date||'');if(isNaN(dd))return;const days=Math.abs(dd-sd)/864e5;if(days>12)return;
const tw=_rcTok(t.merchant).concat(t.stmtAlias||[]);if(!sw.some(w=>tw.some(x=>x.indexOf(w)>=0||w.indexOf(x)>=0)))return;if(Math.abs(Math.abs(parseFloat(t.amount||0))-sa)<=Math.max(1,sa*0.01))return;
const ex=C.find(x=>x.id===t.id);if(ex){if(!ex.sub){ex.sub=1;ch=true;}}else{C.push({id:t.id,pct:Math.max(40,70-Math.round(days*2)),sub:1});ch=true;}});
if(ch){s.cands=C.sort((a,b)=>b.pct-a.pct).slice(0,3);n++;}});if(n)console.log('[Recon] v6.8.1: '+n+' cargo(s) con sugerencia de suscripción (monto distinto)');return n;}
"""
rep("function reconMatch(stxs,ctx){", SUG + "function reconMatch(stxs,ctx){", label='_rcSubSuggest')
rep("if(!s.cands.length)delete s.cands;});\nconsole.log('[Recon] v5.98: '",
    "if(!s.cands.length)delete s.cands;});try{_rcSubSuggest(work,ctx.card);}catch(_e){console.warn('[Recon] sub suggest',_e);}\nconsole.log('[Recon] v5.98: '",
    label='reconMatch: sugerir suscripciones')
rep("statement_txs:st.statement_txs,_stmtId:st.id};S.tab='reconcile';S.screen='reconResult';render();",
    "statement_txs:st.statement_txs,_stmtId:st.id};try{const _cd0=st.bank?canonicalCard(st.bank,{entity:S.entity}):null;if(_rcSubSuggest(st.statement_txs,(_cd0&&cds().indexOf(_cd0)>=0)?_cd0:null))persist();}catch(_e){console.warn('[Recon] sub suggest',_e);}S.tab='reconcile';S.screen='reconResult';render();",
    label='estado ya cargado: sugerir al abrir')
rep("if(!t)return;delete t.cands;delete t.suggested_id;persist();render();", "if(!t)return;delete t.cands;delete t.suggested_id;t.candNo=1;persist();render();", label='Ninguno de estos: recordar')
rep("+esc(o.tx.merchant)+' · '+fS(o.tx.amount)+'</p>",
    "+esc(o.tx.merchant)+' · '+fS(o.tx.amount)+(o.x.sub?'</p><p style=\"font-size:10px;color:#a5b4fc;font-weight:700\">🔁 Suscripción · monto distinto ('+fS(t.amount)+' en el estado)':'')+'</p>",
    label='candidato: marca suscripcion')

# pregunta al vincular
rep("+'.\\n\\nAceptar: actualizar la suscripción a '+fS(sa)+' desde '+_mcLabel(fm)+'.\\nCancelar: solo vincular, sin cambiar el precio.'))window._rcPendPrice={id:_tmR.id,amt:Math.round(sa*100)/100,from:fm};}",
    "+'.\\n\\nAceptar: sí cambió → actualizar la suscripción a '+fS(sa)+' desde '+_mcLabel(fm)+' (este cargo y los siguientes).\\nCancelar: fue solo este cargo → ajustar este registro a '+fS(sa)+' sin cambiar la suscripción.'))window._rcPendPrice={id:_tmR.id,amt:Math.round(sa*100)/100,from:fm};else window._rcPendPrice={id:_tmR.id,amt:Math.round(sa*100)/100,from:fm,only:tx.id};}",
    label='pregunta: cambio de precio / solo este cargo')
rep("if(_pp){const _tm=S.txs.find(x=>x.id===_pp.id);if(_tm){_subApplyPrice(_tm,_pp.amt,_pp.from);persist();render();_pm=' · '+_tm.merchant+' actualizado a '+fS(_pp.amt)+' desde '+_mcLabel(_pp.from);}}",
    "if(_pp&&_pp.only){const _x=S.txs.find(x=>x.id===_pp.only);if(_x){_x.amount=_pp.amt;persist();render();_pm=' · monto ajustado a '+fS(_pp.amt)+' solo en este cargo';}}else if(_pp){const _tm=S.txs.find(x=>x.id===_pp.id);if(_tm){_subApplyPrice(_tm,_pp.amt,_pp.from);persist();render();_pm=' · '+_tm.merchant+' actualizado a '+fS(_pp.amt)+' desde '+_mcLabel(_pp.from);}}",
    label='aplicar: solo este cargo')

m = re.search(r"APP_VERSION='v[\d.]+ · [^']+'", c)
c = c.replace(m.group(0), "APP_VERSION='v6.8.1 · 28 Nov 2026'", 1)
print('OK   [version] -> v6.8.1')
with open('index.html', 'w', encoding='utf-8') as f:
    f.write(c)
print(f'Escrito index.html: {orig_len:,} -> {len(c):,} bytes')
