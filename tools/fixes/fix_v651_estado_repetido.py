#!/usr/bin/env python3
"""
fix_v651_estado_repetido.py - Proteccion contra estados de cuenta subidos dos veces sin ser reconocidos como el mismo

Caso: si al leer el PDF por segunda vez Claude devuelve otro nombre de tarjeta o una fecha de corte >3 dias distinta,
el estado no se reconoce como el mismo y, con la alta automatica, se duplicarian los cargos ya conciliados.

Regla (corre SIEMPRE, con o sin alta automatica): un cargo "no reconocido" se marca como ya registrado (status
'ignored', dupOf/dupStmt) si existe un registro conciliado con OTRO estado de cuenta con: mismo monto exacto,
fecha a <=5 dias, comercio en comun (o <=2 dias), misma tarjeta si se pudo identificar, y la fecha del cargo NO es
posterior al corte de ese otro estado (un cargo posterior al corte pertenece al siguiente estado: es nuevo).
Resultado: seccion "🔁 ya registrados" con "Es nuevo" por cargo; si son >= la mitad, aviso "Parece que este estado ya
lo habias subido" con "Quitar esta subida duplicada" (borra solo la nueva subida y lo vinculado a ella).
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


rep("if(localStorage.getItem('vp_ac')!=='0'){const _cts=cats();",
    "{const _cdl0=cds();const _stOK=!!(_stCard0&&_cdl0.indexOf(_stCard0)>=0);let _nd=0;"
    "res.statement_txs.forEach(stx=>{if(stx.status!=='unrecognized')return;const _a=Math.abs(parseFloat(stx.amount||0));if(!(_a>0))return;const _sd=pDate(stx.date||'');if(isNaN(_sd))return;const _sw=_rcTok(stx.merchant);"
    "const _o=S.txs.find(t=>{if(t.entity!==S.entity||!inSpend(t)||!t.statementRef)return false;const sid=t.statementRef.statementId;if(sid===_pdfStmtId||sid===_prevStmtId)return false;"
    "if(Math.abs(Math.abs(parseFloat(t.amount||0))-_a)>0.01)return false;const dd=Math.abs(pDate(t.date)-_sd)/864e5;if(!(dd<=5))return false;"
    "if(_stOK&&t.card){const tc=canonicalCard(t.card,{entity:S.entity})||t.card;if(tc!==_stCard0)return false;}"
    "const os=S.statements.find(s=>s.id===sid);if(os&&os.cutDate&&!isNaN(pDate(os.cutDate))&&_sd>pDate(os.cutDate))return false;"
    "const tw=_rcTok(t.merchant);const wOk=_sw.some(w=>tw.some(x=>x.indexOf(w)>=0||w.indexOf(x)>=0));return wOk||dd<=2;});"
    "if(_o){stx.status='ignored';stx.dupOf=_o.id;stx.dupStmt=_o.statementRef.statementId;delete stx.cands;delete stx.suggested_id;_nd++;}});"
    "if(_nd)console.log('[Recon] v6.5.1: '+_nd+' cargo(s) ya conciliados en otro estado de cuenta — no se dan de alta');}"
    "if(localStorage.getItem('vp_ac')!=='0'){const _cts=cats();",
    label='marcar cargos ya conciliados en otro estado')

rep("})()+summaryBlock",
    "})()+(function(){const st=r.statement_txs||[];const D=st.filter(x=>x.dupOf);if(!D.length)return'';const cnt={};D.forEach(x=>{cnt[x.dupStmt]=(cnt[x.dupStmt]||0)+1;});"
    "const sid=Object.keys(cnt).sort((a,b)=>cnt[b]-cnt[a])[0];const os=S.statements.find(s=>s.id===sid);const charges=st.filter(x=>x.status!=='credit').length;const whole=D.length>=Math.max(3,charges*0.5);"
    "const where=os?esc(os.bank)+' (corte '+esc(os.cutDate)+')':'otro estado de cuenta';const shown=whole?D.slice(0,5):D;"
    "return'<div class=\"card\" style=\"border:1px solid rgba(245,158,11,.45);background:rgba(245,158,11,.08)\">'"
    "+(whole?'<p style=\"font-weight:700;font-size:13px;margin-bottom:4px\">⚠️ Parece que este estado de cuenta ya lo habías subido</p><p style=\"font-size:11px;color:var(--tx2);margin-bottom:8px\">'+D.length+' de '+charges+' cargos ya están conciliados en '+where+'. No se dieron de alta de nuevo.</p><button class=\"btn br\" id=\"dupStmtDel\" style=\"margin:0 0 8px;padding:8px;font-size:12px\">🗑 Quitar esta subida duplicada</button>'"
    ":'<p style=\"font-weight:700;font-size:13px;margin-bottom:4px\">🔁 '+D.length+' cargo'+(D.length===1?'':'s')+' ya registrado'+(D.length===1?'':'s')+' en otro estado de cuenta</p><p style=\"font-size:11px;color:var(--tx2);margin-bottom:6px\">No se dieron de alta para no duplicarlos ('+where+').</p>')"
    "+shown.map(x=>{const t=S.txs.find(y=>y.id===x.dupOf);return'<div style=\"display:flex;justify-content:space-between;align-items:center;gap:8px;padding:6px 0;border-top:1px solid var(--bd);font-size:11px\"><span>'+esc(x.merchant)+' · '+fS(x.amount)+' · '+esc(x.date)+(t?' → '+esc(t.merchant):'')+'</span><button class=\"rib\" data-dupnew=\"'+st.indexOf(x)+'\" style=\"white-space:nowrap\">Es nuevo</button></div>';}).join('')"
    "+(D.length>shown.length?'<p style=\"font-size:11px;color:var(--tx3);padding-top:6px\">…y '+(D.length-shown.length)+' más</p>':'')+'</div>';})()+summaryBlock",
    label='resultado: seccion ya registrados / aviso de estado repetido')

rep("document.querySelectorAll('[data-candok]').forEach(",
    "document.querySelectorAll('[data-dupnew]').forEach(b=>b.addEventListener('click',()=>{const x=(r.statement_txs||[])[parseInt(b.dataset.dupnew)];if(!x)return;x.status='unrecognized';delete x.dupOf;delete x.dupStmt;"
    "const _st=S.statements.find(s=>s.id===r._stmtId);if(_st){_st.unrecognized=(_st.statement_txs||[]).filter(y=>y.status==='unrecognized').length;}persist();render();}));"
    "document.getElementById('dupStmtDel')?.addEventListener('click',()=>{const sid=r._stmtId;if(!sid)return;"
    "if(!confirm('¿Quitar esta subida duplicada?\\n\\nSe elimina este estado de cuenta y lo que se vinculó o dio de alta con él. El estado original y sus conciliaciones no se tocan.'))return;"
    "S.txs=S.txs.filter(t=>!(t.autoCreated==='stmt'&&t.statementRef&&t.statementRef.statementId===sid));"
    "S.txs.forEach(t=>{if(t.statementRef&&t.statementRef.statementId===sid){t.lifecycle='captured';delete t.statementRef;delete t.reconciledAt;t.status=txStatus(t);}});"
    "S.statements=S.statements.filter(s=>s.id!==sid);S.reconRes=null;S.screen='main';persist();render();setTimeout(()=>alert('✅ Subida duplicada eliminada.'),60);});"
    "document.querySelectorAll('[data-candok]').forEach(",
    label='handlers: es nuevo / quitar subida duplicada')

m = re.search(r"APP_VERSION='v[\d.]+ · [^']+'", c)
c = c.replace(m.group(0), "APP_VERSION='v6.5.1 · 28 Nov 2026'", 1)
print('OK   [version] -> v6.5.1')
with open('index.html', 'w', encoding='utf-8') as f:
    f.write(c)
print(f'Escrito index.html: {orig_len:,} -> {len(c):,} bytes')
