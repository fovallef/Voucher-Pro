// Prueba de importación Gmail v5.97 con Google/Gmail/Claude simulados: python3 -m http.server 8765 --bind 127.0.0.1 && node tests/gmail_v597.js
const { chromium } = require('playwright');
const b64u = s => Buffer.from(s,'utf8').toString('base64').replace(/\+/g,'-').replace(/\//g,'_');
const MSG = {
  m1:{subj:'Your receipt from ElevenLabs #123',from:'ElevenLabs <billing@elevenlabs.io>',date:'Tue, 25 Nov 2026 10:00:00 -0600',body:'Gracias. Amount paid MX$360.00. Próxima facturación 2026-12-25. Devolución no aplica.'},
  m3:{subj:'Actualización de tu cuenta',from:'Rappi <noreply@rappi.com>',date:'Wed, 26 Nov 2026 10:00:00 -0600',body:'Hola, hay novedades en tu cuenta Rappi. Total $99.00'},
};
async function setup(p, opts){
  await p.addInitScript(()=>{window.google={accounts:{oauth2:{initTokenClient:cfg=>({requestAccessToken:()=>{window.__tokReq=(window.__tokReq||0)+1;setTimeout(()=>cfg.callback({access_token:'tok'+window.__tokReq,expires_in:3600}),5);}})}}};});
  await p.route('**/chart.umd.min.js', r => r.fulfill({body:'window.Chart=function(){return{destroy(){},update(){}}};', contentType:'application/javascript'}));
  await p.route('https://gmail.googleapis.com/**', async r => {
    const u = new URL(r.request().url()); const H={'access-control-allow-origin':'*'};
    if (opts.allFail) return r.fulfill({status:403,headers:H,body:'{}'});
    if (u.pathname.endsWith('/messages')) {
      const q=u.searchParams.get('q')||''; const pt=u.searchParams.get('pageToken');
      if (q.startsWith('from:rappi')) return r.fulfill({status:200,headers:H,contentType:'application/json',body:JSON.stringify(pt?{messages:[{id:'m3'}]}:{messages:[{id:'m1'},{id:'m2'}],nextPageToken:'P2'})});
      return r.fulfill({status:200,headers:H,contentType:'application/json',body:'{}'});
    }
    const id=u.pathname.split('/').pop();
    if (id==='m2') return r.fulfill({status:500,headers:H,body:'{}'});
    const m=MSG[id]; if (opts.slow) await new Promise(x=>setTimeout(x,400));
    return r.fulfill({status:200,headers:H,contentType:'application/json',body:JSON.stringify({payload:{headers:[{name:'Subject',value:m.subj},{name:'From',value:m.from},{name:'Date',value:m.date}],mimeType:'text/plain',body:{data:b64u(m.body)}}})});
  });
  await p.route('https://api.anthropic.com/**', r => {
    const body=r.request().postData()||''; const txt = body.includes('Monto total cobrado')?'360':'{"tipo":"desconocido","merchant":"x"}';
    return r.fulfill({status:200,headers:{'access-control-allow-origin':'*'},contentType:'application/json',body:JSON.stringify({content:[{type:'text',text:txt}],stop_reason:'end_turn',usage:{}})});
  });
  await p.goto('http://127.0.0.1:8765/index.html');
  await p.evaluate(e=>{localStorage.clear();localStorage.setItem('vp_k','k');localStorage.setItem('vp_gcid','cid');localStorage.setItem('vp_en',e);},opts.entity||'personal');
  await p.reload(); await p.waitForTimeout(800);
}
(async()=>{
  const br=await chromium.launch();
  // 1. Normal run
  let p=await br.newPage(); const errs=[]; p.on('pageerror',e=>errs.push(e.message));
  await setup(p,{});
  await p.evaluate(()=>doGmailImport()); await p.waitForTimeout(500);
  let st=await p.evaluate(()=>({ids:S.importedEmailIds,info:S.gmailInfo,err:S.error,res:S.gmailResults.map(r=>({id:r.emailId,skip:r.skip,m:r.merchant,a:r.amount,c:r.currency,d:r.date}))}));
  console.log('1 marked IDs (expect only m1):', JSON.stringify(st.ids));
  console.log('  results:', JSON.stringify(st.res));
  console.log('  info:', st.info, '| error:', st.err||'none');
  console.log('  UTF-8 decode:', await p.evaluate(()=>_b64utf8(btoa(unescape(encodeURIComponent('Devolución €'))))));
  // register all in personal (needs card)
  await p.close();
  // 2. All queries fail
  p=await br.newPage(); await setup(p,{allFail:true});
  await p.evaluate(()=>doGmailImport()); await p.waitForTimeout(300);
  console.log('2 all-fail error:', await p.evaluate(()=>S.error), '| info:', await p.evaluate(()=>S.gmailInfo));
  await p.close();
  // 3. Empresarial profile register
  p=await br.newPage(); await setup(p,{entity:'empresarial'});
  await p.evaluate(()=>doGmailImport()); await p.waitForTimeout(500);
  const reg=await p.evaluate(()=>{S.gmailResults.forEach(r=>{if(!r.skip){r.card='Clara';r.status='approved';r.category='restaurantes';}});doConfirmGmail();const t=S.txs.find(x=>x.gmailImport);return t?{entity:t.entity,cat:t.category,validCat:S.eCats.some(c=>c.id===t.category),cur:t.currency,amt:t.amount}:null;});
  console.log('3 empresarial registered tx:', JSON.stringify(reg));
  await p.close();
  // 4. Cancel mid-run
  p=await br.newPage(); await setup(p,{slow:true});
  await p.evaluate(()=>{S.tab='gmail';render();}); p.evaluate(()=>doGmailImport()); await p.waitForTimeout(250);
  console.log('  cancel button present:', await p.evaluate(()=>!!document.getElementById('gmailCancelBtn')));
  await p.evaluate(()=>document.getElementById('gmailCancelBtn')?.click()); await p.waitForTimeout(1500);
  console.log('4 after cancel: ids', JSON.stringify(await p.evaluate(()=>S.importedEmailIds)), 'results', await p.evaluate(()=>S.gmailResults.length), 'info', await p.evaluate(()=>S.gmailInfo), 'importing', await p.evaluate(()=>S.gmailImporting));
  console.log('page errors:', errs.length?errs:'none');
  await br.close();
})();
