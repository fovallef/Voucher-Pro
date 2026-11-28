// v6.6.2: al vincular una compra MSI, sus mensualidades en estados YA cargados se concilian solas (y al arrancar). node tests/msi_propagacion_v662.js
const { chromium } = require('playwright');
const FLAGS=require(__dirname+'/flags_migraciones.json');
const L=(id,m,a,d)=>({id:id,merchant:m,amount:a,date:d,status:'unrecognized',matched_id:null});
const ST=()=>[
 {id:'SJUN',entity:'personal',bank:'American Express',cutDate:'2026-06-15',statement_txs:[L('j1','MERCADO PAGO*MP',1000,'2026-05-19'),L('j2','OXXO',50,'2026-06-01')]},
 {id:'SJUL',entity:'personal',bank:'American Express',cutDate:'2026-07-15',statement_txs:[L('l1','MERCADO PAGO',1000,'2026-06-19'),L('l2','OXXO',80,'2026-07-01')]},
 {id:'SAGO',entity:'personal',bank:'American Express',cutDate:'2026-08-15',statement_txs:[L('a1','MERCADOPAGO*MP 03/12',1000,'2026-05-19')]},
 {id:'SBBVA',entity:'personal',bank:'BBVA',cutDate:'2026-07-20',statement_txs:[L('b1','MERCADO PAGO',1000,'2026-06-19')]},
 {id:'SOLD',entity:'personal',bank:'American Express',cutDate:'2026-04-15',statement_txs:[L('o1','MERCADO PAGO',1000,'2026-04-10')]}];
const T=x=>[Object.assign({id:'mueb',entity:'personal',merchant:'Mueblería Roble',amount:12000,currency:'MXN',date:'2026-05-19',time:'12:00',card:'American Express',status:'pending',lifecycle:'captured',category:'otros_p',createdAt:'2026-05-19'},x||{})];
(async()=>{
 const br=await chromium.launch(); const p=await br.newPage({viewport:{width:430,height:932}}); const errs=[]; p.on('pageerror',e=>errs.push(e.message)); p.on('dialog',d=>d.accept());
 await p.route('**/chart.umd.min.js', r => r.fulfill({body:'window.Chart=function(){return{destroy(){},update(){}}};', contentType:'application/javascript'}));
 await p.goto('http://127.0.0.1:8765/index.html');
 const seed=async(txs,st)=>{await p.evaluate(x=>{localStorage.clear();x.FLAGS.forEach(k=>localStorage.setItem(k,'1'));localStorage.setItem('vp_k','k');localStorage.setItem('vp_t',JSON.stringify(x.txs));localStorage.setItem('vp_st',JSON.stringify(x.st));localStorage.setItem('vp_pcd',JSON.stringify([{name:'American Express',cutDay:15},{name:'BBVA',cutDay:20}]));},{FLAGS,txs,st});await p.reload();await p.waitForTimeout(800);};
 const state=()=>p.evaluate(()=>S.statements.map(s=>s.id+':'+s.statement_txs.map(x=>x.status+(x.msi_of?'(msi)':'')).join(',')).join(' | '));
 await seed(T(),ST());
 console.log('0 before:',await state());
 await p.evaluate(()=>{const st=S.statements.find(s=>s.id==='SJUN');S.reconRes={card_name:st.bank,cut_date:st.cutDate,currency:'MXN',summary:'',statement_txs:st.statement_txs,_stmtId:st.id};S.tab='reconcile';S.screen='reconResult';render();}); await p.waitForTimeout(300);
 await p.click('[data-rcpick="j1"]'); await p.waitForTimeout(250); await p.click('[data-rclink="j1|mueb"]'); await p.waitForTimeout(400);
 console.log('1 toast:',await p.evaluate(()=>{const e=document.getElementById('vpToast');return e?e.textContent:'none';}));
 console.log('  after link:',await state(),'| audit',await p.evaluate(()=>auditInvariants().length));
 await p.evaluate(()=>{S.screen='main';render();}); await p.waitForTimeout(300);
 console.log('  pending section:',await p.evaluate(()=>{const t=document.getElementById('mainCnt').textContent;const m=t.match(/Pendientes de conciliar \((\d+)\)/);return m?m[1]:'0';}));
 await p.reload(); await p.waitForTimeout(800);
 console.log('  after restart (persisted):',await state());
 // existing user data: purchase already linked in v6.6, other statements pending -> fixed at startup
 const st2=ST(); st2[0].statement_txs[0].status='matched'; st2[0].statement_txs[0].matched_id='mueb';
 await seed(T({msi:12,lifecycle:'reconciled',status:'reconciled',stmtAlias:['mercado'],statementRef:{statementId:'SJUN',statementTxId:'j1'}}),st2);
 console.log('2 startup pass:',await state());
 await p.reload(); await p.waitForTimeout(800);
 console.log('  2nd startup (idempotent):',await state(),'| errors:',errs.length?errs:'none');
 await br.close();
})();
