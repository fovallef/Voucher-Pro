// Comparación de cifras del Dashboard: copia una versión anterior como _v595.html, sirve con python3 -m http.server 8765 --bind 127.0.0.1 y corre node tests/cifras_v596.js
const { chromium } = require('playwright');
const now=new Date(); const ym=(o)=>{const d=new Date(now.getFullYear(),now.getMonth()+o,1);return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0');};
const T=(id,o)=>Object.assign({id,entity:'personal',currency:'MXN',time:'12:00',card:'BBVA',status:'pending',lifecycle:'captured',createdAt:now.toISOString()},o);
const txs=[T('rest',{merchant:'Restaurante',category:'restaurantes',amount:3000,date:ym(0)+'-03'}),
 T('super',{merchant:'Superama',category:'supermercado',amount:2000,date:ym(0)+'-04'}),
 T('refund',{merchant:'Liverpool devolución',category:'ropa',amount:1000,isRefund:true,date:ym(0)+'-05'}),
 T('laptop',{merchant:'Laptop',category:'educacion',amount:24000,msi:12,date:ym(0)+'-02'}),
 T('canc',{merchant:'Compra cancelada',category:'ropa',amount:500,lifecycle:'cancelled',status:'cancelled',date:ym(0)+'-06'}),
 T('usd',{merchant:'AWS',category:'servicios',amount:100,currency:'USD',date:ym(0)+'-07'}),
 T('nflx',{merchant:'Netflix',category:'suscripciones',amount:299,isRecurring:true,recurringPeriod:'monthly',date:ym(-6)+'-05'}),
 T('spot',{merchant:'Spotify',category:'suscripciones',amount:149,isRecurring:false,lifecycle:'cancelled',cancelReason:'userCancelledRecurring',cancelledAt:now.toISOString(),status:'pending',date:ym(0)+'-01'})];
for(let k=-5;k<=0;k++) txs.push(T('nf'+k,{merchant:'Netflix',category:'suscripciones',amount:299,isRecurring:true,isRecurringInstance:true,recurringPeriod:'monthly',date:ym(k)+'-05'}));
(async()=>{
 for (const file of ['_v595.html','index.html']) {
  const b=await chromium.launch(); const p=await b.newPage({viewport:{width:430,height:2400}}); const errs=[]; p.on('pageerror',e=>errs.push(e.message));
  await p.route('**/chart.umd.min.js', r => r.fulfill({body:'window.Chart=function(){return{destroy(){},update(){}}};', contentType:'application/javascript'}));
  await p.goto('http://127.0.0.1:8765/'+file);
  await p.evaluate(x=>{localStorage.clear();localStorage.setItem('vp_k','k');localStorage.setItem('vp_t',JSON.stringify(x.txs));localStorage.setItem('vp_pcd',JSON.stringify([{name:'BBVA',cutDay:31},{name:'American Express',cutDay:null}]));
   ['vp_v566_msi_propagation','vp_v571_msi_autocreate'].forEach(k=>localStorage.setItem(k,'1'));},{txs});
  await p.reload(); await p.waitForTimeout(1200);
  await p.evaluate(()=>{S.tab='dashboard';S.dashMonth='';render();}); await p.waitForTimeout(400);
  const dash=await p.evaluate(()=>document.getElementById('mainCnt')?.innerText||document.body.innerText);
  await p.evaluate(()=>{const d=new Date();d.setDate(1);d.setMonth(d.getMonth()-1);S.dashMonth=d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0');render();}); await p.waitForTimeout(300);
  const past=await p.evaluate(()=>document.body.innerText);
  await p.evaluate(()=>{S.dashMonth='';S.tab='reconcile';render();}); await p.waitForTimeout(300);
  const rec=await p.evaluate(()=>document.body.innerText);
  const spot=await p.evaluate(()=>{const t=S.txs.find(x=>x.id==='spot');return t.lifecycle+'/'+t.status;});
  const grab=(txt,re)=>{const m=txt.match(re);return m?m[0].replace(/\s+/g,' '):'—';};
  console.log('\n=== '+file);
  console.log(' Lines:', dash.split('\n').filter(l=>/\$|MXN|USD|royec|ecurrent/i.test(l)).slice(0,14).join(' | '));
  console.log(' Past month shows projection?', /royecc/i.test(past));
  console.log(' Forecast BBVA:', grab(rec,/BBVA[\s\S]{0,120}/));
  console.log(' Spotify lifecycle/status:', spot, '| errors:', errs.length?errs:'none');
  await b.close();
 }
})();
