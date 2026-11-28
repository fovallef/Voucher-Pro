// v6.6: vincular un cargo del estado de cuenta (terminal Mercado Pago / Clip) con un voucher de otro nombre. node tests/vincular_manual_v660.js
const { chromium } = require('playwright');
const FLAGS=require(__dirname+'/flags_migraciones.json');
const tx=(id,m,a,d,x)=>Object.assign({id:id,entity:'personal',merchant:m,amount:a,currency:'MXN',date:d,time:'12:00',card:'American Express',status:'pending',lifecycle:'captured',category:'otros_p',createdAt:d},x||{});
const txs=[tx('mueb','Mueblería Roble',12000,'2026-05-19'),tx('bici','Taller de Bicis Norte',2500,'2026-05-25'),tx('otro','Farmacia San Pablo',350,'2026-05-21')];
let resp=null;
const R1={card_name:'American Express',cut_date:'2026-06-15',currency:'MXN',summary:'Amex junio',msi_charges:[],statement_txs:[
 {merchant:'MERCADO PAGO*MP',amount:1000,date:'2026-05-19',status:'unrecognized',matched_id:null},
 {merchant:'MERCADOPAGO *SERV',amount:2750,date:'2026-05-26',status:'unrecognized',matched_id:null},
 {merchant:'FARMACIA SAN PABLO',amount:350,date:'2026-05-21',status:'unrecognized',matched_id:null}]};
const R2={card_name:'American Express',cut_date:'2026-07-15',currency:'MXN',summary:'Amex julio',msi_charges:[],statement_txs:[
 {merchant:'MERCADO PAGO',amount:1000,date:'2026-06-19',status:'unrecognized',matched_id:null},
 {merchant:'MERCADO PAGO*OTRO',amount:1000,date:'2026-06-30',status:'unrecognized',matched_id:null}]};
(async()=>{
 const br=await chromium.launch(); const p=await br.newPage({viewport:{width:430,height:932}}); const errs=[]; const dlg=[]; p.on('pageerror',e=>errs.push(e.message)); p.on('dialog',d=>{dlg.push(d.message().split('\n')[0]+' / '+(d.message().split('\n')[2]||''));d.accept();});
 await p.route('**/chart.umd.min.js', r => r.fulfill({body:'window.Chart=function(){return{destroy(){},update(){}}};', contentType:'application/javascript'}));
 await p.route('https://api.anthropic.com/**', r => r.fulfill({status:200,headers:{'access-control-allow-origin':'*'},contentType:'application/json',body:JSON.stringify({content:[{type:'text',text:JSON.stringify(resp)}],stop_reason:'end_turn',usage:{}})}));
 await p.goto('http://127.0.0.1:8765/index.html');
 const seed=async(ac)=>{await p.evaluate(x=>{localStorage.clear();x.FLAGS.forEach(k=>localStorage.setItem(k,'1'));localStorage.setItem('vp_k','k');localStorage.setItem('vp_t',JSON.stringify(x.txs));localStorage.setItem('vp_pcd',JSON.stringify([{name:'American Express',cutDay:15}]));if(x.ac)localStorage.setItem('vp_ac',x.ac);},{FLAGS,txs,ac});await p.reload();await p.waitForTimeout(700);};
 const upload=async(R)=>{resp=R;await p.evaluate(async()=>{await doPDF({target:{files:[new File(['%PDF'],'a.pdf',{type:'application/pdf'})],value:''}});S.tab='reconcile';S.screen='reconResult';render();});await p.waitForTimeout(300);};
 const lines=()=>p.evaluate(()=>S.reconRes.statement_txs.map(x=>x.merchant+':'+x.status+(x.auto?'(alta)':'')+(x.msi_of?'(msi→'+x.msi_of+')':(x.matched_id&&!x.auto?'→'+x.matched_id:''))+(x.cands?'[cands '+x.cands.map(c=>c.id+':'+c.pct).join(',')+']':'')).join(' | '));
 await seed(null); await upload(R1);
 console.log('A upload junio:',await lines());
 // MSI candidate: tap "Sí"
 const ok=await p.$('[data-candok]'); await ok.click(); await p.waitForTimeout(250);
 console.log('  dialog:',dlg.pop());
 console.log('  toast:',await p.evaluate(()=>{const e=document.getElementById('vpToast');return e?e.textContent+' | visible '+(e.style.opacity==='1'):'none';}));
 console.log('  mueb:',await p.evaluate(()=>{const t=S.txs.find(x=>x.id==='mueb');return t.lifecycle+' msi='+t.msi+' alias='+JSON.stringify(t.stmtAlias);}));
 // auto-created MERCADOPAGO *SERV -> "Era un registro que ya tenía"
 await p.click('button.rib[data-rcpick]'); await p.waitForTimeout(250);
 await p.fill('#rcPickQ','bici'); await p.waitForTimeout(500);
 console.log('  picker rows:',await p.evaluate(()=>[...document.querySelectorAll('[data-rclink]')].map(b=>b.dataset.rclink.split('|')[1]).join(',')),'| focus kept:',await p.evaluate(()=>document.activeElement&&document.activeElement.id));
 await p.click('[data-rclink$="|bici"]'); await p.waitForTimeout(250);
 console.log('  dialog:',dlg.pop());
 console.log('  toast:',await p.evaluate(()=>{const e=document.getElementById('vpToast');return e?e.textContent:'none';}));
 console.log('B after link:',await lines(),'| txs',await p.evaluate(()=>S.txs.length),'| bici',await p.evaluate(()=>S.txs.find(x=>x.id==='bici').lifecycle),'| audit',await p.evaluate(()=>auditInvariants().length));
 await upload(R2);
 console.log('C upload julio:',await lines());
 // manual picker on unrecognized (auto-create OFF)
 await seed('0'); await upload(R1);
 await p.evaluate(()=>{S.reconRes.statement_txs.forEach(x=>{if(x.merchant==='MERCADOPAGO *SERV')delete x.cands;});render();}); await p.waitForTimeout(200);
 const btn=await p.evaluate(()=>[...document.querySelectorAll('[data-rcpick]')].map(b=>b.textContent.trim()));
 console.log('D buttons:',JSON.stringify(btn));
 await p.click('[data-rcpick]:not(.rib) >> nth=1'); await p.waitForTimeout(250);
 console.log('  default list (no search):',await p.evaluate(()=>[...document.querySelectorAll('[data-rclink]')].map(b=>b.parentElement.querySelector('p').textContent).join(' || ')));
 await p.click('[data-rclink$="|bici"]'); await p.waitForTimeout(250);
 console.log('  dialog:',dlg.pop());
 console.log('  after:',await lines(),'| audit',await p.evaluate(()=>auditInvariants().length));
 console.log('errors:',errs.length?errs:'none'); await br.close();
})();
