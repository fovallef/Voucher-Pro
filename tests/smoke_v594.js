// Prueba de humo v5.94: sirve el repo con `python3 -m http.server 8765 --bind 127.0.0.1` y corre `node tests/smoke_v594.js`
const { chromium } = require('playwright');
const url = 'http://127.0.0.1:8765/index.html';
const now = new Date(); const ym = now.getFullYear()+'-'+String(now.getMonth()+1).padStart(2,'0');
const prev = new Date(now.getFullYear(), now.getMonth()-1, 15); const pym = prev.getFullYear()+'-'+String(prev.getMonth()+1).padStart(2,'0');
const XSS = '<img src=x onerror="window.__xss=1">';
const seed = {
  vp_k: 'sk-ant-test', vp_en: 'personal',
  vp_t: JSON.stringify([
    {id:'t1',entity:'personal',merchant:'Netflix',category:'suscripciones',amount:299,currency:'MXN',date:ym+'-05',time:'10:00',card:'American Express',status:'pending',isRecurring:true,recurringPeriod:'monthly',b64:'AAAA',mime:'image/jpeg',createdAt:now.toISOString()},
    {id:'t2',entity:'personal',merchant:'Spotify',category:'suscripciones',amount:149,currency:'MXN',date:pym+'-01',time:'09:00',card:'BBVA',status:'pending',isRecurring:true,recurringPeriod:'monthly',b64:'BBBB',createdAt:now.toISOString()},
    {id:'t3',entity:'personal',merchant:'Evil',category:'otros_p',amount:10,currency:XSS,date:XSS,time:XSS,card:'BBVA',msi:XSS,status:'pending',createdAt:now.toISOString()}]),
  vp_bg: JSON.stringify({restaurantes:5000}),
  vp_msic: JSON.stringify([{id:'m1',merchant:'Liverpool',total:6000,installments:6,monthly:1000,cardName:'BBVA',startDate:ym+'-01',entity:'personal'}]),
  vp_fl: JSON.stringify([{id:'f1',at:now.toISOString(),text:'nota'}]),
  vp_gmr: JSON.stringify([{emailId:'e1',tipo:XSS,merchant:'Rappi',amount:100,currency:'MXN',date:XSS,time:XSS,card:'BBVA',status:'pending'}]),
};
(async () => {
  const b = await chromium.launch(); const ctx = await b.newContext({ viewport:{width:430,height:932} });
  const p = await ctx.newPage(); const errs = []; const csp = [];
  await p.route('**/chart.umd.min.js', r => r.fulfill({body:'window.Chart=function(){return{destroy(){},update(){},data:{datasets:[{}]}}};', contentType:'application/javascript'}));
  const url2 = process.argv[2] ? 'http://127.0.0.1:8765/'+process.argv[2] : url;
  p.on('pageerror', e => errs.push('pageerror: '+e.message));
  p.on('console', m => { const t=m.text(); if (m.type()==='error'||m.type()==='warning') errs.push(m.type()+': '+t.slice(0,300)); if (t.includes('CSP')||t.includes('Content Security')) csp.push(t); });
  await p.goto(url2); await p.evaluate(s => { localStorage.clear(); for (const k in s) localStorage.setItem(k, s[k]); }, seed);
  await p.reload(); await p.waitForTimeout(1500);
  console.log('after start1', await p.evaluate(()=>JSON.stringify(S.txs.map(t=>[t.merchant,t.date,!!t.isRecurringInstance,t.lifecycle]))));
  await p.reload(); await p.waitForTimeout(1500);   // 2nd startup: data must survive, no dup recurring
  const st = await p.evaluate(() => ({ bg: localStorage.getItem('vp_bg'), msic: JSON.parse(localStorage.getItem('vp_msic')||'[]').length, fl: JSON.parse(localStorage.getItem('vp_fl')||'[]').length,
     gmr: JSON.parse(localStorage.getItem('vp_gmr')||'[]').length, txs: JSON.parse(localStorage.getItem('vp_t')), ver: document.body.innerText.match(/v5\.\d+/)?.[0], td: td(), cm: cm(), pm: pm() }));
  console.log('after start2', JSON.stringify(st.txs.map(t=>[t.merchant,t.date,!!t.isRecurringInstance,t.lifecycle])));
  const netflix = st.txs.filter(t=>t.merchant==='Netflix'), spotify = st.txs.filter(t=>t.merchant==='Spotify');
  console.log('version', st.ver, '| td/cm/pm', st.td, st.cm, st.pm);
  console.log('budgets', st.bg, '| msic', st.msic, '| frictionLog', st.fl, '| gmailResults', st.gmr);
  console.log('Netflix count (template this month, expect 1):', netflix.length);
  console.log('Spotify count (template prev month, expect 2):', spotify.length, '| instance has b64?', spotify.some(t=>t.isRecurringInstance&&t.b64));
  for (const tab of ['dashboard','history','gmail','reconcile','settings','manual','scan']) {
    await p.evaluate(t => { try { setTab(t); } catch(e) { S.tab=t; render(); } }, tab); await p.waitForTimeout(400);
  }
  await p.evaluate(()=>{S.tab='history';S.histSearch='';S.hFilter='all';S.histMonth='';render();}); await p.waitForTimeout(500);
  const evilShown = await p.evaluate(()=>document.body.innerHTML.includes('&lt;img src=x'));
  await p.evaluate(()=>{S.tab='gmail';render();}); await p.waitForTimeout(500);
  const evilGmail = await p.evaluate(()=>document.body.innerHTML.includes('&lt;img src=x'));
  console.log('XSS executed?', await p.evaluate(()=>!!window.__xss), '| payload shown escaped in history:', evilShown, 'gmail:', evilGmail);
  await p.evaluate(()=>{S.tab='settings';render();}); await p.waitForTimeout(300);
  const [dl] = await Promise.all([p.waitForEvent('download'), p.click('#jsonExportBtn')]);
  const fp = require('os').tmpdir()+'/vp_backup_test.json'; await dl.saveAs(fp);
  const bk = JSON.parse(require('fs').readFileSync(fp,'utf8'));
  console.log('backup keys', Object.keys(bk.keys).length, 'has vp_t', !!bk.keys.vp_t, 'has vp_k (must be false)', 'vp_k' in bk.keys, 'has vp_bg', !!bk.keys.vp_bg);
  // restore test: wipe budgets, restore file
  await p.evaluate(()=>{ S.budgets={}; try{persist();}catch(e){} });
  p.on('dialog', d => d.accept());
  await p.setInputFiles('#jsonImportIn', fp); await p.waitForTimeout(2000);
  console.log('after restore budgets:', await p.evaluate(()=>localStorage.getItem('vp_bg')), '| api key kept:', await p.evaluate(()=>localStorage.getItem('vp_k')));
  console.log('CSP violations:', csp.length ? csp : 'none');
  console.log('JS errors:', errs.length ? errs : 'none');
  await b.close();
})();
