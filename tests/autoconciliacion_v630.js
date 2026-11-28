// v6.3: conciliación automática con un estado de 60 cargos (meta del Brief 3: ≤10 toques). node tests/autoconciliacion_v630.js
const { chromium } = require('playwright');
const FLAGS=require(__dirname+'/flags_migraciones.json');
const M=['Starbucks','Oxxo','Uber','Rappi','Sanborns','Liverpool','Walmart','Costco','Superama','Palacio de Hierro','Sears','Cinepolis','Gandhi','Home Depot','Farmacia Guadalajara','Chedraui','Soriana','Sushi Itto','Toks','Vips'];
const pad=n=>String(n).padStart(2,'0'); const D=d=>'2026-11-'+pad(d);
const txs=[],lines=[];
for(let i=0;i<40;i++){const m=M[i%20]+(i>=20?' '+(i):'');const amt=100+i*37;const d=1+(i%13);
  txs.push({id:'r'+i,entity:'personal',merchant:m,amount:amt,currency:'MXN',date:D(d),time:'12:00',card:'American Express',status:'pending',lifecycle:'captured',category:'otros_p',createdAt:'2026-11-01'});
  lines.push({merchant:m.toUpperCase()+' MEX',amount:amt,date:D(d+1),status:'unrecognized',matched_id:null});}
['La Docena','Pujol','Contramar'].forEach((m,k)=>{txs.push({id:'tip'+k,entity:'personal',merchant:m,amount:1000+k*100,currency:'MXN',date:D(5+k),time:'21:00',card:'American Express',status:'pending',lifecycle:'captured',category:'restaurantes',createdAt:'2026-11-01'});
  lines.push({merchant:m.toUpperCase(),amount:Math.round((1000+k*100)*1.12),date:D(6+k),status:'unrecognized',matched_id:null});});
['Gasolinera Pemex','Apple Store'].forEach((m,k)=>{txs.push({id:'oc'+k,entity:'personal',merchant:m,amount:800+k,currency:'MXN',date:D(9+k),time:'10:00',card:'BBVA',status:'pending',lifecycle:'captured',category:'gasolina',createdAt:'2026-11-01'});
  lines.push({merchant:m.toUpperCase(),amount:800+k,date:D(10+k),status:'unrecognized',matched_id:null});});
const NEW=['NETFLIX.COM','SPOTIFY','AMAZON MX','MERCADO PAGO*TIENDA','CABIFY','DIDI FOOD','GOOGLE *CLOUD','APPLE.COM/BILL','TICKETMASTER','AEROMEXICO','HOTEL CAMINO REAL','UBER EATS PEDIDO'];
NEW.forEach((m,k)=>lines.push({merchant:m,amount:199+k*111,date:D(2+k),status:'unrecognized',matched_id:null,category:k<3?'suscripcion':(k===9?'transporte':'otro')}));
txs.push({id:'lap',entity:'personal',merchant:'Laptop Best Buy',amount:24000,msi:12,currency:'MXN',date:'2026-09-02',time:'12:00',card:'American Express',status:'reconciled',lifecycle:'reconciled',statementRef:{statementId:'S0',statementTxId:'s0a'},category:'otros_p',createdAt:'2026-09-02'});
lines.push({merchant:'BEST BUY 03/12',amount:2000,date:D(2),status:'unrecognized',matched_id:null});
txs.push({id:'dsp',entity:'personal',merchant:'Cargo raro',amount:999,currency:'MXN',date:'2026-10-20',time:'12:00',card:'American Express',status:'disputed',lifecycle:'disputed',category:'otros_p',createdAt:'2026-10-20'});
lines.push({merchant:'CARGO RARO SA',amount:999,date:D(8),status:'unrecognized',matched_id:null});
lines.push({merchant:'DEVOLUCION LIVERPOOL',amount:350,date:D(12),status:'credit',matched_id:null});
const S0={id:'S0',entity:'personal',bank:'American Express',cutDate:'2026-10-15',statement_txs:[{id:'s0a',merchant:'BEST BUY',amount:24000,date:'2026-09-02',status:'matched',matched_id:'lap'}],msi_charges:[]};
const resp=()=>JSON.stringify({card_name:'American Express',cut_date:'2026-11-15',currency:'MXN',total_balance:50000,summary:'Estado Amex noviembre',statement_txs:lines,msi_charges:[{merchant:'BEST BUY',amount:24000,installments:12,monthly_amount:2000,current_installment:3,date:'2026-09-02'}]});
(async()=>{
 const br=await chromium.launch(); const p=await br.newPage({viewport:{width:430,height:932}}); const errs=[]; p.on('pageerror',e=>errs.push(e.message)); let taps=0; p.on('dialog',d=>d.accept());
 await p.route('**/chart.umd.min.js', r => r.fulfill({body:'window.Chart=function(){return{destroy(){},update(){}}};', contentType:'application/javascript'}));
 await p.route('https://api.anthropic.com/**', r => r.fulfill({status:200,headers:{'access-control-allow-origin':'*'},contentType:'application/json',body:JSON.stringify({content:[{type:'text',text:resp()}],stop_reason:'end_turn',usage:{}})}));
 await p.goto('http://127.0.0.1:8765/index.html');
 await p.evaluate(x=>{localStorage.clear();x.FLAGS.forEach(k=>localStorage.setItem(k,'1'));localStorage.setItem('vp_k','k');localStorage.setItem('vp_t',JSON.stringify(x.txs));localStorage.setItem('vp_st',JSON.stringify([x.S0]));localStorage.setItem('vp_pcd',JSON.stringify([{name:'American Express',cutDay:15},{name:'BBVA',cutDay:null}]));},{FLAGS,txs,S0});
 await p.reload(); await p.waitForTimeout(800);
 const upload=()=>p.evaluate(async()=>{await doPDF({target:{files:[new File(['%PDF'],'amex.pdf',{type:'application/pdf'})],value:''}});});
 await upload(); await p.waitForTimeout(300);
 const sum=await p.evaluate(()=>{const st=S.reconRes.statement_txs;return{lines:st.length,auto:st.filter(x=>x.status==='matched'&&!x.auto&&!x.msi_of).length,msi:st.filter(x=>x.msi_of).length,created:st.filter(x=>x.auto).length,ask:st.filter(x=>x.status==='unrecognized').length,askWithCands:st.filter(x=>x.status==='unrecognized'&&x.cands).length,disputeHint:st.filter(x=>x.disputeHint).length,credit:st.filter(x=>x.status==='credit').length,
   tipCand:(st.find(x=>x.merchant==='PUJOL').cands||[]).map(c=>c.id+':'+c.pct).join(','),ocCand:(st.find(x=>x.merchant==='APPLE STORE').cands||[]).map(c=>c.id+':'+c.pct).join(','),
   newCat:S.txs.filter(t=>t.autoCreated).slice(0,3).map(t=>t.merchant+'→'+t.category).join(' | '),review:S.txs.filter(t=>t.needsReview).length,audit:auditInvariants().length};});
 console.log('1 upload 60 lines:',JSON.stringify(sum));
 await p.evaluate(()=>{S.tab='reconcile';S.screen='reconResult';render();}); await p.waitForTimeout(300);
 console.log('  summary box:',await p.evaluate(()=>{const b=[...document.querySelectorAll('div')].find(d=>d.innerText&&d.innerText.startsWith('✅')&&d.innerText.includes('por decidir'));return b?b.innerText.replace(/\n/g,' | '):'n/a';}));
 // user decisions: tap "Sí" on first candidate of each card that has candidates
 for(let g=0;g<20;g++){const has=await p.$('[data-candok$=":0"]');if(!has)break;await has.click();taps++;await p.waitForTimeout(250);}
 const after=await p.evaluate(()=>({ask:S.reconRes.statement_txs.filter(x=>x.status==='unrecognized').length,appleCard:S.txs.find(t=>t.id==='oc1').card,audit:auditInvariants().length}));
 console.log('2 after tapping "Sí" on candidates: taps',taps,'| still to decide',after.ask,'(disputed) | Apple card corrected to',after.appleCard,'| audit',after.audit);
 // verify all in history
 await p.evaluate(()=>{S.screen='main';S.tab='history';S.hFilter='review';S.histMonth='2026-11';render();}); await p.waitForTimeout(300);
 console.log('  history: pill',await p.evaluate(()=>{const b=[...document.querySelectorAll('[data-hf]')].find(x=>x.dataset.hf==='review');return b?b.innerText:'none';}),'| badges',await p.evaluate(()=>[...document.body.querySelectorAll('.badge')].filter(b=>b.textContent.includes('Verifica')).length));
 await p.click('#verifyAllBtn'); taps+=2; await p.waitForTimeout(300);
 console.log('3 verify all: remaining needsReview',await p.evaluate(()=>S.txs.filter(t=>t.needsReview).length),'| TOTAL TAPS (excl. upload):',taps,'(goal ≤10)');
 // re-upload same statement: no duplicates
 const n0=await p.evaluate(()=>S.txs.length); await upload(); await p.waitForTimeout(300);
 console.log('4 re-upload: txs',n0,'→',await p.evaluate(()=>S.txs.length),'| created again',await p.evaluate(()=>S.reconRes.statement_txs.filter(x=>x.auto).length),'| audit',await p.evaluate(()=>auditInvariants().length));
 // undo test on fresh state
 await p.evaluate(x=>{localStorage.clear();x.FLAGS.forEach(k=>localStorage.setItem(k,'1'));localStorage.setItem('vp_k','k');localStorage.setItem('vp_t',JSON.stringify(x.txs));localStorage.setItem('vp_st',JSON.stringify([x.S0]));localStorage.setItem('vp_pcd',JSON.stringify([{name:'American Express',cutDay:15}]));},{FLAGS,txs,S0});
 await p.reload(); await p.waitForTimeout(700); await upload(); await p.evaluate(()=>{S.tab='reconcile';S.screen='reconResult';render();}); await p.waitForTimeout(300);
 await p.click('#undoAutoBtn'); await p.waitForTimeout(300);
 console.log('5 undo: auto-created left',await p.evaluate(()=>S.txs.filter(t=>t.autoCreated).length),'| lines back to unrecognized',await p.evaluate(()=>S.reconRes.statement_txs.filter(x=>x.status==='unrecognized').length),'| audit',await p.evaluate(()=>auditInvariants().length));
 // toggle off
 await p.evaluate(()=>{localStorage.setItem('vp_ac','0');}); await upload();
 console.log('6 auto-create OFF: created',await p.evaluate(()=>S.reconRes.statement_txs.filter(x=>x.auto).length),'| errors:',errs.length?errs:'none');
 await br.close();
})();
