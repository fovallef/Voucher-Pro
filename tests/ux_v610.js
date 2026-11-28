// v6.1: gráficas, buscador con foco, scroll, detectDupes (vs versión anterior en detectDupes_old.js), borrar, WhatsApp, CSS. node tests/ux_v610.js
const { chromium } = require('playwright');
const fs=require('fs'); const OLD=fs.readFileSync(__dirname+'/detectDupes_old.js','utf8');
(async()=>{
 const br=await chromium.launch(); const p=await br.newPage({viewport:{width:430,height:932}}); const errs=[]; p.on('pageerror',e=>errs.push(e.message));
 let dialogs=0; p.on('dialog',d=>{dialogs++;d.accept();});
 await p.route('**/chart.umd.min.js', r => r.fulfill({body:'window.__charts=[];window.Chart=function(cv,cfg){const o={cv,destroyed:false,destroy(){o.destroyed=true;},update(){}};window.__charts.push(o);return o;};', contentType:'application/javascript'}));
 await p.addInitScript(()=>{window.open=()=>{window.__wa=(window.__wa||0)+1;};});
 await p.goto('http://127.0.0.1:8765/index.html');
 await p.evaluate(()=>{const tx=[];const M=['Oxxo','Uber','Starbucks','Rappi','Amazon','Liverpool','Walmart','Costco'];for(let i=0;i<60;i++){const d=new Date(2026,10,1+(i%27));tx.push({id:'t'+i,entity:'personal',merchant:M[i%8]+(i%5===0?'':' '+i),amount:50+(i%7)*10,currency:'MXN',date:localISO(d),time:'10:00',card:i%2?'BBVA':'American Express',status:'pending',lifecycle:'captured',category:'restaurantes'});}
   tx.push(Object.assign({},tx[0],{id:'dupA'}));localStorage.clear();localStorage.setItem('vp_k','k');localStorage.setItem('vp_t',JSON.stringify(tx));});
 await p.reload(); await p.waitForTimeout(800);
 // 1. charts across month switches
 await p.evaluate(()=>{S.tab='dashboard';S.dashMonth='';render();}); await p.waitForTimeout(300);
 for(let k=0;k<3;k++){await p.click('#prevDashBtn');await p.waitForTimeout(250);} await p.click('#nextDashBtn'); await p.waitForTimeout(250); await p.evaluate(()=>{S.dashMonth='';render();}); await p.waitForTimeout(400);
 const ch=await p.evaluate(()=>{const live=window.__charts.filter(c=>!c.destroyed);return{created:window.__charts.length,alive:live.length,aliveOnScreen:live.filter(c=>{const el=c.cv&&(c.cv.canvas||c.cv);return el&&el.isConnected;}).length};});
 console.log('1 charts: created',ch.created,'| alive',ch.alive,'| alive & on screen',ch.aliveOnScreen,'(expect alive == on screen)');
 // 2. search keeps focus
 await p.evaluate(()=>{S.tab='history';S.histMonth='';S.histSearch='';render();}); await p.waitForTimeout(300);
 await p.evaluate(()=>{window.__renders=0;const r0=render;window.render=function(){window.__renders++;r0();};});
 await p.focus('#histSearchIn'); const el0=await p.evaluateHandle(()=>document.getElementById('histSearchIn'));
 for(const ch2 of ['U','b','e','r']){await p.keyboard.type(ch2);await p.waitForTimeout(450);}
 const fs2=await p.evaluate(el=>({same:document.activeElement===el,focused:document.activeElement&&document.activeElement.id,val:el.value,search:S.histSearch,rows:document.querySelectorAll('[data-txid]').length,renders:window.__renders}),el0);
 console.log('2 search: same input kept focused:',fs2.same,'| value',fs2.val,'| S.histSearch',fs2.search,'| rows',fs2.rows,'| renders for 4 keys',fs2.renders);
 // 3. scroll memory
 await p.evaluate(()=>{S.histSearch='';render();}); await p.waitForTimeout(300);
 await p.evaluate(()=>{document.getElementById('mainCnt').scrollTop=400;}); 
 await p.evaluate(()=>{S.hFilter='all';render();}); await p.waitForTimeout(300);
 const sc1=await p.evaluate(()=>document.getElementById('mainCnt').scrollTop);
 await p.evaluate(()=>{S.txDetail='t3';render();}); await p.waitForTimeout(300); await p.evaluate(()=>{S.txDetail=null;render();}); await p.waitForTimeout(300);
 const sc2=await p.evaluate(()=>document.getElementById('mainCnt').scrollTop);
 console.log('3 scroll: after re-render',sc1,'| after opening/closing detail',sc2,'(expect 400)');
 // 4. detectDupes old vs new
 const dd=await p.evaluate(OLDsrc=>{eval(OLDsrc.replace('function detectDupesOld','window.detectDupesOld=function'));const pool=S.txs.filter(t=>t.entity==='personal');const k=d=>d.ids.slice().sort().join('+');
   const a=detectDupesOld(pool).map(k).sort(),b=detectDupes(pool).map(k).sort();
   const big=[];for(let i=0;i<3000;i++)big.push(Object.assign({},pool[i%pool.length],{id:'b'+i}));
   let t=performance.now();detectDupesOld(big);const tOld=performance.now()-t;t=performance.now();detectDupes(big);const tNew=performance.now()-t;
   return{same:JSON.stringify(a)===JSON.stringify(b),n:a.length,tOld:Math.round(tOld),tNew:Math.round(tNew)};},OLD);
 console.log('4 detectDupes: same pairs as before:',dd.same,'('+dd.n+') | 3000 txs: old',dd.tOld+'ms → new',dd.tNew+'ms');
 // 5. swipe delete = 1 dialog ; 6. WhatsApp
 dialogs=0; await p.evaluate(()=>{S.tab='history';render();}); await p.waitForTimeout(300);
 const nb=await p.evaluate(()=>S.txs.length); await p.evaluate(()=>{const b=document.querySelector('[data-swdel]');b&&b.click();}); await p.waitForTimeout(300);
 console.log('5 swipe delete: dialogs',dialogs,'| deleted',nb-(await p.evaluate(()=>S.txs.length)));
 await p.evaluate(()=>{S.entity='empresarial';S.txs.push({id:'e1',entity:'empresarial',merchant:'Proveedor',amount:100,currency:'MXN',date:localISO(),time:'10:00',card:'Clara',status:'pending',lifecycle:'captured',category:'otros_e',cfdi:{rfc:'',folio:''}});S.tab='history';S.histMonth='';render();}); await p.waitForTimeout(300);
 const wa=await p.evaluate(()=>{const b=document.querySelector('[data-wa]');if(!b)return'no WA button';b.click();return{wa:window.__wa||0};}); await p.waitForTimeout(300);
 console.log('6 WhatsApp:',JSON.stringify(wa),'| detail opened?',await p.evaluate(()=>!!S.txDetail));
 // 7. CSS
 console.log('7 css: --tx3',await p.evaluate(()=>getComputedStyle(document.documentElement).getPropertyValue('--tx3').trim()),'| fp hit-area ::after top',await p.evaluate(()=>{const f=document.querySelector('.fp');return f?getComputedStyle(f,'::after').top:'n/a';}),'| hdr padding-top',await p.evaluate(()=>getComputedStyle(document.querySelector('.hdr')).paddingTop));
 console.log('page errors:',errs.length?errs:'none'); await br.close();
})();
