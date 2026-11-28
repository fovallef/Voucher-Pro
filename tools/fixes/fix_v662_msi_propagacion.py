#!/usr/bin/env python3
"""
fix_v662_msi_propagacion.py - Una compra a MSI ya conciliada se vincula sola con sus mensualidades en estados de cuenta
que ya estaban cargados y pendientes (pedido de Francisco: Mercado Pago 12 MSI).

Antes: la parcialidad solo se reconocia al SUBIR un estado (reconMatch). Los estados ya cargados seguian marcando la
mensualidad como "no reconocido".

_rcMsiPropagate(tx): para cada estado de cuenta del mismo perfil, tarjeta y moneda que aun no tenga un renglon de esa
compra, busca UN cargo no reconocido con monto = total/N (±1%, min $1), comercio en comun (nombre o alias aprendido
tx.stmtAlias) y fecha entre la compra (-3 dias) y N+1 meses despues -> status matched, msi_of=tx.id.
Se ejecuta: al vincular (buscador, "Si" de candidato, sugerencia) -> el aviso dice cuantas mensualidades encontro;
y una vez en cada arranque para todas las compras MSI conciliadas (idempotente; solo toca renglones no reconocidos).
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


PROP = r"""function _rcMsiPropagate(tx){const n=parseInt(tx&&tx.msi)||0;if(n<2||!inSpend(tx))return 0;const ta=Math.abs(parseFloat(tx.amount||0));const per=ta/n;const tol=Math.max(1,per*0.01);const d0=pDate(tx.date||'');if(isNaN(d0))return 0;
const dEnd=new Date(d0.getFullYear(),d0.getMonth()+n+1,d0.getDate());const tw=_rcTok(tx.merchant).concat(tx.stmtAlias||[]);if(!tw.length)return 0;const tc=tx.card?(canonicalCard(tx.card,{entity:tx.entity})||tx.card):null;const cur=tx.currency||'MXN';let k=0;
(S.statements||[]).forEach(s=>{if(s.entity&&s.entity!==tx.entity)return;const L=s.statement_txs||[];if(!L.length||L.some(x=>x.matched_id===tx.id||x.msi_of===tx.id))return;
if(tc&&s.bank){const sc=canonicalCard(s.bank,{entity:tx.entity})||s.bank;if(sc!==tc)return;}
const x=L.find(x=>{if(x.status!=='unrecognized'||(x.currency||s.currency||'MXN')!==cur)return false;const a=Math.abs(parseFloat(x.amount||0));if(Math.abs(a-per)>tol)return false;const d=pDate(x.date||'');if(isNaN(d)||d<d0-3*864e5||d>dEnd)return false;
const sw=_rcTok(x.merchant);return sw.some(w=>tw.some(t=>t.indexOf(w)>=0||w.indexOf(t)>=0));});
if(!x)return;x.status='matched';x.msi_of=tx.id;x.conf=100;delete x.cands;delete x.suggested_id;s.matched=L.filter(y=>y.status==='matched').length;s.unrecognized=L.filter(y=>y.status==='unrecognized').length;k++;});
if(k)console.log('[Recon] v6.6.2: '+tx.merchant+' — '+k+' mensualidad(es) MSI vinculada(s) en estados ya cargados');return k;}
function _rcPropagateAll(){return S.txs.filter(t=>parseInt(t.msi)>1&&t.statementRef&&(t.lifecycle==='reconciled'||t.lifecycle==='matched')).reduce((s,t)=>s+_rcMsiPropagate(t),0);}
"""
rep("function _rcToast(stx,txId){const tx=S.txs.find(x=>x.id===txId);if(!tx)return;const n=parseInt(tx.msi)||0;_vpToast('✅ Vinculado: '+(stx.merchant||'cargo')+' → '+(tx.merchant||'tu registro')+(stx.msi_of?' · parcialidad MSI':(n>1?' · '+n+' MSI':'')));}",
    PROP + "function _rcToast(stx,txId){const tx=S.txs.find(x=>x.id===txId);if(!tx)return;const n=parseInt(tx.msi)||0;let k=0;try{k=_rcMsiPropagate(tx);}catch(e){console.warn('[VoucherPro] MSI propagate',e);}if(k){persist();render();}"
    "_vpToast('✅ Vinculado: '+(stx.merchant||'cargo')+' → '+(tx.merchant||'tu registro')+(stx.msi_of?' · parcialidad MSI':(n>1?' · '+n+' MSI':''))+(k?(k===1?'. También se vinculó 1 mensualidad en otro estado de cuenta.':'. También se vincularon '+k+' mensualidades en otros estados de cuenta.'):''));}",
    label='propagacion MSI + aviso')

rep("try{persist();}catch(_pe){console.warn('[VoucherPro] persist de arranque fallo',_pe);}processRecurring();",
    "try{persist();}catch(_pe){console.warn('[VoucherPro] persist de arranque fallo',_pe);}processRecurring();setTimeout(()=>{try{if(typeof _rcPropagateAll==='function'&&_rcPropagateAll()){persist();render();}}catch(_e){console.warn('[VoucherPro] MSI propagate',_e);}},0);",
    label='arranque: propagar MSI a estados ya cargados')

m = re.search(r"APP_VERSION='v[\d.]+ · [^']+'", c)
c = c.replace(m.group(0), "APP_VERSION='v6.6.2 · 28 Nov 2026'", 1)
print('OK   [version] -> v6.6.2')
with open('index.html', 'w', encoding='utf-8') as f:
    f.write(c)
print(f'Escrito index.html: {orig_len:,} -> {len(c):,} bytes')
