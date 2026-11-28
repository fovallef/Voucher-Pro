// v6.2.1: duplicados — donación semanal (VEA Ministries) no se marca; revisión caso por caso; gastos que se repiten. node tests/duplicados_v621.js
const { chromium } = require('playwright');
const T=(id,o)=>Object.assign({id,entity:'personal',currency:'MXN',time:'10:00',card:'BBVA',status:'pending',lifecycle:'captured',category:'otros_p'},o);
const txs=[
 T('vea1',{merchant:'VEA Ministries',amount:500,date:'2026-11-02',createdAt:'2026-11-02T18:00:00Z'}),
 T('vea2',{merchant:'VEA Ministries',amount:500,date:'2026-11-09',createdAt:'2026-11-09T18:00:00Z'}),
 T('vea3',{merchant:'VEA Ministries',amount:500,date:'2026-11-16',createdAt:'2026-11-16T18:00:00Z'}),
 T('vea4',{merchant:'VEA Ministries',amount:500,date:'2026-11-23',createdAt:'2026-11-23T18:00:00Z',b64:'AA',mime:'image/jpeg'}),
 T('vea4g',{merchant:'VEA Ministries A.C.',amount:500,date:'2026-11-23',createdAt:'2026-11-24T09:00:00Z',gmailImport:true}),
 T('sb1',{merchant:'Starbucks',amount:85,date:'2026-11-20',lifecycle:'reconciled',status:'reconciled',statementRef:{statementId:'S',statementTxId:'l1'},createdAt:'2026-11-20T10:00:00Z'}),
 T('sb2',{merchant:'Starbucks',amount:85,date:'2026-11-20',lifecycle:'reconciled',status:'reconciled',statementRef:{statementId:'S',statementTxId:'l2'},createdAt:'2026-11-20T15:00:00Z'}),
 T('ub1',{merchant:'Uber',amount:150,date:'2026-11-21',createdAt:'2026-11-21T10:00:00Z',b64:'AA'}),
 T('ub2',{merchant:'Uber Trip',amount:150,date:'2026-11-22',createdAt:'2026-11-22T10:00:00Z',gmailImport:true}),
 T('ox1',{merchant:'Oxxo',amount:50,date:'2026-11-22',createdAt:'2026-11-22T10:00:00Z'}),
 T('ox2',{merchant:'Oxxo',amount:52,date:'2026-11-22',createdAt:'2026-11-22T11:00:00Z'}),
 T('lv1',{merchant:'Liverpool',amount:1000,date:'2026-11-22',createdAt:'2026-11-22T10:00:00Z'}),
 T('lv2',{merchant:'Liverpool',amount:1000,date:'2026-11-22',card:'American Express',createdAt:'2026-11-22T11:00:00Z'}),
 T('cf1',{merchant:'Café Punta del Cielo',amount:60,date:'2026-11-25',createdAt:'2026-11-25T08:00:00Z'}),
 T('cf2',{merchant:'Café Punta del Cielo',amount:60,date:'2026-11-25',createdAt:'2026-11-25T16:00:00Z'}),
];
const stmts=[{id:'S',entity:'personal',bank:'BBVA',cutDate:'2026-11-25',statement_txs:[{id:'l1',merchant:'STARBUCKS',amount:85,date:'2026-11-20',status:'matched',matched_id:'sb1'},{id:'l2',merchant:'STARBUCKS',amount:85,date:'2026-11-20',status:'matched',matched_id:'sb2'}]}];
(async()=>{
 const file=process.argv[2]||'index.html';
 const br=await chromium.launch(); const p=await br.newPage(); const errs=[]; p.on('pageerror',e=>errs.push(e.message));
 let lastDialog=''; let answers=[]; p.on('dialog',d=>{lastDialog=d.message();const a=answers.length?answers.shift():false;a?d.accept():d.dismiss();});
 await p.route('**/chart.umd.min.js', r => r.fulfill({body:'window.Chart=function(){return{destroy(){},update(){}}};', contentType:'application/javascript'}));
 await p.goto('http://127.0.0.1:8765/'+file);
 await p.evaluate(x=>{localStorage.clear();localStorage.setItem('vp_k','k');localStorage.setItem('vp_t',JSON.stringify(x.txs));localStorage.setItem('vp_st',JSON.stringify(x.stmts));},{txs,stmts});
 await p.reload(); await p.waitForTimeout(800);
 await p.evaluate(()=>{S.tab='settings';S.screen='main';render();}); await p.waitForTimeout(300);
 answers=[false]; await p.click('#auditDupBtn'); await p.waitForTimeout(400);
 if (file!=='index.html') { console.log(file,'→ Config dialog:\n   '+lastDialog.replace(/\n/g,'\n   ')); await br.close(); return; }
 const groups=async()=>p.evaluate(()=>[...document.querySelectorAll('.card')].filter(c=>c.querySelector('[data-dupdel]')).map(c=>c.querySelector('p').innerText));
 console.log('1 review screen groups:',JSON.stringify(await groups()));
 const hist=await p.evaluate(()=>detectDupes(S.txs.filter(t=>t.entity==='personal')).map(d=>d.merchant+'('+d.ids.join('/')+')'));
 console.log('  history banner pairs:',JSON.stringify(hist));
 const clickGroup=async(word,attr)=>p.evaluate(([w,a])=>{const c=[...document.querySelectorAll('.card')].find(x=>x.innerText.includes(w)&&x.querySelector('['+a+']'));c.querySelector('['+a+']').click();},[word,attr]);
 answers=[true]; await clickGroup('VEA','data-dupdel'); await p.waitForTimeout(300);
 console.log('2 "Es el mismo cargo" VEA: removed vea4g?',await p.evaluate(()=>!S.txs.some(t=>t.id==='vea4g')),'| kept vea4 (escaneo):',await p.evaluate(()=>S.txs.some(t=>t.id==='vea4')),'| weekly VEA kept:',await p.evaluate(()=>S.txs.filter(t=>/VEA/.test(t.merchant)).length));
 await clickGroup('Uber','data-dupok'); await p.waitForTimeout(300);
 answers=[true,true]; await clickGroup('Café','data-duprule2'); await p.waitForTimeout(300);
 console.log('3 after "Son distintos" Uber + "Se repite" Café: groups',JSON.stringify(await groups()),'| rules',await p.evaluate(()=>JSON.stringify(S.dupRules.map(r=>[r.label,r.a]))));
 await p.reload(); await p.waitForTimeout(700);
 console.log('4 after restart: rules',await p.evaluate(()=>S.dupRules.length),'| pairs',await p.evaluate(()=>detectDupes(S.txs).length));
 await p.evaluate(()=>{S.tab='settings';S.screen='dupReview';render();}); await p.waitForTimeout(300);
 answers=[true]; await p.evaluate(()=>document.querySelector('[data-dupruledel]').click()); await p.waitForTimeout(300);
 console.log('5 rule removed → Café group back:',JSON.stringify(await groups()),'| audit:',await p.evaluate(()=>auditInvariants().length),'| errors:',errs.length?errs:'none');
 await br.close();
})();
