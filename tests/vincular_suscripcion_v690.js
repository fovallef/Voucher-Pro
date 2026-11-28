// v6.9: vincular un cargo a una suscripción aunque no exista el registro de ese mes (caso MERCADOPAGO*MAX). node tests/vincular_suscripcion_v690.js
const { chromium } = require('playwright');
const FLAGS=require(__dirname+'/flags_migraciones.json');
const T=(id,m,a,d,x)=>Object.assign({id:id,entity:'personal',merchant:m,amount:a,currency:'MXN',date:d,time:'12:00',card:'American Express',status:'pending',lifecycle:'captured',category:'suscripciones',createdAt:d},x||{});
const txs=[T('max','Max (HBO)',167,'2026-09-15',{isRecurring:true}),T('max10','Max (HBO)',167,'2026-10-15',{isRecurring:true,isRecurringInstance:true,recurringParentId:'max'}),
 T('nf','Netflix',249,'2026-09-05',{isRecurring:true})];
const resp={card_name:'American Express',cut_date:'2026-06-03',currency:'MXN',summary:'Amex mayo',msi_charges:[],statement_txs:[
 {merchant:'MERCADOPAGO*MAX',amount:167,date:'2026-05-03',status:'unrecognized',matched_id:null},
 {merchant:'MERCADOPAGO*TIENDA',amount:500,date:'2026-05-10',status:'unrecognized',matched_id:null},
 {merchant:'NETFLIX.COM',amount:279,date:'2026-05-05',status:'unrecognized',matched_id:null}]};
(async()=>{
 const br=await chromium.launch(); const p=await br.newPage({viewport:{width:430,height:932}}); const errs=[]; const dlg=[]; p.on('pageerror',e=>errs.push(e.message)); p.on('dialog',d=>{dlg.push(d.message().split('\n')[0]);d.accept();});
 await p.clock.install({time:new Date('2026-11-28T10:00:00')});
 await p.route('**/chart.umd.min.js', r => r.fulfill({body:'window.Chart=function(){return{destroy(){},update(){}}};', contentType:'application/javascript'}));
 await p.route('https://api.anthropic.com/**', r => r.fulfill({status:200,headers:{'access-control-allow-origin':'*'},contentType:'application/json',body:JSON.stringify({content:[{type:'text',text:JSON.stringify(resp)}],stop_reason:'end_turn',usage:{}})}));
 await p.goto('http://127.0.0.1:8765/index.html');
 await p.evaluate(x=>{localStorage.clear();x.FLAGS.forEach(k=>localStorage.setItem(k,'1'));localStorage.setItem('vp_k','k');localStorage.setItem('vp_t',JSON.stringify(x.txs));localStorage.setItem('vp_pcd',JSON.stringify([{name:'American Express',cutDay:3}]));},{FLAGS,txs});
 await p.reload(); await p.waitForTimeout(800);
 const n0=await p.evaluate(()=>S.txs.length);
 const lines=()=>p.evaluate(()=>S.reconRes.statement_txs.map(x=>x.merchant+':'+x.status+(x.auto?'(alta)':'')+(x.matched_id&&!x.auto?'→'+(S.txs.find(t=>t.id===x.matched_id)||{}).merchant:'')+(x.cands?'[cands '+x.cands.map(c=>c.id+(c.subNew?'🆕':'')).join(',')+']':'')).join(' | '));
 await p.evaluate(async()=>{await doPDF({target:{files:[new File(['%PDF'],'a.pdf',{type:'application/pdf'})],value:''}});S.tab='reconcile';S.screen='reconResult';render();}); await p.waitForTimeout(300);
 console.log('A upload mayo:',await lines(),'| txs',n0,'→',await p.evaluate(()=>S.txs.length));
 console.log('  card text:',await p.evaluate(()=>{const e=[...document.querySelectorAll('p')].find(x=>x.textContent.startsWith('🔁 Tu suscripción'));return e?e.closest('div[style*="display:flex"]').textContent.replace(/\s+/g,' ').trim():'none';}));
 // "Es una suscripción recurrente" on MAX -> offers the existing one
 await p.click('[data-recur="0"]'); await p.waitForTimeout(400);
 console.log('B recur button dialog:',dlg.pop());
 console.log('  toast:',await p.evaluate(()=>document.getElementById('vpToast').textContent));
 console.log('  may instance:',await p.evaluate(()=>{const t=S.txs.find(x=>x.recurringParentId==='max'&&x.date==='2026-05-03');return t?t.amount+' '+t.lifecycle+' tmp:'+!!t._tmpNew+' | tpl alias '+JSON.stringify(S.txs.find(x=>x.id==='max').stmtAlias):'none';}),'| screen',await p.evaluate(()=>S.tab+'/'+S.screen));
 // Netflix: subNew + different amount -> panel; cancel -> provisional removed
 const nb=await p.evaluate(()=>S.txs.length);
 await p.click('[data-candok^="0:"]'); await p.waitForTimeout(300);
 console.log('C netflix panel:',await p.evaluate(()=>{const o=document.getElementById('rcsaOk');return o?o.closest('div[style*="border-radius:12px"]').querySelector('p').textContent:'none';}),'| provisional',await p.evaluate(()=>S.txs.filter(x=>x._tmpNew).length));
 await p.click('#rcsaNo'); await p.waitForTimeout(250);
 console.log('  after Cancelar: txs',nb,'→',await p.evaluate(()=>S.txs.length));
 await p.click('[data-candok^="0:"]'); await p.waitForTimeout(300); await p.check('input[name="rcsa"][value="only"]'); await p.click('#rcsaOk'); await p.waitForTimeout(400);
 console.log('  linked only-this:',await p.evaluate(()=>{const t=S.txs.find(x=>x.recurringParentId==='nf');return t.date+' '+t.amount+' '+t.lifecycle+' | tpl '+S.txs.find(x=>x.id==='nf').amount;}));
 // picker on the auto-created TIENDA line: subscriptions section only when searched
 await p.click('button.rib[data-rcpick]'); await p.waitForTimeout(250);
 console.log('D picker no query subs section:',await p.evaluate(()=>[...document.querySelectorAll('p')].some(x=>x.textContent==='🔁 Tus suscripciones')));
 await p.fill('#rcPickQ','max'); await p.waitForTimeout(500);
 console.log('  query "max":',await p.evaluate(()=>[...document.querySelectorAll('[data-rclink*="|sub:"]')].map(b=>b.dataset.rclink.split('|')[1]).join(',')));
 // provisional left behind -> cleaned at startup
 await p.evaluate(()=>{S.txs.unshift({id:'tmpx',entity:'personal',merchant:'x',amount:1,date:'2026-05-01',lifecycle:'captured',_tmpNew:1});persist();});
 await p.reload(); await p.waitForTimeout(800);
 console.log('E after restart: provisional',await p.evaluate(()=>S.txs.filter(x=>x._tmpNew).length),'| audit',await p.evaluate(()=>auditInvariants().length),'| errors:',errs.length?errs:'none');
 await br.close();
})();
