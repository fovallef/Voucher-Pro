const { chromium } = require('playwright');
(async()=>{
 const br=await chromium.launch(); const ctx=await br.newContext(); const p=await ctx.newPage();
 await p.route('**/chart.umd.min.js', r => r.fulfill({body:'window.Chart=function(){return{destroy(){},update(){}}};', contentType:'application/javascript'}));
 await p.goto('http://127.0.0.1:8765/tests/blank.html');
 await p.evaluate(async()=>{await navigator.serviceWorker.register('/sw.js');await navigator.serviceWorker.ready;});
 console.log('before: registrations =',await p.evaluate(async()=>(await navigator.serviceWorker.getRegistrations()).length));
 await p.goto('http://127.0.0.1:8765/index.html'); await p.waitForTimeout(1500);
 console.log('after loading v6.2: registrations =',await p.evaluate(async()=>(await navigator.serviceWorker.getRegistrations()).length));
 await br.close();
})();
