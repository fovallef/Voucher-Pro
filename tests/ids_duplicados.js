// Auditoría: detecta IDs HTML duplicados en cada pantalla (getElementById solo engancha el primero). node tests/ids_duplicados.js
const { chromium } = require('playwright');
(async()=>{
 const br=await chromium.launch(); const p=await br.newPage();
 await p.route('**/chart.umd.min.js', r => r.fulfill({body:'window.Chart=function(){return{destroy(){},update(){}}};', contentType:'application/javascript'}));
 await p.goto('http://127.0.0.1:8765/index.html');
 await p.evaluate(()=>{localStorage.clear();localStorage.setItem('vp_k','k');localStorage.setItem('vp_t',JSON.stringify([{id:'t1',entity:'personal',merchant:'Oxxo',amount:50,currency:'MXN',date:'2026-11-20',time:'10:00',card:'BBVA',status:'pending',lifecycle:'captured',category:'otros_p'}]));});
 await p.reload(); await p.waitForTimeout(700);
 const screens={dashboard:"S.tab='dashboard';S.screen='main'",scan:"S.tab='scan';S.screen='main'",manual:"S.tab='manual';S.screen='main'",gmail:"S.tab='gmail';S.screen='main'",history:"S.tab='history';S.screen='main'",reconcile:"S.tab='reconcile';S.screen='main'",settings:"S.tab='settings';S.screen='main'",
  review:"S.tab='scan';S.cur={id:'c1',entity:'personal',merchant:'X',amount:10,currency:'MXN',date:'2026-11-20',time:'10:00',card:'BBVA',category:'otros_p',status:'pending',lifecycle:'captured',cfdi:null};S.screen='review'",
  txDetail:"S.screen='main';S.tab='history';S.txDetail='t1'",editModal:"S.txDetail=null;S.editModal='t1'"};
 for(const [k,js] of Object.entries(screens)){
  await p.evaluate(js+';render();'); await p.waitForTimeout(250);
  const d=await p.evaluate(()=>{const c={};document.querySelectorAll('[id]').forEach(e=>{c[e.id]=(c[e.id]||0)+1;});return Object.entries(c).filter(([,n])=>n>1);});
  console.log(k.padEnd(10), d.length?JSON.stringify(d):'ok');
 }
 await br.close();
})();
