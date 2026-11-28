#!/usr/bin/env python3
"""
fix_v600_eficiencia.py - Resto de Fase 2 del PLAN_MEJORAS_v6.md (eficiencia)

1. Structured outputs (output_config.format json_schema) en escaneo, estado de cuenta y clasificacion de correo:
   Claude devuelve JSON valido garantizado -> se acaban los resultados vacios por JSON mal formado.
   Red de seguridad: si la API rechazara el esquema, se reintenta sin el (prompt original + sj()).
2. Escaneo: se envia a Claude una version redimensionada (lado mayor 1568px, JPEG q0.85) en vez de la foto
   original del iPhone (varios MB, riesgo de rechazo por limite de 5MB). La imagen guardada pasa de 480px q0.35
   (ilegible) a 720px q0.5 en escala de grises.
3. Gmail: busquedas y analisis en paralelo (4 a la vez) -> importaciones de minutos a segundos.
   La renovacion de sesion se comparte entre tareas paralelas (un solo popup).
4. Estado de cuenta: a Claude solo se envian registros pendientes de los ultimos 120 dias.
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


# ---------------------------------------------------------------- 1. Structured outputs
SCHEMAS = (
    "const _S=(props,req)=>({type:'object',properties:props,required:req,additionalProperties:false});"
    "const _str={type:'string'},_num={type:'number'},_int={type:'integer'};"
    "const _nul=t=>({anyOf:[t,{type:'null'}]});"
    "const VP_SCHEMA={"
    "scan:_S({terminal:_str,merchant_name:_str,amount_number:_num,currency:_str,date_iso:_str,time_hhmm:_str,card_last4:_nul(_str),card_brand:_str,card_label:_str,"
    "transaction_type:{type:'string',enum:['COMPRA','DEVOLUCION','REEMBOLSO']},rfc:_nul(_str),cfdi_folio:_nul(_str),authorization_code:_nul(_str),reference:_nul(_str),"
    "msi:_nul(_int),status:_str,category_guess:_str},"
    "['merchant_name','amount_number','currency','date_iso','time_hhmm','card_brand','card_label','transaction_type','msi','status','category_guess']),"
    "pdf:_S({card_name:_str,cut_date:_str,total_balance:_num,currency:_str,"
    "statement_txs:{type:'array',items:_S({merchant:_str,amount:_num,date:_str,currency:_nul(_str),matched_id:_nul(_str),status:{type:'string',enum:['matched','unrecognized','credit']}},['merchant','amount','date','matched_id','status'])},"
    "msi_charges:{type:'array',items:_S({merchant:_str,amount:_num,installments:_int,monthly_amount:_num,date:_str,current_installment:_nul(_int)},['merchant','amount','installments','monthly_amount','date','current_installment'])},"
    "summary:_str},['card_name','cut_date','total_balance','currency','statement_txs','msi_charges','summary']),"
    "email:_S({tipo:{type:'string',enum:['cargo_real','reembolso','otro']},merchant:_str,amount:_num,currency:{type:'string',enum:['MXN','USD','EUR']},date:_str,"
    "category:{type:'string',enum:['restaurantes','supermercado','entretenimiento','suscripciones','tecnologia','otro']}},['tipo','merchant','amount','currency','date','category'])};\n"
)
rep("const VP_AI={", SCHEMAS + "const VP_AI={", label='esquemas JSON (scan/pdf/email)')
rep("async function _claudeReq(task,msgs,maxTok){", "async function _claudeReq(task,msgs,maxTok,schema){", label='_claudeReq acepta esquema')
rep("const body={model:cfg.model,max_tokens:maxTok,messages:msgs,output_config:{effort:cfg.effort}};",
    "const body={model:cfg.model,max_tokens:maxTok,messages:msgs,output_config:{effort:cfg.effort}};"
    "if(schema)body.output_config.format={type:'json_schema',schema:schema};",
    label='output_config.format')
rep("/fallback|thinking|output_config|effort|beta/i", "/fallback|thinking|output_config|effort|beta|schema|format/i", label='red de seguridad incluye esquema')
rep("async function callClaude(msgs,maxTok=1500,task='scan'){return _claudeReq(task,msgs,maxTok);}",
    "async function callClaude(msgs,maxTok=1500,task='scan',schema){return _claudeReq(task,msgs,maxTok,schema);}",
    label='callClaude pasa esquema')
rep("async function callClaudePDF(msgs,maxTok=16000){return _claudeReq('pdf',msgs,maxTok);}",
    "async function callClaudePDF(msgs,maxTok=16000){return _claudeReq('pdf',msgs,maxTok,VP_SCHEMA.pdf);}",
    label='PDF con esquema')
rep("{type:'text',text:p}]}],1500,'email');const res=sj(raw);",
    "{type:'text',text:p}]}],1500,'email',VP_SCHEMA.email);const res=sj(raw);",
    label='email con esquema')

# ---------------------------------------------------------------- 2. Imagen para la API + imagen guardada legible
rep("{type:'text',text:pass1}]},],4000,'scan');", "{type:'text',text:pass1}]},],4000,'scan',VP_SCHEMA.scan);", label='scan con esquema')
rep("const rawData=await b64(f);const{data,mime:compMime}=await compressImage(rawData,f.type||'image/jpeg');",
    "const rawData0=await b64(f);const{data,mime:compMime}=await compressImage(rawData0,f.type||'image/jpeg');"
    "const _api=await resizeForAPI(rawData0,f.type||'image/jpeg');const rawData=_api.data;const _apiMime=_api.mime;",
    label='scan: version redimensionada para la API')
rep("source:{type:'base64',media_type:f.type||'image/jpeg',data:rawData}}", "source:{type:'base64',media_type:_apiMime,data:rawData}}",
    count=2, label='scan: media_type de la version redimensionada')
rep("function compressImage(base64,mimeType){return new Promise(res=>{const img=new Image();img.onload=function(){const MAX_W=480;",
    "function resizeForAPI(base64,mimeType){return new Promise(res=>{const img=new Image();img.onload=function(){const M=1568;"
    "const s=Math.min(1,M/Math.max(img.width,img.height));const w=Math.round(img.width*s),h=Math.round(img.height*s);"
    "const cv=document.createElement('canvas');cv.width=w;cv.height=h;cv.getContext('2d').drawImage(img,0,0,w,h);"
    "const out=cv.toDataURL('image/jpeg',0.85).split(',')[1];console.log('[VoucherPro] Imagen API: '+img.width+'x'+img.height+' → '+w+'x'+h+' ('+Math.round(out.length*0.75/1024)+'KB)');"
    "res({data:out,mime:'image/jpeg'});};img.onerror=()=>res({data:base64,mime:mimeType||'image/jpeg'});img.src='data:'+mimeType+';base64,'+base64;});}\n"
    "function compressImage(base64,mimeType){return new Promise(res=>{const img=new Image();img.onload=function(){const MAX_W=720;",
    label='resizeForAPI + imagen guardada 720px')
rep("const compressed=canvas.toDataURL('image/jpeg',0.35);", "const compressed=canvas.toDataURL('image/jpeg',0.5);", label='imagen guardada q0.5')

# ---------------------------------------------------------------- 3. Gmail en paralelo
rep("async function _gmAuthRetry(fn){try{return await fn();}catch(e){if(e&&e.status===401){console.log('[VoucherPro] Gmail 401: renovando sesión');await getGmailToken();return await fn();}throw e;}}",
    "async function _pool(items,n,fn){let k=0;const w=async()=>{while(k<items.length){const i=k++;await fn(items[i],i);}};await Promise.all(Array.from({length:Math.min(n,items.length)},w));}\n"
    "async function _gmAuthRetry(fn){try{return await fn();}catch(e){if(e&&e.status===401){console.log('[VoucherPro] Gmail 401: renovando sesión');"
    "if(!S._gmAuthP)S._gmAuthP=getGmailToken().finally(()=>{S._gmAuthP=null;});await S._gmAuthP;return await fn();}throw e;}}",
    label='pool de concurrencia + renovacion compartida')
rep("for(const q of queries){if(!_live())return;try{const m=await _gmAuthRetry(()=>gmailSearch(q));all.push(...m);}\ncatch(e){_qFail++;_qErr=e;console.warn('[Gmail] Query failed:',q,e);}}",
    "await _pool(queries,4,async(q)=>{if(!_live())return;try{const m=await _gmAuthRetry(()=>gmailSearch(q));all.push(...m);}\ncatch(e){_qFail++;_qErr=e;console.warn('[Gmail] Query failed:',q,e);}});",
    label='busquedas en paralelo')
a = c.find("for(let i=0;i<newMsgs.length;i++){if(!_live())return;const msg=newMsgs[i];S.gmailStep='Analizando '+(i+1)+' de '+newMsgs.length+'...';render();try{")
tail = "}catch(e){_failN++;console.warn('[Gmail] Failed:',msg.id,e);}}"
b = c.find(tail, a)
if a < 0 or b < 0:
    print('FAIL [analisis paralelo]: bucle no encontrado'); sys.exit(1)
head = "for(let i=0;i<newMsgs.length;i++){if(!_live())return;const msg=newMsgs[i];S.gmailStep='Analizando '+(i+1)+' de '+newMsgs.length+'...';render();try{"
body = c[a + len(head):b]
if body.count('results.push(') != 2 or 'continue' in body or 'break' in body:
    print('FAIL [analisis paralelo]: cuerpo inesperado'); sys.exit(1)
body = body.replace('results.push(', '_res.push(')
new_loop = ("const _slots=new Array(newMsgs.length);let _done=0;S.gmailStep='Analizando 0 de '+newMsgs.length+'...';render();"
            "await _pool(newMsgs,4,async(msg,i)=>{if(!_live())return;const _res={push:x=>{_slots[i]=x;}};try{"
            + body +
            "}catch(e){_failN++;console.warn('[Gmail] Failed:',msg.id,e);}_done++;if(_live()){S.gmailStep='Analizando '+_done+' de '+newMsgs.length+'...';render();}});"
            "_slots.forEach(x=>{if(x)results.push(x);});")
c = c[:a] + new_loop + c[b + len(tail):]
print('OK   [analisis de correos en paralelo (4)]')

# ---------------------------------------------------------------- 4. PDF: solo pendientes recientes en el prompt
rep("const pend=S.txs.filter(t=>t.entity===S.entity&&['captured','resolved'].indexOf(t.lifecycle||'captured')>=0);",
    "const _p120=localISO(new Date(Date.now()-120*864e5));const pend=S.txs.filter(t=>t.entity===S.entity&&['captured','resolved'].indexOf(t.lifecycle||'captured')>=0&&(!t.date||t.date>=_p120));",
    label='PDF: pendientes de 120 dias')

# ---------------------------------------------------------------- version
m = re.search(r"APP_VERSION='v[\d.]+ · [^']+'", c)
c = c.replace(m.group(0), "APP_VERSION='v6.0 · 28 Nov 2026'", 1)
print('OK   [version] -> v6.0')

with open('index.html', 'w', encoding='utf-8') as f:
    f.write(c)
print(f'Escrito index.html: {orig_len:,} -> {len(c):,} bytes')
