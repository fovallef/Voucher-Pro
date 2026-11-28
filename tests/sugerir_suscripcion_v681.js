// v6.8.1: Conciliar sugiere la suscripción del mismo nombre aunque cambie el monto (subida y estados ya cargados). node tests/sugerir_suscripcion_v681.js
const { chromium } = require('playwright');
const FLAGS=require(__dirname+'/flags_migraciones.json');
const T=(id,m,a,d,x)=>Object.assign({id:id,entity:'personal',merchant:m,amount:a,currency:'MXN',date:d,time:'12:00',card:'American Express',status:'pending',lifecycle:'captured',category:'suscripciones',createdAt:d},x||{});
const txs=[T('nf','Netflix',249,'2026-09-05',{isRecurring:true,lifecycle:'reconciled',status:'reconciled',statementRef:{statementId:'S9',statementTxId:'z'}}),T('nf12','Netflix',249,'2026-12-05',{isRecurringInstance:true,isRecurring:true,recurringParentId:'nf'}),
 T('sp','Spotify',149,'2026-09-10',{isRecurring:true}),T('sp11','Spotify',149,'2026-11-10',{isRecurringInstance:true,isRecurring:true,recurringParentId:'sp'}),T('sp12','Spotify',149,'2026-12-10',{isRecurringInstance:true,isRecurring:true,recurringParentId:'sp'}),
 T('ic','iCloud',49,'2026-09-02',{isRecurring:true,card:'BBVA'}),T('ic12','iCloud',49,'2026-12-02',{isRecurringInstance:true,isRecurring:true,recurringParentId:'ic',card:'BBVA'})];
const S9={id:'S9',entity:'personal',bank:'American Express',cutDate:'2026-09-15',statement_txs:[{id:'z',merchant:'NETFLIX.COM',amount:249,date:'2026-09-05',status:'matched',matched_id:'nf'}]};
const S11={id:'S11',entity:'personal',bank:'American Express',cutDate:'2026-11-15',statement_txs:[{id:'k',merchant:'SPOTIFY P1234',amount:199,date:'2026-11-11',status:'unrecognized',matched_id:null}]};
let resp={card_name:'American Express',cut_date:'2026-12-15',currency:'MXN',summary:'Amex dic',msi_charges:[],statement_txs:[
 {merchant:'NETFLIX.COM',amount:279,date:'2026-12-05',status:'unrecognized',matched_id:null},
 {merchant:'SPOTIFY',amount:249,date:'2026-12-10',status:'unrecognized',matched_id:null},
 {merchant:'ICLOUD APPLE',amount:99,date:'2026-12-02',status:'unrecognized',matched_id:null}]};
(async()=>{
 const br=await chromium.launch(); const p=await br.newPage({viewport:{width:430,height:932}}); const errs=[]; const dlg=[]; let answer={};
 p.on('pageerror',e=>errs.push(e.message)); p.on('dialog',d=>{const m=d.message();dlg.push(m.split('\n')[0]);const k=Object.keys(answer).find(x=>m.includes(x));if(k&&answer[k]===false)d.dismiss();else d.accept();});
 await p.clock.install({time:new Date('2026-12-16T10:00:00')});
 await p.route('**/chart.umd.min.js', r => r.fulfill({body:'window.Chart=function(){return{destroy(){},update(){}}};', contentType:'application/javascript'}));
 await p.route('https://api.anthropic.com/**', r => r.fulfill({status:200,headers:{'access-control-allow-origin':'*'},contentType:'application/json',body:JSON.stringify({content:[{type:'text',text:JSON.stringify(resp)}],stop_reason:'end_turn',usage:{}})}));
 await p.goto('http://127.0.0.1:8765/index.html');
 await p.evaluate(x=>{localStorage.clear();x.FLAGS.forEach(k=>localStorage.setItem(k,'1'));localStorage.setItem('vp_k','k');localStorage.setItem('vp_t',JSON.stringify(x.txs));localStorage.setItem('vp_st',JSON.stringify([x.S9,x.S11]));localStorage.setItem('vp_pcd',JSON.stringify([{name:'American Express',cutDay:15},{name:'BBVA',cutDay:20}]));},{FLAGS,txs,S9,S11});
 await p.reload(); await p.waitForTimeout(800);
 const lines=()=>p.evaluate(()=>S.reconRes.statement_txs.map(x=>x.merchant+':'+x.status+(x.auto?'(alta)':'')+(x.matched_id&&!x.auto?'→'+x.matched_id:'')+(x.cands?'[cands '+x.cands.map(c=>c.id+':'+c.pct+(c.sub?'🔁':'')).join(',')+']':'')).join(' | '));
 await p.evaluate(async()=>{await doPDF({target:{files:[new File(['%PDF'],'a.pdf',{type:'application/pdf'})],value:''}});S.tab='reconcile';S.screen='reconResult';render();}); await p.waitForTimeout(300);
 console.log('A upload dic:',await lines());
 console.log('  tag:',await p.evaluate(()=>{const e=[...document.querySelectorAll('p')].find(x=>x.textContent.startsWith('🔁 Suscripción'));return e?e.textContent:'none';}));
 // Spotify: it changed price
 const nd=dlg.length; await p.click('[data-candok^="1:"]'); await p.waitForTimeout(400);
 console.log('B spotify panel:',await p.evaluate(()=>{const o=document.getElementById('rcsaOk');return o?o.closest('div[style*="border-radius:12px"]').querySelector('p').textContent+' | months '+[...document.querySelectorAll('#rcsaFrom option')].map(x=>x.value).join(','):'none';}),'| dialogs',dlg.length-nd);
 await p.selectOption('#rcsaFrom','2026-11'); await p.click('#rcsaOk'); await p.waitForTimeout(400);
 console.log('  toast:',await p.evaluate(()=>document.getElementById('vpToast').textContent));
 console.log('  spotify:',await p.evaluate(()=>{const t=S.txs.find(x=>x.id==='sp');return 'dec '+S.txs.find(x=>x.id==='sp12').amount+' '+S.txs.find(x=>x.id==='sp12').lifecycle+' | prices '+JSON.stringify(t.prices)+' | nov '+S.txs.find(x=>x.id==='sp11').amount;}));
 // Netflix: only this charge
 await p.click('[data-candok^="0:"]'); await p.waitForTimeout(300); await p.check('input[name="rcsa"][value="only"]'); await p.click('#rcsaOk'); await p.waitForTimeout(400);
 console.log('C netflix toast:',await p.evaluate(()=>document.getElementById('vpToast').textContent));
 console.log('  netflix:',await p.evaluate(()=>{const t=S.txs.find(x=>x.id==='nf');return 'dec '+S.txs.find(x=>x.id==='nf12').amount+' '+S.txs.find(x=>x.id==='nf12').lifecycle+' | template '+t.amount+' prices '+JSON.stringify(t.prices||null);}));
 console.log('  after:',await lines(),'| audit',await p.evaluate(()=>auditInvariants().length));
 // already-loaded statement S11 (no suggestions stored) -> suggestion appears when opening it
 await p.evaluate(()=>{S.screen='main';S.tab='reconcile';render();}); await p.waitForTimeout(300);
 await p.click('[data-resumestmt="S11"]'); await p.waitForTimeout(300);
 console.log('D S11 opened:',await lines());
 await p.click('[data-candno="0"]'); await p.waitForTimeout(250);
 await p.evaluate(()=>{S.screen='main';render();}); await p.waitForTimeout(200); await p.click('[data-resumestmt="S11"]'); await p.waitForTimeout(300);
 console.log('  after "Ninguno de estos" + reopen:',await lines(),'| errors:',errs.length?errs:'none');
 await br.close();
})();
