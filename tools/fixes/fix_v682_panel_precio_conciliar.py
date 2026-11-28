#!/usr/bin/env python3
"""
fix_v682_panel_precio_conciliar.py - Conciliar: al vincular un cargo de suscripcion con monto distinto, panel en linea
para elegir DESDE QUE MES cambio el precio (retroactivo) o "fue solo este cargo" (pedido de Francisco).

Antes (v6.8/v6.8.1): dos dialogos Aceptar/Cancelar y el cambio aplicaba solo desde el mes del cargo.
Ahora: S._rcSubAsk abre _rcSubPanel en la tarjeta del cargo:
  ◉ Cambio el precio a $X desde [mes ▾]  (del mes del cargo hacia atras hasta el inicio de la suscripcion)
  ○ Fue solo este cargo
  [Vincular] [Cancelar]
"Vincular" fija window._rcPendPrice y llama _rcDoLink (flujo unico para "Sí" de candidatos y buscador 🔗);
_rcToast aplica _subApplyPrice desde el mes elegido (reglas retroactivas de v6.8) o ajusta solo el registro.
Tambien: limite de tamaño del gate 300KB -> 400KB (limite propio; iOS carga el archivo sin problema).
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


# _rcPrep: no borrar el pendiente si viene del panel; abrir panel en vez de dialogos
rep("window._rcPendPrice=null;const _tmR=", "if(!window._rcSubOk)window._rcPendPrice=null;const _tmR=", label='_rcPrep: conservar eleccion del panel')
a = c.find("if(msg&&!confirm(msg))return false;if(_tmR&&Math.abs(ta-sa)>tol){")
b = c.find("}if(N)tx.msi=N;", a)
if a < 0 or b < 0 or b - a > 1200:
    print('FAIL [_rcPrep: bloque de dialogos]: no encontrado. Aborto sin escribir.'); sys.exit(1)
c = c[:a] + ("if(_tmR&&Math.abs(ta-sa)>tol)msg='';if(msg&&!confirm(msg))return false;"
             "if(_tmR&&Math.abs(ta-sa)>tol&&!window._rcSubOk){S._rcSubAsk={sid:t.id,tx:tx.id,tm:_tmR.id};_rcPick=null;render();"
             "setTimeout(()=>{const el=document.getElementById('rcsaOk');if(el&&el.scrollIntoView)el.scrollIntoView({block:'center'});},120);return false;") + c[b:]
print('OK   [_rcPrep: panel en vez de dialogos] x1')

PANEL = r"""function _rcSubPanel(t){const a=S._rcSubAsk;const tx=S.txs.find(x=>x.id===a.tx);const tm=S.txs.find(x=>x.id===a.tm);if(!tx||!tm)return'';const sa=Math.abs(parseFloat(t.amount||0));
const fm=String(t.date||tx.date||cm()).slice(0,7);const tmM=String(tm.date||'').slice(0,7)||fm;let ms=[];for(let m=fm;m>=tmM&&ms.length<24;m=_mcShift(m,-1))ms.push(m);if(!ms.length)ms=[fm];
const lb='display:flex;gap:8px;align-items:flex-start;font-size:12px;line-height:1.35;cursor:pointer';
return'<div style="background:rgba(99,102,241,.1);border:1px solid rgba(99,102,241,.55);border-radius:12px;padding:12px;margin:8px 0">'
+'<p style="font-size:13px;font-weight:700;margin-bottom:2px">🔁 '+esc(tm.merchant)+': '+fS(_subPrice(tm,fm))+' registrado · '+fS(sa)+' en el estado</p><p style="font-size:11px;color:var(--tx2);margin-bottom:10px">¿Qué pasó con el monto?</p>'
+'<label style="'+lb+';margin-bottom:6px"><input type="radio" name="rcsa" value="price" checked style="margin-top:2px;width:18px;height:18px;flex-shrink:0"><span>Cambió el precio de la suscripción a <b>'+fS(sa)+'</b> desde:</span></label>'
+'<select class="inp" id="rcsaFrom" style="margin:0 0 10px 26px;width:calc(100% - 26px)">'+ms.map(m=>'<option value="'+m+'"'+(m===fm?' selected':'')+'>'+_mcCap(_mcLabel(m))+(m===fm?' (este cargo)':'')+'</option>').join('')+'</select>'
+'<label style="'+lb+';margin-bottom:8px"><input type="radio" name="rcsa" value="only" style="margin-top:2px;width:18px;height:18px;flex-shrink:0"><span>Fue solo este cargo: el registro toma '+fS(sa)+' y la suscripción no cambia</span></label>'
+'<p style="font-size:10px;color:var(--tx3);margin-bottom:10px;line-height:1.4">Si eliges un mes anterior, los cargos de ese mes en adelante se actualizan (los ya conciliados toman el monto de su estado de cuenta).</p>'
+'<div style="display:flex;gap:8px"><button class="btn be" id="rcsaOk" style="margin:0;flex:1;padding:9px;font-size:12px">Vincular</button><button class="btn bs" id="rcsaNo" style="margin:0;flex:1;padding:9px;font-size:12px">Cancelar</button></div></div>';}
"""
rep("function rReconUnrecogCard(t,i){", PANEL + "function rReconUnrecogCard(t,i){", label='_rcSubPanel')
rep("(_rcPick===t.id?_rcPickPanel(t,S.reconRes):'')+'<p style=\"font-size:11px;color:var(--tx2);margin-bottom:8px\">&#xBF;Qu&#xE9; es este cargo?</p>'",
    "(S._rcSubAsk&&S._rcSubAsk.sid===t.id?_rcSubPanel(t):(_rcPick===t.id?_rcPickPanel(t,S.reconRes):''))+'<p style=\"font-size:11px;color:var(--tx2);margin-bottom:8px\">&#xBF;Qu&#xE9; es este cargo?</p>'",
    label='no reconocido: panel')
rep("+(t.auto&&t.id?(_rcPick===t.id?_rcPickPanel(t,S.reconRes):",
    "+(t.auto&&t.id?(S._rcSubAsk&&S._rcSubAsk.sid===t.id?_rcSubPanel(t):_rcPick===t.id?_rcPickPanel(t,S.reconRes):",
    label='alta automatica: panel')

# flujo unico de vinculacion
rep("document.querySelectorAll('[data-rclink]').forEach(b=>b.addEventListener('click',()=>{const pr=String(b.dataset.rclink).split('|');const t=(r.statement_txs||[]).find(x=>x.id===pr[0]);const tx=S.txs.find(x=>x.id===pr[1]);if(!t||!tx)return;\nif(!_rcPrep(t,tx.id,true))return;",
    "const _rcDoLink=(sid,tid,ask)=>{const t=(r.statement_txs||[]).find(x=>x.id===sid);const tx=S.txs.find(x=>x.id===tid);if(!t||!tx)return;\nif(!_rcPrep(t,tx.id,ask))return;",
    label='_rcDoLink: inicio')
rep("else ok=_rcConfirm(t,tx.id);if(!ok){persist();render();return;}_rcPick=null;_rcPickQ='';render();_rcToast(t,tx.id);}));",
    "else ok=_rcConfirm(t,tx.id);if(!ok){persist();render();return;}_rcPick=null;_rcPickQ='';render();_rcToast(t,tx.id);};"
    "document.querySelectorAll('[data-rclink]').forEach(b=>b.addEventListener('click',()=>{const pr=String(b.dataset.rclink).split('|');_rcDoLink(pr[0],pr[1],true);}));"
    "document.getElementById('rcsaOk')?.addEventListener('click',()=>{const a=S._rcSubAsk;if(!a)return;const t=(r.statement_txs||[]).find(x=>x.id===a.sid);if(!t)return;const sa=Math.round(Math.abs(parseFloat(t.amount||0))*100)/100;"
    "const ch=document.querySelector('input[name=\"rcsa\"]:checked');const only=!!(ch&&ch.value==='only');const fr=(document.getElementById('rcsaFrom')||{}).value||String(t.date||'').slice(0,7);"
    "window._rcPendPrice=only?{id:a.tm,amt:sa,from:fr,only:a.tx}:{id:a.tm,amt:sa,from:fr};S._rcSubAsk=null;window._rcSubOk=true;try{_rcDoLink(a.sid,a.tx,false);}finally{window._rcSubOk=false;}});"
    "document.getElementById('rcsaNo')?.addEventListener('click',()=>{S._rcSubAsk=null;window._rcPendPrice=null;render();});",
    label='_rcDoLink: fin + handlers del panel')
rep("if(cd&&_rcPrep(t,cd.id,false)&&_rcConfirm(t,cd.id)){render();_rcToast(t,cd.id);}", "if(cd)_rcDoLink(t.id,cd.id,false);", label='candidato Sí -> flujo unico')
rep("function setTab(t){S.tab=t;S.screen='main';S._fromClose=false;S._fromSubs=false;S._subPriceOpen=null;",
    "function setTab(t){S.tab=t;S.screen='main';S._fromClose=false;S._fromSubs=false;S._subPriceOpen=null;S._rcSubAsk=null;", label='setTab cierra panel')
rep("document.getElementById('reconBack')?.addEventListener('click',()=>{", "document.getElementById('reconBack')?.addEventListener('click',()=>{S._rcSubAsk=null;", label='volver cierra panel')

m = re.search(r"APP_VERSION='v[\d.]+ · [^']+'", c)
c = c.replace(m.group(0), "APP_VERSION='v6.8.2 · 28 Nov 2026'", 1)
print('OK   [version] -> v6.8.2')
with open('index.html', 'w', encoding='utf-8') as f:
    f.write(c)
print(f'Escrito index.html: {orig_len:,} -> {len(c):,} bytes')

# gate: limite propio 300KB -> 400KB
with open('validate_deploy.py', 'r', encoding='utf-8') as f:
    v = f.read()
if 'if size_kb > 300:' in v:
    v = v.replace('if size_kb > 300:', 'if size_kb > 400:', 1)
    with open('validate_deploy.py', 'w', encoding='utf-8') as f:
        f.write(v)
    print('OK   [validate_deploy] limite 300KB -> 400KB')
