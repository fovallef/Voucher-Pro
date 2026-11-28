// v6.5.2: Conciliar muestra pendientes del más antiguo al más reciente e historial del más reciente al más antiguo. node tests/orden_estados_v652.js
const { chromium } = require('playwright');
const L=(u)=>Array.from({length:3},(_,i)=>({id:'x'+i,merchant:'M'+i,amount:10,date:'2026-01-01',status:i<u?'unrecognized':'matched'}));
const st=[
 {id:'a',entity:'personal',bank:'BBVA',cutDate:'2026-10-20',statement_txs:L(1),uploadedAt:'2026-11-01'},
 {id:'b',entity:'personal',bank:'American Express',cutDate:'2026-08-15',statement_txs:L(2),uploadedAt:'2026-11-03'},
 {id:'c',entity:'personal',bank:'American Express',cutDate:'2026-11-15',statement_txs:L(0),uploadedAt:'2026-11-20'},
 {id:'d',entity:'personal',bank:'Banamex',cutDate:'2026-09-28',statement_txs:L(3),uploadedAt:'2026-10-30'},
 {id:'e',entity:'personal',bank:'BBVA',cutDate:'2026-09-20',statement_txs:L(0),uploadedAt:'2026-11-05'},
 {id:'f',entity:'personal',bank:'American Express',cutDate:'2026-10-15',statement_txs:L(1),uploadedAt:'2026-10-16'}];
(async()=>{
 const br=await chromium.launch(); const p=await br.newPage(); const errs=[]; p.on('pageerror',e=>errs.push(e.message));
 await p.route('**/chart.umd.min.js', r => r.fulfill({body:'window.Chart=function(){return{destroy(){},update(){}}};', contentType:'application/javascript'}));
 await p.goto('http://127.0.0.1:8765/index.html');
 await p.evaluate(x=>{localStorage.clear();localStorage.setItem('vp_k','k');localStorage.setItem('vp_st',JSON.stringify(x));},st);
 await p.reload(); await p.waitForTimeout(800); await p.evaluate(()=>{S.tab='reconcile';S.screen='main';render();}); await p.waitForTimeout(300);
 const out=await p.evaluate(()=>{const t=document.getElementById('mainCnt').textContent;const pi=t.indexOf('Pendientes de conciliar'),hi=t.indexOf('Historial de Estados de Cuenta');
   const order=(from,to)=>{const seg=t.slice(from,to);return [...seg.matchAll(/Corte: (\d{4}-\d{2}-\d{2})/g)].map(m=>m[1]);};return{pend:order(pi,hi),hist:order(hi,t.length)};});
 console.log('pendientes:',out.pend.join(' → '));console.log('historial:',out.hist.join(' → '));console.log('errors:',errs.length?errs:'none'); await br.close();
})();
