// Prueba del cliente Claude v5.95 con API simulada: python3 -m http.server 8765 --bind 127.0.0.1 && node tests/api_client_v595.js
const { chromium } = require('playwright');
(async () => {
  const b = await chromium.launch(); const p = await b.newPage(); const errs=[]; p.on('pageerror',e=>errs.push(e.message));
  await p.route('**/chart.umd.min.js', r => r.fulfill({body:'window.Chart=function(){return{destroy(){},update(){}}};', contentType:'application/javascript'}));
  let mode = 'ok'; let calls = []; let n529 = 0;
  await p.route('https://api.anthropic.com/v1/messages', async r => {
    const body = JSON.parse(r.request().postData()); const hdr = r.request().headers(); calls.push({body, beta: hdr['anthropic-beta']||null});
    const J = (st, obj, h={}) => r.fulfill({status: st, contentType:'application/json', headers:{'access-control-allow-origin':'*',...h}, body: JSON.stringify(obj)});
    if (mode==='ok') return J(200,{content:[{type:'thinking',thinking:''},{type:'text',text:'```json\n{"comercio":"OXXO","monto":45.5}\n```'}],stop_reason:'end_turn',usage:{input_tokens:10,output_tokens:5}});
    if (mode==='529') { if (n529++<2) return J(529,{error:{message:'Overloaded'}}); return J(200,{content:[{type:'text',text:'OK'}],stop_reason:'end_turn',usage:{}}); }
    if (mode==='refusal') return J(200,{content:[],stop_reason:'refusal',usage:{}});
    if (mode==='trunc') return J(200,{content:[{type:'text',text:'{"statement_txs":[{"a":1'}],stop_reason:'max_tokens',usage:{}});
    if (mode==='reject') { if (body.fallbacks) return J(400,{error:{message:'fallbacks: unknown field'}}); return J(200,{content:[{type:'text',text:'OK'}],stop_reason:'end_turn',usage:{}}); }
    if (mode==='bad') return J(401,{error:{message:'invalid x-api-key'}});
  });
  await p.goto('http://127.0.0.1:8765/index.html'); await p.evaluate(()=>{localStorage.clear();localStorage.setItem('vp_k','sk-test');}); await p.reload(); await p.waitForTimeout(800);
  const run = (m, fn) => { mode=m; calls=[]; n529=0; return p.evaluate(fn).catch(e=>'THROW '+e.message); };
  const R = async (label, m, fn) => { const v = await run(m, fn); console.log(label.padEnd(34), JSON.stringify(v).slice(0,140), '| calls', calls.length); return v; };
  await R('scan thinking+text', 'ok', async()=>{const t=await callClaude([{role:'user',content:'x'}],4000,'scan');return sj(t);});
  console.log('   scan body:', JSON.stringify({model:calls[0].body.model,effort:calls[0].body.output_config,thinking:calls[0].body.thinking,fallbacks:calls[0].body.fallbacks,max:calls[0].body.max_tokens,temp:calls[0].body.temperature,beta:calls[0].beta}));
  await R('email', 'ok', ()=>callClaude([{role:'user',content:'x'}],1500,'email'));
  console.log('   email body:', JSON.stringify({model:calls[0].body.model,effort:calls[0].body.output_config,thinking:calls[0].body.thinking,fallbacks:calls[0].body.fallbacks,beta:calls[0].beta}));
  await R('pdf', 'ok', ()=>callClaudePDF([{role:'user',content:'x'}],16000));
  console.log('   pdf body:', JSON.stringify({model:calls[0].body.model,effort:calls[0].body.output_config,max:calls[0].body.max_tokens,beta:calls[0].beta}));
  await R('529 x2 then ok (retries)', '529', ()=>callClaude([{role:'user',content:'x'}],200,'test'));
  await R('refusal', 'refusal', ()=>callClaude([{role:'user',content:'x'}],4000,'scan'));
  await R('pdf truncated', 'trunc', ()=>callClaudePDF([{role:'user',content:'x'}]));
  await R('400 on fallbacks -> minimal retry', 'reject', ()=>callClaude([{role:'user',content:'x'}],4000,'scan'));
  console.log('   2nd call has fallbacks/_min?', calls[1] && ('fallbacks' in calls[1].body), calls[1] && ('_min' in calls[1].body), 'beta', calls[1]&&calls[1].beta);
  await R('401 bad key (no retry)', 'bad', ()=>callClaude([{role:'user',content:'x'}],200,'test'));
  console.log('sj prose:', await p.evaluate(()=>JSON.stringify(sj('Aquí está: {"a":1} listo'))));
  console.log('page errors:', errs.length?errs:'none');
  await b.close();
})();
