// v6.8: cambiar precio de suscripción con fecha de efecto (retroactivo), sin duplicados, y aviso al conciliar. node tests/precio_suscripcion_v680.js
const { chromium } = require('playwright');
const FLAGS=require(__dirname+'/flags_migraciones.json');
const T=(id,m,a,d,x)=>Object.assign({id:id,entity:'personal',merchant:m,amount:a,currency:'MXN',date:d,time:'12:00',card:'American Express',status:'pending',lifecycle:'captured',category:'suscripciones',createdAt:d},x||{});
const R=(sid,lid)=>({lifecycle:'reconciled',status:'reconciled',statementRef:{statementId:sid,statementTxId:lid}});
const txs=[T('nf','Netflix',219,'2026-08-05',Object.assign({isRecurring:true},R('S8','a'))),
 T('nf9','Netflix',219,'2026-09-05',Object.assign({isRecurringInstance:true},R('S9','b'))),
 T('nf10','Netflix',219,'2026-10-05',Object.assign({isRecurringInstance:true},R('S10','c'))),
 T('nf11','Netflix',219,'2026-11-05',{isRecurringInstance:true}),
 T('sp','Spotify',149,'2026-09-10',{isRecurring:true}),T('sp10','Spotify',149,'2026-10-10',{isRecurringInstance:true}),T('sp11','Spotify',149,'2026-11-10',{isRecurringInstance:true})];
const st=(id,cut,lid,amt,d)=>({id:id,entity:'personal',bank:'American Express',cutDate:cut,statement_txs:[{id:lid,merchant:'NETFLIX.COM',amount:amt,date:d,status:'matched',matched_id:null}]});
const sts=[st('S8','2026-08-15','a',219,'2026-08-05'),st('S9','2026-09-15','b',219,'2026-09-05'),st('S10','2026-10-15','c',249,'2026-10-05')];
sts[0].statement_txs[0].matched_id='nf';sts[1].statement_txs[0].matched_id='nf9';sts[2].statement_txs[0].matched_id='nf10';
(async()=>{
 const br=await chromium.launch(); const p=await br.newPage({viewport:{width:430,height:932}}); const errs=[]; const dlg=[]; p.on('pageerror',e=>errs.push(e.message)); p.on('dialog',d=>{dlg.push(d.message().split('\n')[0]);d.accept();});
 await p.clock.install({time:new Date('2026-11-28T10:00:00')});
 await p.route('**/chart.umd.min.js', r => r.fulfill({body:'window.Chart=function(){return{destroy(){},update(){}}};', contentType:'application/javascript'}));
 await p.goto('http://127.0.0.1:8765/index.html');
 await p.evaluate(x=>{localStorage.clear();x.FLAGS.forEach(k=>localStorage.setItem(k,'1'));localStorage.setItem('vp_k','k');localStorage.setItem('vp_t',JSON.stringify(x.txs));localStorage.setItem('vp_st',JSON.stringify(x.sts));localStorage.setItem('vp_pcd',JSON.stringify([{name:'American Express',cutDay:15}]));},{FLAGS,txs,sts});
 await p.reload(); await p.waitForTimeout(800);
 const nf=()=>p.evaluate(()=>S.txs.filter(t=>t.merchant==='Netflix').sort((a,b)=>a.date.localeCompare(b.date)).map(t=>t.date.slice(5,7)+':'+t.amount+(t.isRecurring?'(T)':'')).join(' '));
 console.log('A load: labeled',await p.evaluate(()=>S.txs.filter(t=>t.recurringParentId).length),'| netflix',await nf(),'| txs',await p.evaluate(()=>S.txs.length));
 await p.evaluate(()=>{S.tab='settings';S.screen='main';render();}); await p.waitForTimeout(200); await p.click('#subsBtn'); await p.waitForTimeout(300);
 await p.click('[data-subprice="nf"]'); await p.waitForTimeout(300);
 console.log('B panel months:',await p.evaluate(()=>[...document.querySelectorAll('#spFrom option')].map(o=>o.value).join(',')),'| default',await p.evaluate(()=>document.getElementById('spFrom').value),'| amount',await p.evaluate(()=>document.getElementById('spAmt').value));
 await p.fill('#spAmt','249'); await p.selectOption('#spFrom','2026-10'); await p.click('#spSave'); await p.waitForTimeout(400);
 console.log('  confirm:',dlg.pop()); console.log('  toast:',await p.evaluate(()=>document.getElementById('vpToast').textContent));
 console.log('  netflix',await nf(),'| prices',await p.evaluate(()=>JSON.stringify(S.txs.find(t=>t.id==='nf').prices)),'| audit',await p.evaluate(()=>auditInvariants().length));
 console.log('  row:',await p.evaluate(()=>document.querySelector('[data-subopen="nf"]').textContent.replace(/\s+/g,' ').trim()));
 // future scheduled price
 await p.click('[data-subprice="sp"]'); await p.waitForTimeout(250); await p.fill('#spAmt','169'); await p.selectOption('#spFrom','2027-01'); await p.click('#spSave'); await p.waitForTimeout(400);
 console.log('C spotify row:',await p.evaluate(()=>document.querySelector('[data-subopen="sp"]').textContent.replace(/\s+/g,' ').trim()),'| amounts',await p.evaluate(()=>S.txs.filter(t=>t.merchant==='Spotify').map(t=>t.amount).join(',')));
 console.log('  total:',await p.evaluate(()=>[...document.querySelectorAll('.card')].find(c=>c.textContent.includes('Total al mes')).textContent.replace(/\s+/g,' ').trim()));
 // old bug: edit template amount -> no duplicate instance this month
 await p.evaluate(()=>{const t=S.txs.find(x=>x.id==='sp');t.amount=159;persist();processRecurring();});
 console.log('D after editing base amount: Spotify Nov instances',await p.evaluate(()=>S.txs.filter(t=>t.merchant==='Spotify'&&t.date.startsWith('2026-11')).length));
 // December generation
 await p.clock.setSystemTime(new Date('2026-12-08T10:00:00')); await p.evaluate(()=>processRecurring());
 console.log('E december:',await nf(),'| spotify dec',await p.evaluate(()=>S.txs.filter(t=>t.merchant==='Spotify'&&t.date.startsWith('2026-12')).map(t=>t.amount).join(',')));
 await p.clock.setSystemTime(new Date('2027-01-12T10:00:00')); await p.evaluate(()=>processRecurring());
 console.log('  january spotify',await p.evaluate(()=>S.txs.filter(t=>t.merchant==='Spotify'&&t.date.startsWith('2027-01')).map(t=>t.amount).join(',')));
 // reconcile Dec statement where Netflix rose to 279
 await p.evaluate(()=>{const s={id:'S12',entity:'personal',bank:'American Express',cutDate:'2026-12-15',statement_txs:[{id:'d',merchant:'NETFLIX.COM',amount:279,date:'2026-12-05',status:'unrecognized',matched_id:null}]};S.statements.push(s);persist();
   S.reconRes={card_name:s.bank,cut_date:s.cutDate,currency:'MXN',summary:'',statement_txs:s.statement_txs,_stmtId:s.id};S.tab='reconcile';S.screen='reconResult';render();}); await p.waitForTimeout(300);
 await p.click('[data-rcpick="d"]'); await p.waitForTimeout(250);
 const decId=await p.evaluate(()=>S.txs.find(t=>t.merchant==='Netflix'&&t.date.startsWith('2026-12')).id);
 const nd=dlg.length; await p.click('[data-rclink="d|'+decId+'"]'); await p.waitForTimeout(300);
 console.log('F panel:',await p.evaluate(()=>!!document.getElementById('rcsaOk')),'| dialogs',dlg.length-nd,'| default month',await p.evaluate(()=>document.getElementById('rcsaFrom').value));
 await p.click('#rcsaOk'); await p.waitForTimeout(400);
 console.log('  toast:',await p.evaluate(()=>document.getElementById('vpToast').textContent));
 console.log('  netflix',await nf(),'| prices',await p.evaluate(()=>JSON.stringify(S.txs.find(t=>t.id==='nf').prices)),'| audit',await p.evaluate(()=>auditInvariants().length),'| errors:',errs.length?errs:'none');
 await br.close();
})();
