#!/usr/bin/env python3
"""
fix_v597_gmail.py - Fase 1D del PLAN_MEJORAS_v6.md (Gmail)

1. Un correo se marca como procesado SOLO si se analizo con exito (antes un 401/429/error de Claude lo marcaba para siempre)
2. Token OAuth con expiracion: se renueva antes de importar si vencio; un 401 renueva y reintenta una vez;
   si TODAS las busquedas fallan se muestra el error real (antes "Sin emails nuevos")
3. Paginacion (nextPageToken, hasta 5 paginas x 100 por busqueda; antes maximo 50)
4. Cuerpo decodificado como UTF-8 (antes "Devolución" -> "DevoluciÃ³n")
5. Moneda detectada en el cuerpo (MX$/MXN/US$/USD/EUR), no solo por remitente
6. Fecha del encabezado del correo en recibos (antes: primera fecha del cuerpo, p.ej. "proxima facturacion");
   fecha de Claude validada (YYYY-MM-DD) o se usa la del encabezado
7. extractAmount: prioriza "total pagado / charged / grand total" sobre importe/monto; subtotal al final
8. "Registrar todo", aprobar individual y confirmar usan el perfil activo y una categoria valida del perfil
9. Cancelar la importacion detiene el proceso real (token de corrida)
+ Conversion EUR->MXN ademas de USD
"""
import re, sys

with open('index.html', 'r', encoding='utf-8') as f:
    c = f.read()
orig_len = len(c)


def rep(old, new, count=1, label=''):
    global c
    n = c.count(old)
    if n != count:
        print(f'FAIL [{label}]: esperaba {count}, encontre {n}. Aborto sin escribir.'); sys.exit(1)
    c = c.replace(old, new)
    print(f'OK   [{label}] x{count}')


# ---------------------------------------------------------------- 2. token con expiracion
rep("callback:(tok)=>{clearTimeout(_t);if(tok.error){rej(new Error(tok.error));return;}S.gmailToken=tok.access_token;res();}",
    "callback:(tok)=>{clearTimeout(_t);if(tok.error){rej(new Error(tok.error));return;}S.gmailToken=tok.access_token;"
    "S.gmailTokenExp=Date.now()+((parseInt(tok.expires_in)||3600)-120)*1000;res();}",
    label='token: guardar expiracion')

# ---------------------------------------------------------------- 3. busqueda paginada + 401
rep("async function gmailSearch(q){const r=await fetch('https://gmail.googleapis.com/gmail/v1/users/me/messages?q='+encodeURIComponent(q)+'&maxResults=50',{headers:{Authorization:'Bearer '+S.gmailToken}});"
    "if(!r.ok){if(r.status===401)S.gmailToken=null;throw new Error('Gmail '+r.status);}\nconst d=await r.json();return d.messages||[];}",
    "async function gmailSearch(q){let out=[];let pt='';for(let pg=0;pg<5;pg++){"
    "const r=await fetch('https://gmail.googleapis.com/gmail/v1/users/me/messages?q='+encodeURIComponent(q)+'&maxResults=100'+(pt?'&pageToken='+encodeURIComponent(pt):''),{headers:{Authorization:'Bearer '+S.gmailToken}});"
    "if(!r.ok){if(r.status===401)S.gmailToken=null;const _e=new Error('Gmail '+r.status);_e.status=r.status;throw _e;}"
    "const d=await r.json();out=out.concat(d.messages||[]);pt=d.nextPageToken||'';if(!pt)break;}return out;}\n"
    "async function _gmAuthRetry(fn){try{return await fn();}catch(e){if(e&&e.status===401){console.log('[VoucherPro] Gmail 401: renovando sesión');"
    "await getGmailToken();return await fn();}throw e;}}",
    label='busqueda paginada + reintento 401')

# ---------------------------------------------------------------- 1+4. fetch con r.ok y UTF-8
rep("async function gmailFetch(id){const r=await fetch('https://gmail.googleapis.com/gmail/v1/users/me/messages/'+id+'?format=full',{headers:{Authorization:'Bearer '+S.gmailToken}});const d=await r.json();",
    "function _b64utf8(x){const bin=atob(String(x).replace(/-/g,'+').replace(/_/g,'/'));try{return new TextDecoder('utf-8').decode(Uint8Array.from(bin,ch=>ch.charCodeAt(0)));}catch(_e){return bin;}}\n"
    "async function gmailFetch(id){const r=await fetch('https://gmail.googleapis.com/gmail/v1/users/me/messages/'+id+'?format=full',{headers:{Authorization:'Bearer '+S.gmailToken}});"
    "if(!r.ok){if(r.status===401)S.gmailToken=null;const _e=new Error('Gmail '+r.status+' al leer correo');_e.status=r.status;throw _e;}const d=await r.json();",
    label='gmailFetch: validar respuesta')
rep("txtBody+=atob(p.body.data.replace(/-/g,'+').replace(/_/g,'/'));", "txtBody+=_b64utf8(p.body.data);", label='UTF-8 texto')
rep("htmlBody+=atob(p.body.data.replace(/-/g,'+').replace(/_/g,'/')).replace(", "htmlBody+=_b64utf8(p.body.data).replace(", label='UTF-8 html')

# ---------------------------------------------------------------- 7. prioridad de montos
rep("const patterns=[/total\\s+pagado[\\s:$]*([0-9,]+\\.?\\d*)/i,/total\\s+amount[\\s:$]*([0-9,]+\\.?\\d*)/i,/amount\\s+due[\\s:$]*([0-9,]+\\.?\\d*)/i,/amount\\s+charged[\\s:$]*([0-9,]+\\.?\\d*)/i,/payment\\s+amount[\\s:$]*([0-9,]+\\.?\\d*)/i,/order\\s+total[\\s:$]*([0-9,]+\\.?\\d*)/i,/grand\\s+total[\\s:$]*([0-9,]+\\.?\\d*)/i,/importe[\\s:$]*([0-9,]+\\.?\\d*)/i,/monto[\\s:$]*([0-9,]+\\.?\\d*)/i,/subtotal[\\s:$]*([0-9,]+\\.?\\d*)/i,/cargo\\s+neto[\\s:$]*([0-9,]+\\.?\\d*)/i,/total[\\s:$]*([0-9,]+\\.?\\d*)\\s*mxn/i,/USD\\s+([0-9,]+\\.?\\d*)/i,/US\\$\\s*([0-9,]+\\.?\\d*)/i,/charged\\s+([0-9,]+\\.?\\d*)/i,/you\\s+(?:were|have been)\\s+charged\\s+(?:\\$\\s*)?([0-9,]+\\.?\\d*)/i,/(?:total|importe|subtotal)\\s+(?:mxn|usd|eur)\\s*\\$?\\s*([0-9,]+\\.?\\d*)/i,/\\b(?:mxn)\\s+([0-9,]+\\.\\d{2})/i,/\\$\\s*([0-9,]+\\.\\d{2})/];",
    "const patterns=[/total\\s+pagado[\\s:$]*([0-9,]+\\.?\\d*)/i,/amount\\s+charged[\\s:$]*([0-9,]+\\.?\\d*)/i,/you\\s+(?:were|have been)\\s+charged\\s+(?:\\$\\s*)?([0-9,]+\\.?\\d*)/i,/grand\\s+total[\\s:$]*([0-9,]+\\.?\\d*)/i,/order\\s+total[\\s:$]*([0-9,]+\\.?\\d*)/i,/total\\s+amount[\\s:$]*([0-9,]+\\.?\\d*)/i,/payment\\s+amount[\\s:$]*([0-9,]+\\.?\\d*)/i,/(?:total|importe)\\s+(?:mxn|usd|eur)\\s*\\$?\\s*([0-9,]+\\.?\\d*)/i,/total[\\s:$]*([0-9,]+\\.?\\d*)\\s*mxn/i,/cargo\\s+neto[\\s:$]*([0-9,]+\\.?\\d*)/i,/importe[\\s:$]*([0-9,]+\\.?\\d*)/i,/monto[\\s:$]*([0-9,]+\\.?\\d*)/i,/amount\\s+due[\\s:$]*([0-9,]+\\.?\\d*)/i,/charged\\s+([0-9,]+\\.?\\d*)/i,/US\\$\\s*([0-9,]+\\.?\\d*)/i,/USD\\s+([0-9,]+\\.?\\d*)/i,/\\b(?:mxn)\\s+([0-9,]+\\.\\d{2})/i,/subtotal\\s+(?:mxn|usd|eur)\\s*\\$?\\s*([0-9,]+\\.?\\d*)/i,/subtotal[\\s:$]*([0-9,]+\\.?\\d*)/i,/\\$\\s*([0-9,]+\\.\\d{2})/];",
    label='extractAmount prioridad')

# ---------------------------------------------------------------- FX con EUR
rep("async function fetchFXRate(date){try{const d=(date||td()).slice(0,10);const res=await fetch('https://api.frankfurter.app/'+d+'?from=USD&to=MXN');",
    "async function fetchFXRate(date,from){try{const d=(date||td()).slice(0,10);const res=await fetch('https://api.frankfurter.app/'+d+'?from='+(from||'USD')+'&to=MXN');",
    label='FX acepta moneda origen')

# ---------------------------------------------------------------- 5+6. recibos: moneda del cuerpo, fecha del encabezado, error de Claude se propaga
rep("const isForeign=fromL.includes('elevenlabs')||fromL.includes('stripe')||fromL.includes('paypal');",
    "const isForeign=fromL.includes('elevenlabs')||fromL.includes('stripe')||fromL.includes('paypal');"
    "const _bdy=em.body||'';const _hasMX=/MX\\$|\\bMXN\\b|pesos mexicanos/i.test(_bdy);const _hasUS=/US\\$|\\bUSD\\b/.test(_bdy);const _hasEU=/€|\\bEUR\\b/.test(_bdy);"
    "const _rCur=_hasMX&&!_hasUS?'MXN':(_hasUS&&!_hasMX?'USD':(_hasEU&&!_hasMX&&!_hasUS?'EUR':(isForeign?'USD':'MXN')));",
    label='recibo: moneda detectada en cuerpo')
rep("const qn=parseFloat((qa||'0').replace(/[^0-9.]/g,''));if(qn>0)finalAmt=qn;}catch(e){}}"
    "return{tipo:'cargo_real',merchant:rawMerchant,amount:finalAmt||0,currency:isForeign?'USD':'MXN',date:extractDate(em.body)||em.date,",
    "const qn=parseFloat((qa||'0').replace(/[^0-9.]/g,''));if(qn>0)finalAmt=qn;}catch(e){e._gmRetry=true;throw e;}}"
    "return{tipo:'cargo_real',merchant:rawMerchant,amount:finalAmt||0,currency:_rCur,date:em.date||extractDate(em.body),",
    label='recibo: fecha encabezado, moneda, error propagado')

# ---------------------------------------------------------------- 1+9+2. doGmailImport
rep("S.gmailImporting=true;S.gmailResults=[];S.gmailInfo='';localStorage.removeItem('vp_gmr');S.gmailStep='Conectando...';render();try{if(!S.gmailToken)await getGmailToken();",
    "S.gmailImporting=true;const _run=S._gmRun=(S._gmRun||0)+1;const _live=()=>_run===S._gmRun&&S.gmailImporting;"
    "S.gmailResults=[];S.gmailInfo='';localStorage.removeItem('vp_gmr');S.gmailStep='Conectando...';render();"
    "try{if(!S.gmailToken||Date.now()>(S.gmailTokenExp||0))await getGmailToken();",
    label='import: token de corrida + token vencido')
rep("let all=[];for(const q of queries){try{const m=await gmailSearch(q);all.push(...m);}\ncatch(e){console.warn('[Gmail] Query failed:',q,e);}}",
    "let all=[];let _qFail=0;let _qErr=null;for(const q of queries){if(!_live())return;try{const m=await _gmAuthRetry(()=>gmailSearch(q));all.push(...m);}\n"
    "catch(e){_qFail++;_qErr=e;console.warn('[Gmail] Query failed:',q,e);}}"
    "if(!_live())return;if(_qFail===queries.length)throw new Error('No se pudo consultar Gmail ('+((_qErr&&_qErr.message)||'error')+'). Vuelve a tocar Importar para reconectar.');",
    label='import: busquedas con 401 y error si todas fallan')
rep("const results=[];for(let i=0;i<newMsgs.length;i++){const msg=newMsgs[i];",
    "const results=[];const _newIds=[];let _failN=0;const _VT=['cargo_real','reembolso','otro','pedido_programado','cancelado'];for(let i=0;i<newMsgs.length;i++){if(!_live())return;const msg=newMsgs[i];",
    label='import: bucle cancelable')
rep("try{const em=await gmailFetch(msg.id);const p=await parseEmail(em);",
    "try{const em=await _gmAuthRetry(()=>gmailFetch(msg.id));const p=await parseEmail(em);if(!_live())return;",
    label='import: fetch con reintento 401')
rep("'amount:',p.amount);S.importedEmailIds.push(msg.id);",
    "'amount:',p.amount);if(_VT.indexOf(p.tipo)>=0){_newIds.push(msg.id);}else{_failN++;console.warn('[Gmail] Clasificación inválida, se reintentará:',msg.id,p.tipo);}",
    label='import: marcar solo si clasificacion valida')
rep("if(_cur==='USD'&&_amt>0){const _rate=await fetchFXRate(p.date||em.date);if(_rate){_origUSD=_amt;",
    "if(!/^\\d{4}-\\d{2}-\\d{2}$/.test(p.date||''))p.date=em.date;"
    "if((_cur==='USD'||_cur==='EUR')&&_amt>0){const _rate=await fetchFXRate(p.date||em.date,_cur);if(_rate){_origUSD=_cur==='USD'?_amt:null;",
    label='import: fecha validada + EUR')
rep("}catch(e){console.warn('[Gmail] Failed:',msg.id,e);}}\npersist();S.gmailResults=results;S.gmailStep='';const found=results.filter(r=>!r.skip).length;"
    "if(found===0)S.gmailInfo='Se revisaron '+newMsgs.length+' emails pero ninguno tiene un cargo reconocible.';}",
    "}catch(e){_failN++;console.warn('[Gmail] Failed:',msg.id,e);}}\nif(!_live())return;S.importedEmailIds.push(..._newIds);persist();S.gmailResults=results;S.gmailStep='';const found=results.filter(r=>!r.skip).length;"
    "if(found===0)S.gmailInfo='Se revisaron '+newMsgs.length+' emails pero ninguno tiene un cargo reconocible.';"
    "if(_failN)S.gmailInfo=(S.gmailInfo?S.gmailInfo+' ':'')+'⚠️ '+_failN+' correo(s) no se pudieron analizar; se reintentarán en la próxima importación.';}",
    label='import: reporte de fallidos')
rep("catch(err){S.error='Error Gmail: '+(err.message||'Intenta de nuevo.');console.error('[Gmail] Error:',err);}\nS.gmailImporting=false;render();}",
    "catch(err){if(_run===S._gmRun){S.error='Error Gmail: '+(err.message||'Intenta de nuevo.');}console.error('[Gmail] Error:',err);}\n"
    "if(_run!==S._gmRun)return;S.gmailImporting=false;render();}",
    label='import: errores de corrida cancelada se ignoran')
rep("document.getElementById('gmailCancelBtn')?.addEventListener('click',()=>{S.gmailImporting=false;",
    "document.getElementById('gmailCancelBtn')?.addEventListener('click',()=>{S._gmRun=(S._gmRun||0)+1;S.gmailImporting=false;",
    label='cancelar invalida la corrida')

# ---------------------------------------------------------------- 8. perfil activo y categoria valida
rep("entity:'personal',card:r.card", "entity:S.entity,card:r.card", count=3, label='registro usa perfil activo')
rep("category:r.category||'restaurantes'", "category:_gmCat(r.category)", count=3, label='categoria valida del perfil')
rep("function doConfirmGmail(){",
    "function _gmCat(cat){const cs=cats();if(cs.some(x=>x.id===cat))return cat;const m=mCat(cat||'',cs,S.entity);return cs.some(x=>x.id===m)?m:(cs[cs.length-1]||{}).id||'';}\n"
    "function doConfirmGmail(){",
    label='helper _gmCat')

# ---------------------------------------------------------------- version
m = re.search(r"APP_VERSION='v[\d.]+ · [^']+'", c)
c = c.replace(m.group(0), "APP_VERSION='v5.97 · 28 Nov 2026'", 1)
print('OK   [version] -> v5.97')

with open('index.html', 'w', encoding='utf-8') as f:
    f.write(c)
print(f'Escrito index.html: {orig_len:,} -> {len(c):,} bytes')
