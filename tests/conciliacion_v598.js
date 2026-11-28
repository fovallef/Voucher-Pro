// Escenario de conciliación v5.98 (estado Amex simulado + respuesta de Claude simulada): python3 -m http.server 8765 --bind 127.0.0.1 && node tests/conciliacion_v598.js [archivo.html]
const { chromium } = require('playwright');
const T=(id,o)=>Object.assign({id,entity:'personal',currency:'MXN',time:'12:00',card:'American Express',status:'pending',lifecycle:'captured',category:'otros_p',createdAt:'2026-11-01T00:00:00Z'},o);
const S0={id:'S0',entity:'personal',bank:'American Express',cutDate:'2026-10-15',currency:'MXN',statement_txs:[{id:'s0a',merchant:'BEST BUY',amount:24000,date:'2026-09-02',status:'matched',matched_id:'laptop'},{id:'s0b',merchant:'UBER TRIP',amount:95,date:'2026-10-14',status:'matched',matched_id:'uberOct'}],msi_charges:[],uploadedAt:'2026-10-16'};
const txs=[
 T('uber1',{merchant:'Uber',amount:150,date:'2026-11-03'}),
 T('ubercom',{merchant:'Uber.com',amount:200,date:'2026-11-01'}),
 T('liv',{merchant:'Liverpool',amount:2000,date:'2026-11-06'}),
 T('refund',{merchant:'Rappi',amount:-268,isRefund:true,date:'2026-11-07',gmailImport:true}),
 T('disp',{merchant:'Cargo raro',amount:999,date:'2026-10-20',lifecycle:'disputed',status:'disputed'}),
 T('sbux',{merchant:'Starbucks',amount:85,date:'2026-11-09',card:'BBVA'}),
 T('sanb',{merchant:'Sanborns',amount:430,date:'2026-11-04'}),
 T('card',{merchant:'Restaurante El Cardenal',amount:1250,date:'2026-11-10'}),
 T('spot',{merchant:'Spotify',amount:149,date:'2026-11-11'}),
 T('meli',{merchant:'Mercado Libre',amount:640,date:'2026-11-12'}),
 T('laptop',{merchant:'Laptop Best Buy',amount:24000,msi:12,date:'2026-09-02',lifecycle:'reconciled',status:'reconciled',statementRef:{statementId:'S0',statementTxId:'s0a'}}),
 T('uberOct',{merchant:'Uber',amount:95,date:'2026-10-14',lifecycle:'reconciled',status:'reconciled',statementRef:{statementId:'S0',statementTxId:'s0b'}}),
];
const L=(m,a,d,extra)=>Object.assign({merchant:m,amount:a,date:d,status:'unrecognized'},extra||{});
const stmtTxs=(omitSanborns)=>[
 L('UBER TRIP',150,'2026-11-03',{status:'matched',matched_id:'uber1'}),
 L('UBER TRIP',150,'2026-11-05',{status:'matched',matched_id:'uber1'}),
 L('AMAZON.COM MX',200,'2026-11-11',{status:'matched',matched_id:'ubercom'}),
 L('LIVERPOOL POLANCO',1905,'2026-11-06',{status:'matched',matched_id:'liv'}),
 L('RAPPI',268,'2026-11-07',{status:'matched',matched_id:'refund'}),
 L('CARGO RARO',999,'2026-11-08',{status:'matched',matched_id:'disp'}),
 L('STARBUCKS',85,'2026-11-09',{status:'matched',matched_id:'sbux'}),
 ...(omitSanborns?[]:[L('SANBORNS PERISUR',430,'2026-11-05')]),
 L('OPENPAY*MX REST',1250,'2026-11-11',{status:'matched',matched_id:'card'}),
 L('NETFLIX',299,'2026-11-12',{status:'matched',matched_id:'spot'}),
 L('PAYPAL *XYZ',640,'2026-11-13'),
 L('BEST BUY 03/12',2000,'2026-11-02'),
 L('UBER TRIP',95,'2026-10-20'),
];
const claudeResp=(omit)=>JSON.stringify({card_name:'American Express',cut_date:'2026-11-15',currency:'MXN',total_balance:30000,summary:'ok',statement_txs:stmtTxs(omit),msi_charges:[{merchant:'BEST BUY',amount:24000,installments:12,monthly_amount:2000,current_installment:3,date:'2026-09-02'}]});
(async()=>{
 const file=process.argv[2]||'index.html';
 const br=await chromium.launch(); const p=await br.newPage(); const errs=[]; p.on('pageerror',e=>errs.push(e.message)); p.on('dialog',d=>d.accept(d.type()==='prompt'?'3':undefined));
 let omit=false;
 await p.route('**/chart.umd.min.js', r => r.fulfill({body:'window.Chart=function(){return{destroy(){},update(){}}};', contentType:'application/javascript'}));
 await p.route('https://api.anthropic.com/**', r => r.fulfill({status:200,headers:{'access-control-allow-origin':'*'},contentType:'application/json',body:JSON.stringify({content:[{type:'text',text:claudeResp(omit)}],stop_reason:'end_turn',usage:{}})}));
 await p.goto('http://127.0.0.1:8765/'+file);
 await p.evaluate(x=>{localStorage.clear();localStorage.setItem('vp_k','k');["vp_b1bis_repaired", "vp_gv8", "vp_v541_repair", "vp_v544_msi_dedup", "vp_v547_stmt_dedup", "vp_v550_stx_side_repair", "vp_v552_stx_side_lax", "vp_v554_diag_normalize", "vp_v555_unignore", "vp_v557_audit_dump", "vp_v559_unlink_suspects", "vp_v560_unlink_v2", "vp_v566_msi_propagation", "vp_v567_msi_v2", "vp_v568_msi_fuzzy", "vp_v570_msi_direct", "vp_v571_msi_autocreate", "vp_v572_msi_dedup", "vp_v573_msi_dedup_amount", "vp_v574_msi_dedup_loose", "vp_v575_dupes_keymigrate", "vp_v576_undo_v574", "vp_v578_dupe_key_simplify", "vp_v578_ml_check", "vp_v596_unc_fix"].forEach(k=>localStorage.setItem(k,'1'));localStorage.setItem('vp_schema_version','3');localStorage.setItem('vp_t',JSON.stringify(x.txs));localStorage.setItem('vp_st',JSON.stringify([x.S0]));localStorage.setItem('vp_pcd',JSON.stringify([{name:'American Express',cutDay:15},{name:'BBVA',cutDay:null}]));},{txs,S0});
 await p.reload(); await p.waitForTimeout(900);
 const upload=()=>p.evaluate(async()=>{const f=new File(['%PDF-1.4 test'],'amex.pdf',{type:'application/pdf'});await doPDF({target:{files:[f],value:''}});});
 const report=async(label)=>{const o=await p.evaluate(()=>{const st=S.statements.find(s=>s.cutDate==='2026-11-15');const name=id=>{const t=S.txs.find(x=>x.id===id);return t?t.merchant:id;};
   return{lines:st.statement_txs.map(s=>[s.merchant,s.amount,s.status,s.matched_id?'→'+name(s.matched_id):s.msi_of?'MSI→'+name(s.msi_of):s.suggested_id?'¿'+name(s.suggested_id)+'?':'']),
   lc:Object.fromEntries(['disp','refund','liv','sbux','ubercom','uberOct','laptop','sanb','meli','card','uber1'].map(k=>{const t=S.txs.find(x=>x.id===k);return[k,t.lifecycle+(t.statementRef?'@'+(t.statementRef.statementId==='S0'?'S0':(t.statementRef.statementId===st.id?'NEW':'OTHER')):'')];})),
   paid:st.paidAt||null,nStmts:S.statements.length,audit:auditInvariants().map(i=>i.inv+':'+i.merchant)};});
   console.log('\n### '+label); o.lines.forEach(l=>console.log('   '+l.join(' | '))); console.log('   lifecycles:',JSON.stringify(o.lc)); console.log('   paid:',o.paid,'| statements:',o.nStmts,'| audit issues:',o.audit.length?o.audit:'none'); return o;};
 await upload(); await report(file+' — 1ª subida');
 // confirm suggestion (v5.98 only)
 await p.evaluate(()=>{S.tab='reconcile';S.screen='reconResult';render();});await p.waitForTimeout(300);const hasSug=await p.evaluate(()=>!!document.querySelector('[data-sugok]'));
 if(hasSug){const clickIn=async(word,attr)=>{await p.evaluate(([w,at])=>{const c=[...document.querySelectorAll('div[id^=urCard]')].find(d=>d.innerText.includes(w));c.querySelector('['+at+']').click();},[word,attr]);await p.waitForTimeout(350);};
  await clickIn('AMAZON','data-sugno');await clickIn('PAYPAL','data-sugok');
  console.log('\n   ✔ "No es" Amazon→Uber.com: ubercom =',await p.evaluate(()=>S.txs.find(x=>x.id==='ubercom').lifecycle),'| sugerencia restante en Amazon:',await p.evaluate(()=>!!S.reconRes.statement_txs.find(s=>s.merchant==='AMAZON.COM MX').suggested_id));
  console.log('   ✔ "Sí" PayPal→Mercado Libre: meli =',await p.evaluate(()=>{const t=S.txs.find(x=>x.id==='meli');return t.lifecycle+' @'+(t.statementRef?'NEW':'—');}),'| audit:',await p.evaluate(()=>auditInvariants().length));}
 // MSI commitment twice
 for(let k=0;k<2;k++){await p.evaluate(()=>{S.tab='reconcile';S.screen='reconResult';render();});await p.waitForTimeout(300);if(await p.$('[data-msi]')){await p.click('[data-msi]');await p.waitForTimeout(200);}}
 console.log('   MSI commitments:',await p.evaluate(()=>JSON.stringify((S.msiCommitments||[]).map(c=>[c.merchant,c.startDate]))));
 // mark paid, re-upload without Sanborns
 await p.evaluate(()=>{const st=S.statements.find(s=>s.cutDate==='2026-11-15');st.paidAt='2026-11-20';st.paidAmount=30000;persist();});
 omit=true; await upload(); await report(file+' — 2ª subida (mismo estado, marcado pagado, sin Sanborns)');
 console.log('\npage errors:',errs.length?errs:'none'); await br.close();
})();
