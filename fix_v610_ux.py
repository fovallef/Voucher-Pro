#!/usr/bin/env python3
"""
fix_v610_ux.py - Fase 3 del PLAN_MEJORAS_v6.md (rendimiento y comodidad)

1. Graficas del Dashboard: se destruyen en cada render (antes quedaban dibujando en un canvas viejo -> en blanco
   al cambiar de mes/perfil, y se acumulaban instancias de Chart.js)
2. Buscador del Historial: el render conserva el campo de busqueda enfocado (actualiza todo lo demas alrededor),
   asi el teclado de iOS ya no se cierra en cada pausa
3. Scroll: cada pantalla recuerda su posicion de scroll entre renders
4. detectDupes: agrupado por tarjeta|moneda|monto|comercio (antes O(n²) en cada render del Historial); simetrico
   (ninguna plantilla recurrente cuenta) y seguro con comercio vacio
5. Safe-area de iOS: header bajo la Dynamic Island, barra inferior y boton flotante respetan el indicador de inicio
6. Borrar pide UNA sola confirmacion (antes dos); boton WhatsApp ya no abre tambien el detalle
7. Areas tactiles: chips, botones de perfil, flechas de mes y botones de fila con zona de toque ampliada
8. Contraste: textos grises a #8080a8 (>= 4.5:1, WCAG AA); etiquetas de la grafica de barras con color valido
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


# ---------------------------------------------------------------- 1. graficas
rep("S._ac=new AbortController();const sig=S._ac.signal;if(S.tab!=='dashboard'){Object.values(S.charts).forEach(c=>{try{c.destroy();}catch{}});S.charts={};}",
    "S._ac=new AbortController();const sig=S._ac.signal;Object.values(S.charts||{}).forEach(c=>{try{c.destroy();}catch{}});S.charts={};",
    label='graficas: destruir siempre')
rep("ticks:{color:'var(--tx2)',font:{size:10}}", "ticks:{color:'#a8a8c8',font:{size:10}}", label='grafica barras: color valido')

# ---------------------------------------------------------------- 2+3. render que conserva foco y scroll
RENDER_HELPERS = (
    "const _VP_KEEP_FOCUS=['histSearchIn'];"
    "function _vpKey(){return S.tab+'|'+S.screen+'|'+(S.txDetail?'d':'')+'|'+(S.gmailDetail!==null&&S.gmailDetail!==undefined?'g':'');}"
    "function _vpSetRoot(root,html){const mc=document.getElementById('mainCnt');if(!S._scroll)S._scroll={};if(mc&&S._lastKey)S._scroll[S._lastKey]=mc.scrollTop;"
    "const key=_vpKey();const a=document.activeElement;let kept=false;"
    "if(a&&a.id&&_VP_KEEP_FOCUS.indexOf(a.id)>=0&&root.contains(a)){try{kept=_vpMorph(root,html,a);}catch(_e){kept=false;}}"
    "if(!kept)root.innerHTML=html;const mc2=document.getElementById('mainCnt');if(mc2&&S._scroll[key])mc2.scrollTop=S._scroll[key];S._lastKey=key;}"
    # reemplaza todos los nodos alrededor del input enfocado, sin sacarlo del documento (iOS cerraria el teclado)
    "function _vpMorph(root,html,a){const tmp=document.createElement('div');tmp.innerHTML=html;const n=tmp.querySelector('#'+a.id);if(!n||n.tagName!==a.tagName)return false;"
    "const np=[],op=[];let x=n;while(x!==tmp){np.unshift(x);x=x.parentNode;}x=a;while(x!==root){op.unshift(x);x=x.parentNode;}"
    "if(np.length!==op.length)return false;for(let d=0;d<np.length;d++){if(np[d].tagName!==op[d].tagName)return false;}"
    # en cada nivel: quita los hermanos viejos y pone los nuevos alrededor del nodo del camino (el input nunca sale del documento)
    "let oP=root,nP=tmp;for(let d=0;d<np.length;d++){const oN=op[d],nN=np[d];Array.from(oP.childNodes).forEach(k=>{if(k!==oN)oP.removeChild(k);});"
    "let before=true;Array.from(nP.childNodes).forEach(k=>{if(k===nN){before=false;return;}if(before)oP.insertBefore(k,oN);else oP.appendChild(k);});"
    "if(d<np.length-1){Array.from(oN.attributes).forEach(at=>{if(!nN.hasAttribute(at.name))oN.removeAttribute(at.name);});Array.from(nN.attributes).forEach(at=>{if(oN.getAttribute(at.name)!==at.value)oN.setAttribute(at.name,at.value);});}"
    "oP=oN;nP=nN;}return true;}\n"
)
rep("function _doRender(){", RENDER_HELPERS + "function _doRender(){", label='helpers de render (foco + scroll)')
rep("root.innerHTML=`<div style=\"display:flex;flex-direction:column;height:100dvh\">",
    "_vpSetRoot(root,`<div style=\"display:flex;flex-direction:column;height:100dvh\">", label='render usa _vpSetRoot (inicio)')
rep("`;attachEvents();if(S.tab==='dashboard'&&S.screen==='main')setTimeout(initCharts,60);}",
    "`);attachEvents();if(S.tab==='dashboard'&&S.screen==='main')setTimeout(initCharts,60);}", label='render usa _vpSetRoot (fin)')
# el input conservado no debe acumular listeners en cada render
rep("document.getElementById('histSearchIn')?.addEventListener('input',e=>{",
    "const _hsi=document.getElementById('histSearchIn');if(_hsi&&!_hsi._vpBound){_hsi._vpBound=1;_hsi.addEventListener('input',e=>{",
    label='buscador: un solo listener')
m = re.search(r"_hsi\.addEventListener\('input',e=>\{if\(_hst\)clearTimeout\(_hst\);_hst=setTimeout\(\(\)=>\{S\.histSearch=e\.target\.value;render\(\);\},350\);\}\);", c)
if not m:
    print('FAIL [buscador cierre]: patron no encontrado'); sys.exit(1)
c = c.replace(m.group(0), m.group(0) + "}", 1)
print('OK   [buscador: cierre del guard]')

rep("el.style.transform='translateX(0)';});}},{passive:true});}",
    "el.style.transform='translateX(0)';});}},{passive:true,signal:getSig()});}", label='mainCnt: listener ligado al render')

# ---------------------------------------------------------------- 4. detectDupes agrupado
a = c.find("function detectDupes(txs){")
b = c.find("return dupes;}", a)
if a < 0 or b < 0:
    print('FAIL [detectDupes]'); sys.exit(1)
c = c[:a] + (
    "function detectDupes(txs){const dupes=[];const g={};"
    "txs.forEach(t=>{if(t.isRecurring||t.isRecurringInstance)return;const k=(t.card||'')+'|'+(t.currency||'')+'|'+Math.round(parseFloat(t.amount||0)*100)+'|'+String(t.merchant||'').toLowerCase();(g[k]=g[k]||[]).push(t);});"
    "Object.keys(g).forEach(k=>{const L=g[k];if(L.length<2)return;for(let i=0;i<L.length;i++)for(let j=i+1;j<L.length;j++){const a=L[i],b=L[j];"
    "const days=Math.abs(pDate(a.date)-pDate(b.date))/864e5;if(!(days<=7))continue;"
    "dupes.push({merchant:a.merchant,amount:parseFloat(a.amount||0),currency:a.currency,card:a.card,dates:[a.date,b.date],ids:[a.id,b.id],days:Math.round(days)});}});"
    "return dupes;}"
) + c[b + len("return dupes;}"):]
print('OK   [detectDupes agrupado]')

# ---------------------------------------------------------------- 6. borrar y WhatsApp
rep("function deleteTx(id){if(confirm('¿Eliminar esta transacción?')){", "function deleteTx(id,msg){if(confirm(msg||'¿Eliminar esta transacción?')){", label='deleteTx mensaje opcional')
rep("if(confirm('¿Eliminar este registro?'))deleteTx(b.dataset.swdel)", "deleteTx(b.dataset.swdel)", label='swipe: una confirmacion')
rep("if(confirm('¿Eliminar el registro duplicado?'))deleteTx(b.dataset.deldupe)", "deleteTx(b.dataset.deldupe,'¿Eliminar el registro duplicado?')", label='duplicado: una confirmacion')
rep("querySelectorAll('[data-wa]').forEach(b=>b.addEventListener('click',()=>openWA()));",
    "querySelectorAll('[data-wa]').forEach(b=>b.addEventListener('click',e=>{e.stopPropagation();openWA();}));", count=2, label='WhatsApp no abre el detalle')

# ---------------------------------------------------------------- 5+7+8. CSS
rep("--tx3:#6e6e94;", "--tx3:#8080a8;", label='contraste --tx3')
rep("color:#475569", "color:var(--tx3)", count=9, label='grises #475569 -> --tx3')
rep("color:#334155", "color:var(--tx3)", count=3, label='grises #334155 -> --tx3')
rep("</style>",
    ".hdr{padding-top:max(52px,calc(env(safe-area-inset-top) + 6px))}"
    ".bnav{padding-bottom:max(30px,env(safe-area-inset-bottom))}"
    ".fab{bottom:calc(68px + max(30px,env(safe-area-inset-bottom)))}"
    ".ebtn,.fp,.rib,.mnavbtn{position:relative}"
    ".ebtn::after,.fp::after,.rib::after,.mnavbtn::after{content:'';position:absolute;top:-8px;bottom:-8px;left:0;right:0}"
    "</style>", label='safe-area + areas tactiles')

# ---------------------------------------------------------------- version
m = re.search(r"APP_VERSION='v[\d.]+ · [^']+'", c)
c = c.replace(m.group(0), "APP_VERSION='v6.1 · 28 Nov 2026'", 1)
print('OK   [version] -> v6.1')

with open('index.html', 'w', encoding='utf-8') as f:
    f.write(c)
print(f'Escrito index.html: {orig_len:,} -> {len(c):,} bytes')
