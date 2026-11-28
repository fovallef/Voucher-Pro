// v6.7: pantalla "Mis suscripciones" (lista, totales, último cargo real, próximo cargo, navegación). node tests/suscripciones_v670.js
const { chromium } = require('playwright');
const FLAGS=require(__dirname+'/flags_migraciones.json');
const T=(id,m,a,d,x)=>Object.assign({id:id,entity:'personal',merchant:m,amount:a,currency:'MXN',date:d,time:'12:00',card:'American Express',status:'pending',lifecycle:'captured',category:'suscripciones',createdAt:d},x||{});
const txs=[
 T('nf','Netflix',219,'2026-08-05',{isRecurring:true}),
 T('nf11','Netflix',219,'2026-11-05',{isRecurringInstance:true,lifecycle:'reconciled',status:'reconciled',statementRef:{statementId:'S1',statementTxId:'x'}}),
 T('sp','Spotify',149,'2026-06-10',{isRecurring:true,card:'BBVA'}),
 T('sp8','Spotify',149,'2026-08-10',{gmailImport:true}),
 T('ic','iCloud+',2.99,'2026-09-01',{isRecurring:true,currency:'USD'}),
 T('pr','Amazon Prime',899,'2026-03-15',{isRecurring:true,recurringPeriod:'annual'}),
 T('dy','Disney+',199,'2026-05-01',{isRecurring:false,recurringCancelledAt:'2026-10-02T10:00:00Z'}),
 T('sl','Slack',300,'2026-09-01',{isRecurring:true,entity:'empresarial',card:'Clara',category:'otros_e'}),
 T('cx','Cancelada vieja',99,'2026-02-01',{isRecurring:true,lifecycle:'cancelled',status:'cancelled'})];
(async()=>{
 const br=await chromium.launch(); const p=await br.newPage({viewport:{width:430,height:932}}); const errs=[]; p.on('pageerror',e=>errs.push(e.message));
 await p.clock.install({time:new Date('2026-11-28T10:00:00')});
 await p.route('**/chart.umd.min.js', r => r.fulfill({body:'window.Chart=function(){return{destroy(){},update(){}}};', contentType:'application/javascript'}));
 await p.goto('http://127.0.0.1:8765/index.html');
 await p.evaluate(x=>{localStorage.clear();x.FLAGS.forEach(k=>localStorage.setItem(k,'1'));localStorage.setItem('vp_k','k');localStorage.setItem('vp_t',JSON.stringify(x.txs));localStorage.setItem('vp_pcd',JSON.stringify([{name:'American Express',cutDay:15},{name:'BBVA',cutDay:20}]));},{FLAGS,txs});
 await p.reload(); await p.waitForTimeout(800);
 const n0=await p.evaluate(()=>S.txs.length);
 await p.evaluate(()=>{S.tab='dashboard';S.screen='main';render();}); await p.waitForTimeout(300);
 console.log('1 dashboard card:',await p.evaluate(()=>{const e=document.getElementById('recCard');return e?e.textContent.replace(/\s+/g,' ').trim():'none';}));
 await p.click('#recCard'); await p.waitForTimeout(300);
 const scr=()=>p.evaluate(()=>{const m=document.getElementById('mainCnt');const rows=[...m.querySelectorAll('.card[data-subopen]')].map(r=>r.textContent.replace(/\s+/g,' ').trim());const tot=[...m.querySelectorAll('.card')].find(c=>c.textContent.includes('Total al mes'));return{screen:S.tab+'/'+S.screen,tot:tot?tot.textContent.replace(/\s+/g,' ').trim():'',rows:rows,canc:(m.querySelector('details summary')||{}).textContent||''};});
 const s1=await scr();
 console.log('2 screen:',s1.screen,'| totals:',s1.tot); s1.rows.forEach(r=>console.log('  row:',r)); console.log('  cancelled:',s1.canc);
 await p.click('[data-subopen="sp"]'); await p.waitForTimeout(300);
 console.log('3 detail:',await p.evaluate(()=>S.tab+'/'+S.txDetail+' | back label: '+document.getElementById('tdBack').textContent));
 await p.click('#tdBack'); await p.waitForTimeout(300);
 console.log('  back ->',await p.evaluate(()=>S.tab+'/'+S.screen));
 await p.click('#subsBack'); await p.waitForTimeout(300);
 console.log('  back ->',await p.evaluate(()=>S.tab+'/'+S.screen));
 // from settings, and empresarial profile
 await p.evaluate(()=>{S.tab='settings';S.screen='main';render();}); await p.waitForTimeout(300);
 console.log('4 config button:',await p.evaluate(()=>document.getElementById('subsBtn').textContent));
 await p.click('#subsBtn'); await p.waitForTimeout(300);
 console.log('  back label:',await p.evaluate(()=>document.getElementById('subsBack').textContent));
 await p.evaluate(()=>{S.entity='empresarial';render();}); await p.waitForTimeout(300);
 const s2=await scr(); console.log('5 empresarial:',s2.rows.length,'|',s2.rows.join(' / '),'|',s2.tot);
 console.log('6 data untouched: txs',n0,'→',await p.evaluate(()=>S.txs.length),'| errors:',errs.length?errs:'none');
 await br.close();
})();
