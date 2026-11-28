#!/usr/bin/env python3
"""
fix_v650_insights.py - Fase 5 / Pilar 3 del Brief 3: tarjeta "Insights del mes" (calculo local, sin IA)

1. 📈 Categoria que crecio >30% vs mes anterior (minimo $500 en el mes y +$300 de diferencia).
   En el mes en curso compara contra los MISMOS dias del mes anterior.
2. ⏳ MSI que terminan: compromisos y compras a MSI en su ultima mensualidad -> capacidad que se libera.
3. 💤 Suscripcion inactiva: recurrente sin cargo REAL (estado de cuenta, Gmail o escaneo) en 60+ dias,
   solo si esa tarjeta tiene un estado de cuenta reciente (evita falsos avisos por no subir el estado).
Maximo 3 hallazgos; cada uno se puede ocultar (vp_insd).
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


INS = r"""function _insList(dm,ent){const out=[];const now=new Date();const cs=_mcCats(ent);const cur=dm>=cm();const pmo=_mcShift(dm,-1);
const dayLim=cur?now.getDate():31;const isMX=t=>(t.currency||'MXN')==='MXN';const sum=a=>a.reduce((s,t)=>s+txAmt(t),0);
const A=_mcTxs(dm,ent).filter(t=>inSpend(t)&&isMX(t));const B=_mcTxs(pmo,ent).filter(t=>inSpend(t)&&isMX(t)&&(!cur||parseInt(String(t.date).slice(8,10))<=dayLim));
const grow=cs.map(x=>{const v=sum(A.filter(t=>t.category===x.id)),pv=sum(B.filter(t=>t.category===x.id));return{x:x,v:v,pv:pv};}).filter(o=>o.pv>0&&o.v>=500&&o.v-o.pv>=300&&(o.v-o.pv)/o.pv>0.3).sort((a,b)=>(b.v-b.pv)-(a.v-a.pv))[0];
if(grow)out.push({k:'cat|'+grow.x.id+'|'+dm,ic:'📈',t:esc(grow.x.n)+' subió '+Math.round((grow.v-grow.pv)/grow.pv*100)+'%',s:fS(grow.v)+' vs '+fS(grow.pv)+(cur?' en los mismos días del mes anterior':' el mes anterior')});
const p=dm.split('-');const ec=_mcCards(ent);const ends=[];
(S.msiCommitments||[]).filter(x=>!x.cardName||ec.indexOf(x.cardName)>=0).forEach(x=>{const s=pDate(x.startDate||'');const N=parseInt(x.installments)||0;if(isNaN(s)||!N)return;const el=(+p[0]-s.getFullYear())*12+(+p[1]-1-s.getMonth());if(el===N-1)ends.push({m:x.merchant,a:parseFloat(x.monthlyAmount)||0,id:'c'+x.id});});
S.txs.filter(t=>t.entity===ent&&inSpend(t)&&parseInt(t.msi)>1).forEach(t=>{const s=pDate(t.date);if(isNaN(s))return;const N=parseInt(t.msi);const el=(+p[0]-s.getFullYear())*12+(+p[1]-1-s.getMonth());
if(el===N-1&&!ends.some(e=>_dupNorm(e.m).indexOf(_dupNorm(t.merchant).slice(0,6))>=0))ends.push({m:t.merchant,a:Math.abs(parseFloat(t.amount||0))/N,id:'t'+t.id});});
if(ends.length){const tot=ends.reduce((s,e)=>s+e.a,0);out.push({k:'msi|'+ends.map(e=>e.id).join(',')+'|'+dm,ic:'⏳',t:(ends.length===1?'Termina tu MSI de '+esc(ends[0].m):'Terminan '+ends.length+' planes MSI'),s:'Liberas '+fS(tot)+'/mes a partir de '+_mcLabel(_mcShift(dm,1)).split(' ')[0]});}
const real=t=>!!(t.statementRef||t.gmailImport||t.b64||t.scanRaw||(t.isRecurring&&!t.isRecurringInstance));const today=new Date(now.getFullYear(),now.getMonth(),now.getDate());
S.txs.filter(t=>t.entity===ent&&t.isRecurring&&!t.isRecurringInstance&&inSpend(t)).some(tp=>{const k=_dupNorm(tp.merchant);if(!k)return false;
const ev=S.txs.filter(t=>t.entity===ent&&inSpend(t)&&_dupNorm(t.merchant)===k&&real(t)&&!(t.isRecurringInstance&&!t.statementRef&&!t.gmailImport)).map(t=>pDate(t.date)).filter(d=>!isNaN(d));
const last=ev.length?new Date(Math.max.apply(null,ev)):null;if(!last)return false;const days=Math.floor((today-last)/864e5);if(days<60)return false;
const cc=canonicalCard(tp.card,{entity:ent})||tp.card;const recent=S.statements.some(s=>s.entity===ent&&(canonicalCard(s.bank,{entity:ent})||s.bank)===cc&&s.cutDate&&(today-pDate(s.cutDate))/864e5<=45&&pDate(s.cutDate)>last);if(!recent)return false;
out.push({k:'rec|'+tp.id+'|'+dm,ic:'💤',t:esc(tp.merchant)+' sin cargo real desde hace '+Math.round(days/30)+' meses',s:'Tu estado de '+esc(cc)+' no lo trae. ¿La cancelaste?',btn:'<button class="btn bs" data-insopen="'+esc(tp.id)+'" style="margin:6px 0 0;width:auto;padding:6px 10px;font-size:11px">Ver suscripción</button>'});return true;});
let hid=[];try{hid=JSON.parse(localStorage.getItem('vp_insd')||'[]');}catch(e){}return out.filter(o=>hid.indexOf(o.k)<0).slice(0,3);}
function _insCard(dm,ent){let L=[];try{L=_insList(dm,ent);}catch(e){console.warn('[VoucherPro] insights',e);}
if(!L.length)return'';return'<div class="card" style="margin-bottom:12px"><p style="font-weight:700;font-size:13px;margin-bottom:4px">💡 Insights del mes</p>'
+L.map(o=>'<div style="display:flex;gap:10px;align-items:flex-start;padding:9px 0;border-top:1px solid var(--bd)"><span style="font-size:18px">'+o.ic+'</span><div style="flex:1;min-width:0"><p style="font-size:13px;font-weight:600">'+o.t+'</p><p style="font-size:11px;color:var(--tx2)">'+o.s+'</p>'+(o.btn||'')+'</div><button class="rib" data-inshide="'+esc(o.k)+'" aria-label="Ocultar" style="flex-shrink:0">Ocultar</button></div>').join('')+'</div>';}
function attachInsights(){document.querySelectorAll('[data-inshide]').forEach(b=>b.addEventListener('click',()=>{let hid=[];try{hid=JSON.parse(localStorage.getItem('vp_insd')||'[]');}catch(e){}hid.push(b.dataset.inshide);try{localStorage.setItem('vp_insd',JSON.stringify(hid.slice(-200)));}catch(e){}render();}));
document.querySelectorAll('[data-insopen]').forEach(b=>b.addEventListener('click',()=>{S.tab='history';S.screen='main';S.txDetail=b.dataset.insopen;render();}));}
"""
rep("function rDash(){", INS + "function rDash(){", label='funciones de insights')
rep("return dashNav+_mcBanner()+_auCard+_invPill+", "return dashNav+_mcBanner()+_auCard+_invPill+_insCard(dm,S.entity)+", label='Dashboard: tarjeta de insights')
rep("if(S.tab==='dashboard'&&S.screen==='main')attachMcBanner();", "if(S.tab==='dashboard'&&S.screen==='main'){attachMcBanner();attachInsights();}", label='attach insights')

m = re.search(r"APP_VERSION='v[\d.]+ · [^']+'", c)
c = c.replace(m.group(0), "APP_VERSION='v6.5 · 28 Nov 2026'", 1)
print('OK   [version] -> v6.5')
with open('index.html', 'w', encoding='utf-8') as f:
    f.write(c)
print(f'Escrito index.html: {orig_len:,} -> {len(c):,} bytes')
