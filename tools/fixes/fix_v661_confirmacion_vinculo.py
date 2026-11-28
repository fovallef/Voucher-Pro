#!/usr/bin/env python3
"""
fix_v661_confirmacion_vinculo.py - Aviso "✅ Vinculado" al conciliar un cargo con un registro (pedido de Francisco)

Aviso flotante (_vpToast, fuera del root para que el render no lo borre, se oculta a los 4 s o al tocarlo) despues de:
- "Vincular" en el buscador 🔗 (v6.6), "Sí" en "¿Es alguno de tus registros?" y "Sí" en la sugerencia "¿Es este?".
Texto: cargo del estado → registro, con "· N MSI" o "· parcialidad MSI" cuando aplica.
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


TOAST = r"""function _vpToast(msg){try{let el=document.getElementById('vpToast');if(!el){el=document.createElement('div');el.id='vpToast';el.setAttribute('role','status');el.setAttribute('aria-live','polite');
el.style.cssText='position:fixed;left:16px;right:16px;bottom:calc(96px + env(safe-area-inset-bottom));z-index:9999;background:#065f46;color:#ecfdf5;border:1px solid #10b981;border-radius:14px;padding:12px 14px;font-size:13px;font-weight:600;line-height:1.35;box-shadow:0 8px 24px rgba(0,0,0,.45);transition:opacity .25s,transform .25s;opacity:0;transform:translateY(10px)';
el.addEventListener('click',()=>{el.style.opacity='0';});document.body.appendChild(el);}el.textContent=msg;requestAnimationFrame(()=>{el.style.opacity='1';el.style.transform='translateY(0)';});clearTimeout(el._t);el._t=setTimeout(()=>{el.style.opacity='0';el.style.transform='translateY(10px)';},4000);}catch(e){}}
function _rcToast(stx,txId){const tx=S.txs.find(x=>x.id===txId);if(!tx)return;const n=parseInt(tx.msi)||0;_vpToast('✅ Vinculado: '+(stx.merchant||'cargo')+' → '+(tx.merchant||'tu registro')+(stx.msi_of?' · parcialidad MSI':(n>1?' · '+n+' MSI':'')));}
"""
rep("function rReconUnrecogCard(t,i){", TOAST + "function rReconUnrecogCard(t,i){", label='_vpToast / _rcToast')

rep("else ok=_rcConfirm(t,tx.id);if(!ok){persist();render();return;}_rcPick=null;_rcPickQ='';render();}));",
    "else ok=_rcConfirm(t,tx.id);if(!ok){persist();render();return;}_rcPick=null;_rcPickQ='';render();_rcToast(t,tx.id);}));",
    label='aviso: buscador 🔗')
rep("if(cd&&_rcPrep(t,cd.id,false)&&_rcConfirm(t,cd.id))render();",
    "if(cd&&_rcPrep(t,cd.id,false)&&_rcConfirm(t,cd.id)){render();_rcToast(t,cd.id);}",
    label='aviso: candidato Sí')
rep("t.matched_id=_r.tx.id;delete t.suggested_id;const _st=S.statements.find(s=>s.id===r._stmtId);if(_st){_st.matched=(_st.statement_txs||[]).filter(x=>x.status==='matched').length;_st.unrecognized=(_st.statement_txs||[]).filter(x=>x.status==='unrecognized').length;}persist();render();}));",
    "t.matched_id=_r.tx.id;delete t.suggested_id;const _st=S.statements.find(s=>s.id===r._stmtId);if(_st){_st.matched=(_st.statement_txs||[]).filter(x=>x.status==='matched').length;_st.unrecognized=(_st.statement_txs||[]).filter(x=>x.status==='unrecognized').length;}persist();render();_rcToast(t,_r.tx.id);}));",
    label='aviso: sugerencia ¿Es este?')

m = re.search(r"APP_VERSION='v[\d.]+ · [^']+'", c)
c = c.replace(m.group(0), "APP_VERSION='v6.6.1 · 28 Nov 2026'", 1)
print('OK   [version] -> v6.6.1')
with open('index.html', 'w', encoding='utf-8') as f:
    f.write(c)
print(f'Escrito index.html: {orig_len:,} -> {len(c):,} bytes')
