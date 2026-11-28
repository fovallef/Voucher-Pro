// v6.0: tiempo de importación Gmail en paralelo (opcional: segundo archivo para comparar). node tests/gmail_paralelo_v600.js index.html [anterior.html]
const { chromium } = require('playwright');
const b64u = s => Buffer.from(s,'utf8').toString('base64').replace(/\+/g,'-').replace(/\//g,'_');
(async()=>{
 for (const file of [process.argv[2]||'index.html', process.argv[3]].filter(Boolean)) {
 const br=await chromium.launch(); const p=await br.newPage(); let inflight=0,maxIn=0,popups=0;
 await p.addInitScript(()=>{window.google={accounts:{oauth2:{initTokenClient:cfg=>({requestAccessToken:()=>{window.__pop=(window.__pop||0)+1;setTimeout(()=>cfg.callback({access_token:'t'+window.__pop,expires_in:3600}),5);}})}}};});
 await p.route('**/chart.umd.min.js', r => r.fulfill({body:'window.Chart=function(){return{destroy(){},update(){}}};', contentType:'application/javascript'}));
 await p.route('https://gmail.googleapis.com/**', async r=>{const u=new URL(r.request().url());const H={'access-control-allow-origin':'*'};
   if(u.pathname.endsWith('/messages')){const q=u.searchParams.get('q');return r.fulfill({status:200,headers:H,contentType:'application/json',body:JSON.stringify(q.startsWith('from:rappi')?{messages:Array.from({length:12},(_,i)=>({id:'r'+i}))}:{})});}
   inflight++;maxIn=Math.max(maxIn,inflight);await new Promise(x=>setTimeout(x,400));inflight--;
   const id=u.pathname.split('/').pop();
   return r.fulfill({status:200,headers:H,contentType:'application/json',body:JSON.stringify({payload:{headers:[{name:'Subject',value:'Your receipt from Rappi '+id},{name:'From',value:'Rappi <recibos@rappi.com>'},{name:'Date',value:'Tue, 25 Nov 2026 10:00:00 -0600'}],mimeType:'text/plain',body:{data:b64u('Total pagado $'+(100+parseInt(id.slice(1)))+'.00 MXN')}}})});});
 await p.goto('http://127.0.0.1:8765/'+file); await p.evaluate(()=>{localStorage.clear();localStorage.setItem('vp_k','k');localStorage.setItem('vp_gcid','c');}); await p.reload(); await p.waitForTimeout(700);
 const t0=Date.now(); await p.evaluate(()=>doGmailImport()); const ms=Date.now()-t0;
 const st=await p.evaluate(()=>({n:S.gmailResults.filter(r=>!r.skip).length,ids:S.importedEmailIds.length,order:S.gmailResults.map(r=>r.emailId).join(','),err:S.error}));
 console.log(file.padEnd(14),'time:',ms+'ms | max parallel fetches:',maxIn,'| results:',st.n,'| marked:',st.ids,'| order kept:',st.order==='r0,r1,r2,r3,r4,r5,r6,r7,r8,r9,r10,r11','| error:',st.err||'none');
 await br.close(); }
})();
