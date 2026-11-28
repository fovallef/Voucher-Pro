// v6.5.1: estado de cuenta subido dos veces con tarjeta/corte mal leídos, estado siguiente real y "Es nuevo". node tests/estado_repetido_v651.js
const { chromium } = require('playwright');
const FLAGS=require(__dirname+'/flags_migraciones.json');
const L=(m,a,d,o)=>Object.assign({merchant:m,amount:a,date:d,status:'unrecognized',matched_id:null},o||{});
const OCT=[L('UBER TRIP',150,'2026-10-14'),L('NETFLIX.COM',299,'2026-10-05'),L('STARBUCKS',85,'2026-10-07'),L('LIVERPOOL',2500,'2026-10-09'),L('OXXO',55,'2026-10-10'),L('COSTCO',1800,'2026-10-12')];
const NOV=[L('UBER TRIP',150,'2026-10-16'),L('NETFLIX.COM',299,'2026-11-05'),L('SANBORNS',430,'2026-11-01'),L('OXXO',55,'2026-10-12')];
let resp=null;
(async()=>{
 const br=await chromium.launch(); const p=await br.newPage(); const errs=[]; p.on('pageerror',e=>errs.push(e.message)); p.on('dialog',d=>d.accept());
 await p.route('**/chart.umd.min.js', r => r.fulfill({body:'window.Chart=function(){return{destroy(){},update(){}}};', contentType:'application/javascript'}));
 await p.route('https://api.anthropic.com/**', r => r.fulfill({status:200,headers:{'access-control-allow-origin':'*'},contentType:'application/json',body:JSON.stringify({content:[{type:'text',text:JSON.stringify(resp)}],stop_reason:'end_turn',usage:{}})}));
 await p.goto('http://127.0.0.1:8765/index.html');
 await p.evaluate(x=>{localStorage.clear();x.FLAGS.forEach(k=>localStorage.setItem(k,'1'));localStorage.setItem('vp_k','k');localStorage.setItem('vp_pcd',JSON.stringify([{name:'American Express',cutDay:15},{name:'BBVA',cutDay:null}]));},{FLAGS});
 await p.reload(); await p.waitForTimeout(800);
 const up=async(card,cut,lines)=>{resp={card_name:card,cut_date:cut,currency:'MXN',total_balance:1,summary:'',statement_txs:JSON.parse(JSON.stringify(lines)),msi_charges:[]};await p.evaluate(async()=>{await doPDF({target:{files:[new File(['%PDF'],'x.pdf',{type:'application/pdf'})],value:''}});});await p.waitForTimeout(200);};
 const st=()=>p.evaluate(()=>({txs:S.txs.length,stmts:S.statements.length,lines:S.reconRes?S.reconRes.statement_txs.map(x=>x.merchant+':'+x.status+(x.dupOf?'(dup)':'')+(x.auto?'(alta)':'')).join(' | '):'—',audit:auditInvariants().length}));
 await up('American Express','2026-10-15',OCT); console.log('1 Oct upload:',JSON.stringify(await st()));
 await up('AMEX PLATINO 1001','2026-10-20',OCT); const a=await st(); console.log('A same PDF misread (card+cut):',JSON.stringify(a));
 await p.evaluate(()=>{S.tab='reconcile';S.screen='reconResult';render();}); await p.waitForTimeout(300);
 console.log('  banner:',await p.evaluate(()=>{const c=[...document.querySelectorAll('.card')].find(x=>x.innerText.includes('ya lo habías subido'));return c?c.innerText.split('\n').slice(0,2).join(' | '):'none';}));
 await p.click('#dupStmtDel'); await p.waitForTimeout(300); console.log('  after "Quitar esta subida duplicada":',JSON.stringify(await st()));
 await up('American Express','2026-11-15',NOV); console.log('B real Nov statement:',JSON.stringify(await st()));
 await p.evaluate(()=>{S.tab='reconcile';S.screen='reconResult';render();}); await p.waitForTimeout(300);
 const sec=await p.evaluate(()=>{const c=[...document.querySelectorAll('.card')].find(x=>x.innerText.includes('ya registrado'));return c?c.innerText.split('\n')[0]:'none';});
 console.log('  section:',sec);
 if(await p.$('[data-dupnew]')){await p.click('[data-dupnew]');await p.waitForTimeout(300);console.log('C "Es nuevo":',JSON.stringify(await st()));}
 console.log('errors:',errs.length?errs:'none'); await br.close();
})();
