// v6.5: Insights del mes (categoría que crece, MSI que terminan, suscripción inactiva) con reloj fijo en 28-nov-2026. node tests/insights_v650.js
const { chromium } = require('playwright');
const FLAGS=require(__dirname+'/flags_migraciones.json');
const T=(id,o)=>Object.assign({id,entity:'personal',currency:'MXN',time:'12:00',card:'American Express',status:'pending',lifecycle:'captured',createdAt:'2026-07-01T10:00:00Z'},o);
const R=(id,o)=>T(id,Object.assign({lifecycle:'reconciled',status:'reconciled',statementRef:{statementId:'SN',statementTxId:'x'+id}},o));
const txs=[
 T('r1',{merchant:'La Docena',amount:1000,date:'2026-10-10',category:'restaurantes'}),T('r2',{merchant:'Pujol',amount:2000,date:'2026-10-30',category:'restaurantes'}),
 T('r3',{merchant:'Contramar',amount:1800,date:'2026-11-12',category:'restaurantes'}),
 T('s1',{merchant:'Superama',amount:2000,date:'2026-10-11',category:'supermercado'}),T('s2',{merchant:'Superama',amount:2300,date:'2026-11-11',category:'supermercado'}),
 T('g1',{merchant:'Pemex',amount:100,date:'2026-10-03',category:'gasolina'}),T('g2',{merchant:'Pemex',amount:400,date:'2026-11-03',category:'gasolina'}),
 T('m1',{merchant:'iPad Liverpool',amount:3000,msi:3,date:'2026-09-10',category:'otros_p'}),
 T('sp0',{merchant:'Spotify',amount:149,date:'2026-07-05',category:'suscripciones',isRecurring:true,recurringPeriod:'monthly'}),
 R('sp1',{merchant:'Spotify',amount:149,date:'2026-08-05',category:'suscripciones',isRecurring:true,isRecurringInstance:true}),
 T('sp2',{merchant:'Spotify',amount:149,date:'2026-09-05',category:'suscripciones',isRecurring:true,isRecurringInstance:true}),
 T('sp3',{merchant:'Spotify',amount:149,date:'2026-10-05',category:'suscripciones',isRecurring:true,isRecurringInstance:true}),
 T('sp4',{merchant:'Spotify',amount:149,date:'2026-11-05',category:'suscripciones',isRecurring:true,isRecurringInstance:true}),
 T('nf0',{merchant:'Netflix',amount:299,date:'2026-07-08',category:'suscripciones',isRecurring:true,recurringPeriod:'monthly'}),
 R('nf4',{merchant:'Netflix',amount:299,date:'2026-11-08',category:'suscripciones',isRecurring:true,isRecurringInstance:true}),
 T('dy0',{merchant:'Disney Plus',amount:199,date:'2026-07-09',card:'BBVA',category:'suscripciones',isRecurring:true,recurringPeriod:'monthly'}),
];
const st=[{id:'SN',entity:'personal',bank:'American Express',cutDate:'2026-11-15',statement_txs:[],msi_charges:[]}];
const msic=[{id:'k1',merchant:'Laptop Best Buy',cardName:'American Express',totalAmount:6000,installments:6,monthlyAmount:1000,startDate:'2026-06-01'}];
(async()=>{
 const br=await chromium.launch(); const p=await br.newPage({viewport:{width:430,height:932}}); const errs=[]; p.on('pageerror',e=>errs.push(e.message));
 await p.clock.install({time:new Date('2026-11-28T10:00:00')});
 await p.route('**/chart.umd.min.js', r => r.fulfill({body:'window.Chart=function(){return{destroy(){},update(){}}};', contentType:'application/javascript'}));
 await p.goto('http://127.0.0.1:8765/index.html');
 await p.evaluate(x=>{localStorage.clear();x.FLAGS.forEach(k=>localStorage.setItem(k,'1'));localStorage.setItem('vp_k','k');localStorage.setItem('vp_t',JSON.stringify(x.txs));localStorage.setItem('vp_st',JSON.stringify(x.st));localStorage.setItem('vp_msic',JSON.stringify(x.msic));localStorage.setItem('vp_pcd',JSON.stringify([{name:'American Express',cutDay:15},{name:'BBVA',cutDay:null}]));},{FLAGS,txs,st,msic});
 await p.reload(); await p.waitForTimeout(900);
 const card=()=>p.evaluate(()=>{const c=[...document.querySelectorAll('.card')].find(x=>x.innerText.includes('Insights del mes'));return c?[...c.querySelectorAll('div[style*="border-top"]')].map(r=>r.innerText.replace(/\s+/g,' ').replace(' Ocultar','')):null;});
 console.log('1 insights (Nov, day 28):'); (await card()||['(no card)']).forEach(l=>console.log('   '+l));
 await p.evaluate(()=>document.querySelector('[data-inshide^="msi|"]').click()); await p.waitForTimeout(300);
 await p.reload(); await p.waitForTimeout(800);
 console.log('2 after hiding MSI + restart:', JSON.stringify((await card()||[]).map(l=>l.slice(0,30))));
 await p.evaluate(()=>document.querySelector('[data-insopen]').click()); await p.waitForTimeout(300);
 console.log('3 "Ver suscripción" →', await p.evaluate(()=>S.tab+' / detail '+S.txDetail));
 await p.evaluate(()=>{S.txDetail=null;S.tab='dashboard';S.dashMonth='2026-10';render();}); await p.waitForTimeout(400);
 console.log('4 October view:', JSON.stringify(await card()), '| errors:', errs.length?errs:'none');
 await br.close();
})();
