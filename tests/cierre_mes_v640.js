// v6.4: cierre de mes de punta a punta con reloj fijo en 2-dic-2026 (banner días 1-5, 4 pasos, IA simulada, reporte, métrica). node tests/cierre_mes_v640.js
const { chromium } = require('playwright');
const FLAGS=require(__dirname+'/flags_migraciones.json');
const T=(id,o)=>Object.assign({id,entity:'personal',currency:'MXN',time:'12:00',card:'American Express',status:'pending',lifecycle:'captured',createdAt:'2026-11-01T10:00:00Z'},o);
const txs=[
 T('o1',{merchant:'Netflix',amount:299,date:'2026-10-05',category:'suscripciones'}),T('o2',{merchant:'Starbucks',amount:90,date:'2026-10-07',category:'restaurantes'}),
 T('o3',{merchant:'Superama',amount:1500,date:'2026-10-10',category:'supermercado'}),
 T('n1',{merchant:'Netflix',amount:299,date:'2026-11-05',category:'otros_p',lifecycle:'reconciled',status:'reconciled',statementRef:{statementId:'SN',statementTxId:'l1'}}),
 T('n2',{merchant:'Starbucks Reforma',amount:120,date:'2026-11-06',category:'otros_p'}),
 T('n3',{merchant:'Gasolinera Pemex',amount:800,date:'2026-11-08',category:''}),
 T('n4',{merchant:'Proveedor Desconocido SA',amount:450,date:'2026-11-09',category:'otros_p'}),
 T('n5',{merchant:'Superama',amount:1800,date:'2026-11-12',category:'supermercado'}),
 T('n6',{merchant:'La Docena',amount:1200,date:'2026-11-14',category:'restaurantes'}),
 T('n7',{merchant:'Uber',amount:150,date:'2026-11-20',category:'autos',needsReview:true,autoCreated:'stmt'}),
 T('d1',{merchant:'Oxxo',amount:55,date:'2026-11-21',category:'supermercado'}),T('d2',{merchant:'Oxxo',amount:55,date:'2026-11-21',category:'supermercado',createdAt:'2026-11-21T12:00:00Z'}),
 T('b1',{merchant:'Liverpool',amount:2500,date:'2026-11-22',card:'BBVA',category:'ropa'}),
];
const st=[{id:'SN',entity:'personal',bank:'American Express',cutDate:'2026-11-15',totalBalance:5000,currency:'MXN',statement_txs:[{id:'l1',merchant:'NETFLIX',amount:299,date:'2026-11-05',status:'matched',matched_id:'n1'},{id:'l2',merchant:'COSTCO',amount:2100,date:'2026-11-10',status:'unrecognized',matched_id:null}],msi_charges:[]}];
(async()=>{
 const br=await chromium.launch(); const ctx=await br.newContext({viewport:{width:430,height:932},acceptDownloads:true}); const p=await ctx.newPage(); const errs=[]; p.on('pageerror',e=>errs.push(e.message)); p.on('dialog',d=>d.accept());
 await p.clock.install({time:new Date('2026-12-02T10:00:00')});
 await p.route('**/chart.umd.min.js', r => r.fulfill({body:'window.Chart=function(){return{destroy(){},update(){}}};', contentType:'application/javascript'}));
 let aiCalls=0; await p.route('https://api.anthropic.com/**', r=>{aiCalls++;const b=JSON.parse(r.request().postData());const lines=(b.messages[0].content.match(/<gastos>\n([\s\S]*)\n<\/gastos>/)||[])[1].split('\n');
   const items=lines.map(l=>({i:parseInt(l),category:/Proveedor/.test(l)?'servicios':'otros_p'}));
   r.fulfill({status:200,headers:{'access-control-allow-origin':'*'},contentType:'application/json',body:JSON.stringify({content:[{type:'text',text:JSON.stringify({items})}],stop_reason:'end_turn',usage:{}})});});
 await p.goto('http://127.0.0.1:8765/index.html');
 await p.evaluate(x=>{localStorage.clear();x.FLAGS.forEach(k=>localStorage.setItem(k,'1'));localStorage.setItem('vp_k','k');localStorage.setItem('vp_t',JSON.stringify(x.txs));localStorage.setItem('vp_st',JSON.stringify(x.st));localStorage.setItem('vp_bg',JSON.stringify({restaurantes:1000}));},{FLAGS,txs,st});
 await p.reload(); await p.waitForTimeout(900);
 const txt=()=>p.evaluate(()=>document.getElementById('mainCnt').innerText.replace(/\s+/g,' '));
 console.log('1 dashboard banner:', (await txt()).match(/🗓 Cerrar[^]*?Empezar cierre/)?.[0]||'NO BANNER');
 await p.click('#mcStartBtn'); await p.waitForTimeout(300);
 const s1=await p.evaluate(()=>[...document.querySelectorAll('#mainCnt .card p')].map(e=>e.innerText).filter(t=>/integridad|duplicado|verificar|American|BBVA|Integridad|Sin |Nada/.test(t)));
 console.log('2 step1:', JSON.stringify(s1));
 await p.click('#mcDup'); await p.waitForTimeout(300); console.log('  → dupReview screen:', await p.evaluate(()=>S.screen)); await p.click('#dupBack'); await p.waitForTimeout(300);
 console.log('  ← back to:', await p.evaluate(()=>S.tab+'/'+S.screen+' step '+S.closeWiz.step));
 await p.click('#mcNext'); await p.waitForTimeout(300);
 console.log('3 step2:', (await txt()).match(/American Express · corte[^]*?(Resolver|conciliado)/)?.[0]);
 await p.click('[data-mcstmt]'); await p.waitForTimeout(300); console.log('  → recon screen:', await p.evaluate(()=>S.screen)); await p.click('#reconBack'); await p.waitForTimeout(300);
 console.log('  ← back to:', await p.evaluate(()=>S.tab+'/'+S.screen+' step '+S.closeWiz.step));
 await p.reload(); await p.waitForTimeout(800); console.log('  after app restart: wizard kept?', await p.evaluate(()=>!!S.closeWiz&&S.closeWiz.step), '| banner:', (await txt()).match(/Cierre de [^]*?Continuar/)?.[0]);
 await p.click('#mcResume'); await p.waitForTimeout(300); await p.click('#mcNext'); await p.waitForTimeout(300);
 const sug=await p.evaluate(()=>[...document.querySelectorAll('[data-mccat]')].map(s=>S.txs.find(t=>t.id===s.dataset.mccat).merchant+'→'+(s.value||'—')));
 console.log('4 step3 suggestions (history/keywords):', JSON.stringify(sug));
 await p.click('#mcAI'); await p.waitForTimeout(500);
 console.log('  after AI:', JSON.stringify(await p.evaluate(()=>[...document.querySelectorAll('[data-mccat]')].map(s=>S.txs.find(t=>t.id===s.dataset.mccat).merchant+'→'+(s.value||'—')))),'| AI calls',aiCalls);
 await p.click('#mcApply'); await p.waitForTimeout(400);
 console.log('  applied:', JSON.stringify(await p.evaluate(()=>['n1','n2','n3','n4'].map(id=>{const t=S.txs.find(x=>x.id===id);return t.merchant+'='+t.category;}))),'| items left',await p.evaluate(()=>document.querySelectorAll('[data-mccat]').length));
 await p.click('#mcNext'); await p.waitForTimeout(300);
 console.log('5 report:', (await txt()).match(/Reporte ejecutivo[^]*?Por categoría/)?.[0]);
 console.log('  categories:', (await txt()).match(/Por categoría[^]*?Por tarjeta/)?.[0]);
 const [dl]=await Promise.all([p.waitForEvent('download'),p.click('#mcMd')]); const fp=require('os').tmpdir()+'/vp_close.md'; await dl.saveAs(fp);
 const md=require('fs').readFileSync(fp,'utf8'); console.log('  markdown:',dl.suggestedFilename(),md.split('\n').slice(0,4).join(' / '));
 await p.click('#mcDone'); await p.waitForTimeout(400);
 console.log('6 closed:', JSON.stringify(await p.evaluate(()=>S.closes.map(c=>[c.month,c.entity,c.daysAfter,c.minutes,Math.round(c.total)]))),'| wizard',await p.evaluate(()=>S.closeWiz),'| screen',await p.evaluate(()=>S.tab+'/'+S.screen));
 console.log('  dashboard now:', (await txt()).match(/Último cierre[^]*?Cierre de mes/)?.[0]||'(no metric line)');
 // snooze on fresh state
 await p.evaluate(x=>{localStorage.removeItem('vp_cls');localStorage.removeItem('vp_clw');},{}); await p.reload(); await p.waitForTimeout(700);
 await p.click('#mcSnooze'); await p.waitForTimeout(300); console.log('7 after "Ahora no":', (await txt()).includes('Empezar cierre')?'banner still shown':'banner hidden → '+((await txt()).match(/Aún no hay cierres[^]*?Cierre de mes/)||[''])[0]);
 console.log('audit',await p.evaluate(()=>auditInvariants().length),'| errors:',errs.length?errs:'none'); await br.close();
})();
