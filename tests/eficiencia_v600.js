// v6.0: esquemas JSON, imagen redimensionada y red de seguridad. python3 -m http.server 8765 --bind 127.0.0.1 && node tests/eficiencia_v600.js
const { chromium } = require('playwright');
(async()=>{
 const br=await chromium.launch(); const p=await br.newPage(); const errs=[]; p.on('pageerror',e=>errs.push(e.message));
 await p.route('**/chart.umd.min.js', r => r.fulfill({body:'window.Chart=function(){return{destroy(){},update(){}}};', contentType:'application/javascript'}));
 let calls=[]; let mode='ok';
 await p.route('https://api.anthropic.com/**', r=>{const b=JSON.parse(r.request().postData());calls.push(b);
   const J=(st,o)=>r.fulfill({status:st,headers:{'access-control-allow-origin':'*'},contentType:'application/json',body:JSON.stringify(o)});
   if(mode==='rejectSchema'&&b.output_config&&b.output_config.format)return J(400,{error:{message:'output_config.format.schema: unsupported keyword'}});
   return J(200,{content:[{type:'text',text:JSON.stringify({terminal:'Getnet',merchant_name:'TACOS EL PASTOR',amount_number:245.5,currency:'MXN',date_iso:'2026-11-27',time_hhmm:'14:05',card_last4:'1234',card_brand:'Amex',card_label:'Amex',transaction_type:'COMPRA',rfc:null,cfdi_folio:null,authorization_code:null,reference:null,msi:null,status:'APROBADA',category_guess:'restaurante'})}],stop_reason:'end_turn',usage:{}});});
 await p.goto('http://127.0.0.1:8765/index.html'); await p.evaluate(()=>{localStorage.clear();localStorage.setItem('vp_k','k');}); await p.reload(); await p.waitForTimeout(800);
 // 1. Schema validity
 const chk=await p.evaluate(()=>{const bad=[];const walk=(s,path)=>{if(!s||typeof s!=='object')return;if(s.type==='object'){if(s.additionalProperties!==false)bad.push(path+': additionalProperties');(s.required||[]).forEach(k=>{if(!(k in s.properties))bad.push(path+': required '+k+' missing');});Object.entries(s.properties).forEach(([k,v])=>walk(v,path+'.'+k));}if(s.items)walk(s.items,path+'[]');(s.anyOf||[]).forEach((v,i)=>walk(v,path+'|'+i));};Object.entries(VP_SCHEMA).forEach(([k,v])=>walk(v,k));return bad;});
 console.log('1 schema check:', chk.length?chk:'OK (all objects additionalProperties:false, required ⊆ properties)');
 // 2. Big photo scan
 const r2=await p.evaluate(async()=>{const cv=document.createElement('canvas');cv.width=4032;cv.height=3024;const x=cv.getContext('2d');for(let i=0;i<4000;i++){x.fillStyle='hsl('+(i%360)+',70%,50%)';x.fillRect(Math.random()*4032,Math.random()*3024,60,60);}
   const blob=await new Promise(r=>cv.toBlob(r,'image/jpeg',0.95));const f=new File([blob],'IMG.jpg',{type:'image/jpeg'});
   await doImg({target:{files:[f],value:''}});return{origKB:Math.round(blob.size/1024),cur:S.cur?{m:S.cur.merchant,a:S.cur.amount,d:S.cur.date,storedKB:Math.round(S.cur.b64.length*0.75/1024)}:null,err:S.error};});
 const sent=calls[calls.length-1]; const img=sent.messages[0].content[0];
 const dims=await p.evaluate(src=>new Promise(r=>{const i=new Image();i.onload=()=>r(i.width+'x'+i.height);i.src='data:image/jpeg;base64,'+src;}),img.source.data);
 const sdims=await p.evaluate(()=>new Promise(r=>{const i=new Image();i.onload=()=>r(i.width+'x'+i.height);i.src='data:image/jpeg;base64,'+S.cur.b64;}));
 console.log('2 photo original:',r2.origKB+'KB 4032x3024 → sent to Claude:',dims, Math.round(img.source.data.length*0.75/1024)+'KB', img.source.media_type,'| stored:',sdims,r2.cur.storedKB+'KB');
 console.log('  scan parsed:',JSON.stringify(r2.cur),'| schema sent:',!!(sent.output_config&&sent.output_config.format&&sent.output_config.format.type==='json_schema'),'| effort',sent.output_config.effort,'| error:',r2.err||'none');
 // 3. Safety net: schema rejected
 mode='rejectSchema'; calls=[];
 const r3=await p.evaluate(()=>callClaude([{role:'user',content:'x'}],1500,'email',VP_SCHEMA.email).then(t=>'OK '+t.slice(0,40)).catch(e=>'THROW '+e.message));
 console.log('3 schema rejected → retry minimal:',r3.slice(0,60),'| calls',calls.length,'| 2nd has format?',!!(calls[1]&&calls[1].output_config));
 console.log('page errors:',errs.length?errs:'none'); await br.close();
})();
