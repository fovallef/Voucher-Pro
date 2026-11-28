// v6.0.1: ambos botones Cancelar de Revisar extracción descartan el borrador. node tests/cancelar_review_v601.js
const { chromium } = require('playwright');
(async()=>{
 const br=await chromium.launch(); const p=await br.newPage(); const errs=[]; p.on('pageerror',e=>errs.push(e.message));
 await p.route('**/chart.umd.min.js', r => r.fulfill({body:'window.Chart=function(){return{destroy(){},update(){}}};', contentType:'application/javascript'}));
 await p.goto('http://127.0.0.1:8765/index.html'); await p.evaluate(()=>{localStorage.clear();localStorage.setItem('vp_k','k');}); await p.reload(); await p.waitForTimeout(700);
 for (const [label,sel] of [['✖ Cancelar (abajo)','#cancelBtn2'],['← Cancelar (arriba)','#cancelBtn']]) {
  await p.evaluate(()=>{S.tab='scan';S.cur={id:'c1',entity:'personal',merchant:'X',amount:10,currency:'MXN',date:'2026-11-20',time:'10:00',card:'BBVA',category:'otros_p',status:'pending',lifecycle:'captured',cfdi:null};S.screen='review';render();}); await p.waitForTimeout(300);
  const before=await p.evaluate(()=>S.txs.length);
  await p.click(sel); await p.waitForTimeout(300);
  const st=await p.evaluate(()=>({screen:S.screen,cur:S.cur,txs:S.txs.length}));
  console.log(label.padEnd(22),'→ screen:',st.screen,'| borrador descartado:',st.cur===null,'| no se guardó nada:',st.txs===before);
 }
 console.log('version:',await p.evaluate(()=>APP_VERSION),'| errors:',errs.length?errs:'none'); await br.close();
})();
