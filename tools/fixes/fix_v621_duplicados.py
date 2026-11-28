#!/usr/bin/env python3
"""
fix_v621_duplicados.py - Duplicados: criterio estricto + revision caso por caso + gastos que se repiten

Problema (reportado por Francisco): "Buscar y limpiar duplicados" en Config marcaba como duplicados cargos legitimos
que se repiten (ej. VEA Ministries, donacion semanal del mismo monto) y los BORRABA en bloque con una sola confirmacion.
Causa: mismo comercio + monto +-5% + hasta 7 dias de diferencia (una semana exacta entraba).

Solucion:
1. Un solo criterio compartido (_dupPair) para Config y para el aviso del Historial:
   mismo perfil, tarjeta canonica, moneda, signo y monto EXACTO; comercio coincidente; maximo 2 dias de diferencia;
   excluye recurrentes, canceladas/ignoradas, y pares conciliados contra renglones DISTINTOS del estado de cuenta
   (evidencia de que son dos cargos reales).
2. "Gastos que se repiten" (S.dupRules, llave vp_ndr): comercio (+monto fijo o cualquier monto) que nunca se marca.
3. Config abre una pantalla de revision por grupo: "Es el mismo cargo" / "Son cargos distintos" /
   "Este gasto se repite". Nada se borra sin confirmar cada grupo. Lista editable de gastos que se repiten.
4. Aviso del Historial: "No es duplicado" descarta SOLO ese par (antes, comercio+monto ocultaba todos los futuros);
   nuevo boton "Se repite — no avisar".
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


DUP_FNS = r"""function _dupNorm(s){return String(s||'').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g,'').replace(/[^a-z0-9]/g,'');}
function _dupRuleHit(t){const m=_dupNorm(t.merchant);if(!m)return false;const amt=Math.abs(parseFloat(t.amount||0));return(S.dupRules||[]).some(r=>r&&r.m&&(m.indexOf(r.m)>=0||r.m.indexOf(m)>=0)&&(r.a===null||r.a===undefined||Math.abs(amt-r.a)<0.01));}
function _dupPairKey(a,b){return'p:'+[a.id,b.id].sort().join('|');}
function _dupLegacyKey(t){return(t.merchant||'').toLowerCase().replace(/[^a-z0-9]/g,'').slice(0,15)+'|'+parseFloat(t.amount||0).toFixed(2);}
function _dupPair(a,b){if(!a||!b||a.id===b.id||a.entity!==b.entity)return null;
if(a.isRecurring||b.isRecurring||a.isRecurringInstance||b.isRecurringInstance)return null;if(!inSpend(a)||!inSpend(b))return null;
if((a.currency||'MXN')!==(b.currency||'MXN'))return null;
const ca=a.card?(canonicalCard(a.card,{entity:a.entity})||a.card):'',cb=b.card?(canonicalCard(b.card,{entity:b.entity})||b.card):'';if(ca&&cb&&ca!==cb)return null;
const xa=txAmt(a),xb=txAmt(b);if(!xa||Math.abs(xa-xb)>=0.01)return null;
const days=Math.abs(pDate(a.date)-pDate(b.date))/864e5;if(!(days<=2))return null;
const na=_dupNorm(a.merchant),nb=_dupNorm(b.merchant);const ta=_rcTok(a.merchant),tb=_rcTok(b.merchant);
const mOk=(na&&nb&&(na===nb||na.indexOf(nb)>=0||nb.indexOf(na)>=0))||ta.some(w=>tb.some(t=>t.indexOf(w)>=0||w.indexOf(t)>=0));if(!mOk)return null;
if(a.statementRef&&b.statementRef&&a.statementRef.statementTxId!==b.statementRef.statementTxId)return null;
if(_dupRuleHit(a)||_dupRuleHit(b))return null;
const dm=S.dismissedDupes||[];if(dm.indexOf(_dupPairKey(a,b))>=0||dm.indexOf(_dupLegacyKey(a))>=0)return null;return Math.round(days);}
function _dupGroups(){const pairs=detectDupes(S.txs);const par={};const f=x=>{while(par[x]&&par[x]!==x)x=par[x];return x;};
pairs.forEach(p=>{const a=f(p.ids[0]),b=f(p.ids[1]);par[a]=par[a]||a;par[b]=par[b]||b;if(a!==b)par[b]=a;});
const G={};pairs.forEach(p=>{p.ids.forEach(id=>{const r=f(id);(G[r]=G[r]||{})[id]=1;});});
return Object.keys(G).map(r=>Object.keys(G[r]).map(id=>S.txs.find(t=>t.id===id)).filter(Boolean)).filter(g=>g.length>1);}
function _dupKeep(g){const rec=g.filter(t=>t.lifecycle==='reconciled'||t.lifecycle==='matched');const pool=rec.length?rec:g;return pool.slice().sort((a,b)=>String(a.createdAt||'').localeCompare(String(b.createdAt||'')))[0];}
function _dupSrc(t){if(t.gmailImport)return'Gmail';if(t.b64||t.scanRaw)return'Escaneo';if(t.isRecurringInstance)return'Recurrente';if(/estado de cuenta|MSI detectado/i.test(t.notes||''))return'Estado de cuenta';return'Manual';}
function _dupAddRule(t){const m=_dupNorm(t.merchant);if(!m){alert('Este registro no tiene comercio.');return false;}const amt=Math.abs(parseFloat(t.amount||0));
if(!confirm('¿"'+t.merchant+'" es un gasto que se repite (por ejemplo, una donación semanal)?\n\nNo volveré a marcarlo como duplicado.'))return false;
const any=confirm('¿Aplicar a CUALQUIER monto de "'+t.merchant+'"?\n\nAceptar = cualquier monto\nCancelar = solo '+fF(amt));
if(!S.dupRules)S.dupRules=[];S.dupRules.push({m:m,a:any?null:amt,label:t.merchant,at:new Date().toISOString()});persist();return true;}
function _dupRemove(ids){const set=new Set(ids);S.txs.forEach(t=>{if(set.has(t.id)&&t.statementRef){const s=S.statements.find(x=>x.id===t.statementRef.statementId);const stx=s&&(s.statement_txs||[]).find(x=>x.id===t.statementRef.statementTxId);if(stx&&stx.matched_id===t.id){stx.status='unrecognized';stx.matched_id=null;}}});S.txs=S.txs.filter(t=>!set.has(t.id));persist();}
function rDupReview(){const G=_dupGroups();const rules=S.dupRules||[];
let o='<button class="bbk" id="dupBack">← Configuración</button><h2 style="font-size:15px;font-weight:700;margin-bottom:6px">Revisar duplicados</h2>'
+'<p style="font-size:11px;color:var(--tx2);margin-bottom:12px">Solo se marca el mismo comercio, tarjeta y monto exacto registrado con máximo 2 días de diferencia (p.ej. un escaneo y el correo del mismo cargo). Tú decides cada caso.</p>';
if(!G.length)o+='<div class="card"><p style="font-size:13px">✅ Sin posibles duplicados.</p></div>';
G.forEach((g,gi)=>{const keep=_dupKeep(g);o+='<div class="card" style="border:1px solid rgba(245,158,11,.35)"><p style="font-weight:700;font-size:13px;margin-bottom:6px">'+esc(g[0].merchant)+' — '+fF(Math.abs(parseFloat(g[0].amount||0)))+' '+esc(g[0].currency||'MXN')+'</p>'
+g.map(t=>'<div style="display:flex;justify-content:space-between;gap:8px;font-size:11px;color:var(--tx2);padding:5px 0;border-top:1px solid var(--bd)"><span>'+esc(t.date)+(t.time?' '+esc(t.time):'')+' · '+esc(t.card||'')+' · '+_dupSrc(t)+'</span><span style="white-space:nowrap">'+(t.id===keep.id?'✅ se conserva':((t.lifecycle==='reconciled'||t.lifecycle==='matched')?'conciliado':'pendiente'))+'</span></div>').join('')
+'<div style="display:flex;flex-direction:column;gap:6px;margin-top:8px"><button class="btn br" style="margin:0;padding:9px;font-size:12px" data-dupdel="'+gi+'">🗑 Es el mismo cargo — quitar '+(g.length-1)+' repetido'+(g.length>2?'s':'')+'</button>'
+'<button class="btn bs" style="margin:0;padding:9px;font-size:12px" data-dupok="'+gi+'">✓ Son cargos distintos</button>'
+'<button class="btn bs" style="margin:0;padding:9px;font-size:12px" data-duprule2="'+gi+'">🔁 Este gasto se repite (ej. donación) — no volver a avisar</button></div></div>';});
o+='<div class="card"><p style="font-weight:700;font-size:13px;margin-bottom:4px">🔁 Gastos que se repiten</p><p style="font-size:11px;color:var(--tx3);margin-bottom:8px">Nunca se marcan como duplicados.</p>'
+(rules.length?rules.map((r,ri)=>'<div style="display:flex;justify-content:space-between;align-items:center;padding:6px 0;border-top:1px solid var(--bd)"><span style="font-size:12px">'+esc(r.label||r.m)+' · '+(r.a===null||r.a===undefined?'cualquier monto':fF(r.a))+'</span><button class="rib" data-dupruledel="'+ri+'" aria-label="Quitar">✕</button></div>').join(''):'<p style="font-size:11px;color:var(--tx3)">Ninguno todavía.</p>')+'</div>';
return o;}
function attachDupReview(){const G=_dupGroups();
document.getElementById('dupBack')?.addEventListener('click',()=>{S.screen='main';render();});
document.querySelectorAll('[data-dupdel]').forEach(b=>b.addEventListener('click',()=>{const g=G[parseInt(b.dataset.dupdel)];if(!g)return;const keep=_dupKeep(g);const rm=g.filter(t=>t.id!==keep.id);
if(!confirm('Se conserva el registro del '+keep.date+' ('+_dupSrc(keep)+') y se quita'+(rm.length>1?'n ':' ')+rm.length+'.\n\n¿Continuar?'))return;_dupRemove(rm.map(t=>t.id));render();}));
document.querySelectorAll('[data-dupok]').forEach(b=>b.addEventListener('click',()=>{const g=G[parseInt(b.dataset.dupok)];if(!g)return;if(!S.dismissedDupes)S.dismissedDupes=[];
for(let i=0;i<g.length;i++)for(let j=i+1;j<g.length;j++){const k=_dupPairKey(g[i],g[j]);if(S.dismissedDupes.indexOf(k)<0)S.dismissedDupes.push(k);}persist();render();}));
document.querySelectorAll('[data-duprule2]').forEach(b=>b.addEventListener('click',()=>{const g=G[parseInt(b.dataset.duprule2)];if(g&&_dupAddRule(g[0]))render();}));
document.querySelectorAll('[data-dupruledel]').forEach(b=>b.addEventListener('click',()=>{const i=parseInt(b.dataset.dupruledel);const r=(S.dupRules||[])[i];if(!r)return;
if(!confirm('¿Quitar "'+(r.label||r.m)+'" de los gastos que se repiten?'))return;S.dupRules.splice(i,1);persist();render();}));}
"""
rep("function rHistory(){", DUP_FNS + "function rHistory(){", label='criterio, revision y reglas de duplicados')

# detectDupes usa el criterio compartido
a = c.find("function detectDupes(txs){")
b = c.find("return dupes;}", a)
if a < 0 or b < 0:
    print('FAIL [detectDupes]'); sys.exit(1)
c = c[:a] + ("function detectDupes(txs){const dupes=[];const g={};"
             "txs.forEach(t=>{const k=(t.currency||'MXN')+'|'+Math.round(Math.abs(parseFloat(t.amount||0))*100);(g[k]=g[k]||[]).push(t);});"
             "Object.keys(g).forEach(k=>{const L=g[k];if(L.length<2)return;for(let i=0;i<L.length;i++)for(let j=i+1;j<L.length;j++){const d=_dupPair(L[i],L[j]);if(d===null)continue;const x=L[i],y=L[j];"
             "dupes.push({merchant:x.merchant,amount:parseFloat(x.amount||0),currency:x.currency,card:x.card,dates:[x.date,y.date],ids:[x.id,y.id],days:d,key:_dupPairKey(x,y)});}});"
             "return dupes;}") + c[b + len("return dupes;}"):]
print('OK   [detectDupes usa _dupPair]')

# aviso del Historial: descarte por par + boton "se repite"
rep("const _dupKey=function(d){return(d.merchant||'').toLowerCase().replace(/[^a-z0-9]/g,'').slice(0,15)+'|'+parseFloat(d.amount||0).toFixed(2);};",
    "const _dupKey=function(d){return d.key;};", label='historial: llave por par')
rep("data-deldupe=\"'+newer+'\">🗑 Eliminar el más nuevo</button>'+'</div></div>';",
    "data-deldupe=\"'+newer+'\">🗑 Eliminar el más nuevo</button>'+'</div>'"
    "+'<button class=\"btn bs\" style=\"width:100%;margin:6px 0 0;padding:7px;font-size:11px\" data-duprule=\"'+d.ids[0]+'\">🔁 Se repite (ej. donación) — no avisar</button></div>';",
    label='historial: boton se repite')
rep("document.querySelectorAll('[data-dismissdupe]').forEach(",
    "document.querySelectorAll('[data-duprule]').forEach(b=>b.addEventListener('click',()=>{const t=S.txs.find(x=>x.id===b.dataset.duprule);if(t&&_dupAddRule(t))render();}));"
    "document.querySelectorAll('[data-dismissdupe]').forEach(", label='historial: handler se repite')

# Config: el boton abre la revision (ya no borra en bloque)
a = c.find("document.getElementById('auditDupBtn')?.addEventListener('click',()=>{const _txs=S.txs;")
b = c.find("document.getElementById('auditInvBtn')", a)
if a < 0 or b < 0 or "Estrategia: conciliado > pendiente" not in c[a:b]:
    print('FAIL [auditDupBtn]'); sys.exit(1)
c = c[:a] + "document.getElementById('auditDupBtn')?.addEventListener('click',()=>{S.screen='dupReview';render();});" + c[b:]
print('OK   [Config: boton abre revision caso por caso]')
rep("Detecta cargos duplicados entre escaneos, Gmail e importaciones. Prioriza conciliados sobre pendientes como fuente de verdad.",
    "Revisa posibles cargos registrados dos veces (escaneo, Gmail, estado de cuenta). Tú decides cada caso y puedes marcar gastos que se repiten, como donaciones.",
    label='Config: texto')
rep("&#x1F50D; Buscar y limpiar duplicados</button>", "&#x1F50D; Revisar duplicados</button>", label='Config: boton')

# despacho de pantalla
rep("else if(S.tab==='settings')body=rSettings();", "else if(S.tab==='settings'&&S.screen==='dupReview')body=rDupReview();else if(S.tab==='settings')body=rSettings();", label='render pantalla revision')
rep("if(S.tab==='settings')attachSettings();", "if(S.tab==='settings'&&S.screen==='dupReview')attachDupReview();else if(S.tab==='settings')attachSettings();", label='attach pantalla revision')

# persistencia de reglas
rep("dismissedDupes:[],", "dismissedDupes:[],dupRules:[],", label='estado: dupRules')
rep("_save('vp_fl',JSON.stringify(S.frictionLog||[]));", "_save('vp_fl',JSON.stringify(S.frictionLog||[]));_save('vp_ndr',JSON.stringify(S.dupRules||[]));", label='persist: vp_ndr')
rep("try{const _fl0=localStorage.getItem('vp_fl');if(_fl0)S.frictionLog=JSON.parse(_fl0);}catch(e){}",
    "try{const _fl0=localStorage.getItem('vp_fl');if(_fl0)S.frictionLog=JSON.parse(_fl0);}catch(e){}try{const _ndr0=localStorage.getItem('vp_ndr');if(_ndr0)S.dupRules=JSON.parse(_ndr0)||[];}catch(e){}",
    label='carga: vp_ndr')

m = re.search(r"APP_VERSION='v[\d.]+ · [^']+'", c)
c = c.replace(m.group(0), "APP_VERSION='v6.2.1 · 28 Nov 2026'", 1)
print('OK   [version] -> v6.2.1')
with open('index.html', 'w', encoding='utf-8') as f:
    f.write(c)
print(f'Escrito index.html: {orig_len:,} -> {len(c):,} bytes')
