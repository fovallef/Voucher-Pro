const { chromium } = require('playwright');
const FLAGS=require('./flags_migraciones.json');
(async()=>{
 for (const file of [process.argv[2]||'index.html']) {
 const br=await chromium.launch(); const p=await br.newPage(); const errs=[]; p.on('pageerror',e=>errs.push(e.message));
 await p.route('**/chart.umd.min.js', r => r.fulfill({body:'window.Chart=function(){return{destroy(){},update(){}}};', contentType:'application/javascript'}));
 await p.goto('http://127.0.0.1:8765/'+file);
 const big='x'.repeat(200000);
 await p.evaluate(({FLAGS,big})=>{localStorage.clear();FLAGS.forEach(k=>localStorage.setItem(k,'1'));localStorage.setItem('vp_schema_version','3');
  localStorage.setItem('vp_k','k');
  const txs=[{id:'a',entity:'personal',merchant:'Oxxo',amount:50,currency:'MXN',date:'2026-11-20',time:'10:00',card:'BBVA',status:'reconciled',lifecycle:'reconciled',statementRef:{statementId:'S1',statementTxId:'x1'},category:'otros_p'},
   {id:'b',entity:'personal',merchant:'Uber',amount:90,currency:'MXN',date:'2026-11-21',time:'10:00',card:'BBVA',status:'pending',lifecycle:'captured',category:'otros_p'}];
  localStorage.setItem('vp_t',JSON.stringify(txs));
  localStorage.setItem('vp_st',JSON.stringify([{id:'S1',entity:'personal',bank:'BBVA',cutDate:'2026-11-25',totalCharges:1,statement_txs:[{id:'x1',merchant:'OXXO',amount:50,date:'2026-11-20',status:'matched',matched_id:'a'}],uploadedAt:'2026-11-26'},
    {id:'N1',entity:'personal',bank:'Santander',totalCharges:3,statement_txs:[],uploadedAt:'2026-10-01'},{id:'N2',entity:'personal',bank:'Santander',totalCharges:2,statement_txs:[],uploadedAt:'2026-09-01'}]));
  localStorage.setItem('vp_bg',JSON.stringify({restaurantes:4000}));localStorage.setItem('vp_msic',JSON.stringify([{id:'m',merchant:'BB',installments:6}]));
  ['vp_t_backup_v1','vp_t_backup_v2','vp_t_backup_v3','vp_st_backup_v1','vp_st_backup_v2','vp_st_backup_v3'].forEach(k=>localStorage.setItem(k,big));localStorage.setItem('vp_b1bis_pre_repair_sv','3');},{FLAGS,big});
 const t0=Date.now(); await p.reload(); await p.waitForTimeout(900);
 const st=await p.evaluate(()=>({backups:Object.keys(localStorage).filter(k=>k.includes('_backup_')||k==='vp_b1bis_pre_repair_sv').length,flagsKept:Object.keys(localStorage).filter(k=>k.startsWith('vp_v5')).length,
   txs:S.txs.map(t=>t.id+':'+t.lifecycle).join(','),stmts:S.statements.map(s=>s.id).join(','),bg:JSON.stringify(S.budgets),msic:S.msiCommitments.length,audit:auditInvariants().length,
   ver:APP_VERSION,log:(window.__vpLog||[]).map(x=>x.msg).filter(m=>/v6.2|limpieza/.test(m))}));
 console.log(file,'→',JSON.stringify(st));
 // second start: cleanup must not repeat, data stable
 await p.reload(); await p.waitForTimeout(700);
 console.log('  2nd start: txs',await p.evaluate(()=>S.txs.length),'stmts',await p.evaluate(()=>S.statements.length),'| errors:',errs.length?errs:'none');
 await br.close(); }
})();
