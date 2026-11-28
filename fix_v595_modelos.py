#!/usr/bin/env python3
"""
fix_v595_modelos.py - Fase 2A/2B del PLAN_MEJORAS_v6.md (aprobado por Francisco 2026-11-28)

Modelos por tarea:
  - Escaneo de voucher      -> claude-sonnet-5-5  (effort low)
  - Estado de cuenta PDF    -> claude-sonnet-5-5  (effort medium)
  - Clasificacion de email  -> claude-haiku-5-5   (effort low, thinking desactivado)
  - Prueba de API key       -> claude-haiku-5-5

Cambios en la llamada a la API (prerrequisito para modelos 5.x):
  - Leer SOLO bloques type:'text' (en 5.x el primer bloque puede ser 'thinking' vacio)
  - Revisar stop_reason: 'refusal' y 'max_tokens' lanzan error claro (antes: JSON vacio silencioso)
  - Reintentos con backoff para 429/5xx/529 y errores de red, respetando retry-after
  - Timeout por tarea (AbortController) -> no mas spinner infinito
  - max_tokens ampliado (el razonamiento adaptativo consume tokens del mismo presupuesto)
  - Sin beta pdfs-2024-09-25 (PDF es GA); fallback de servidor ante 'refusal' en Sonnet 5.5
  - sj(): si no hay JSON limpio, extrae del primer '{' al ultimo '}'
"""
import re, sys

with open('index.html', 'r', encoding='utf-8') as f:
    c = f.read()
orig_len = len(c)


def rep(old, new, count=1, label=''):
    global c
    n = c.count(old)
    if n != count:
        print(f'FAIL [{label}]: esperaba {count}, encontre {n}. Aborto sin escribir.')
        sys.exit(1)
    c = c.replace(old, new)
    print(f'OK   [{label}] x{count}')


# ---------------------------------------------------------------- callClaude + callClaudePDF -> _claudeReq
start = c.find("async function callClaude(msgs,maxTok=1500){")
mid = c.find("async function callClaudePDF(msgs,maxTok=3000){", start)
end = c.find("const fS=n=>", mid)
if min(start, mid, end) < 0:
    print('FAIL [callClaude]: no encontre las funciones. Aborto.'); sys.exit(1)
old_block = c[start:end]
if old_block.count("claude-sonnet-4-20250514") != 2 or "d.content?.[0]?.text" not in old_block:
    print('FAIL [callClaude]: forma inesperada. Aborto.'); sys.exit(1)

NEW_BLOCK = (
    "const VP_AI={"
    "scan:{model:'claude-sonnet-5-5',effort:'low',timeout:90000,fallback:true},"
    "pdf:{model:'claude-sonnet-5-5',effort:'medium',timeout:300000,fallback:true},"
    "email:{model:'claude-haiku-5-5',effort:'low',timeout:60000,noThink:true},"
    "test:{model:'claude-haiku-5-5',effort:'low',timeout:30000,noThink:true}};\n"
    "async function _claudeReq(task,msgs,maxTok){const cfg=VP_AI[task]||VP_AI.scan;"
    "const body={model:cfg.model,max_tokens:maxTok,messages:msgs,output_config:{effort:cfg.effort}};"
    "if(cfg.noThink)body.thinking={type:'disabled'};"
    "const headers={'Content-Type':'application/json','x-api-key':S.apiKey,'anthropic-version':'2023-06-01','anthropic-dangerous-direct-browser-access':'true'};"
    "if(cfg.fallback){headers['anthropic-beta']='server-side-fallback-2026-07-01';body.fallbacks='default';}"
    "const RETRY=[429,500,502,503,504,529];let lastErr=null;"
    "for(let attempt=0;attempt<3;attempt++){"
    "if(attempt>0){const wait=lastErr&&lastErr._retryAfter?Math.min(lastErr._retryAfter*1000,20000):[0,1500,4000][attempt];"
    "console.log('[VoucherPro] Claude '+task+': reintento '+attempt+' en '+wait+'ms ('+(lastErr&&lastErr.message)+')');await new Promise(r=>setTimeout(r,wait));}"
    "const ac=new AbortController();const tmo=setTimeout(()=>ac.abort(),cfg.timeout);let r;"
    "try{r=await fetch('https://api.anthropic.com/v1/messages',{method:'POST',headers:headers,body:JSON.stringify(body,(k,v)=>k==='_min'?undefined:v),signal:ac.signal});}"
    "catch(ne){clearTimeout(tmo);lastErr=new Error(ne.name==='AbortError'?'Claude tardó demasiado en responder ('+Math.round(cfg.timeout/1000)+'s). Intenta de nuevo.':'Sin conexión con Claude: '+ne.message);"
    "if(ne.name==='AbortError')throw lastErr;continue;}"
    "clearTimeout(tmo);"
    "if(!r.ok){const e=await r.json().catch(()=>({}));const msg=e.error?.message||'HTTP '+r.status;"
    "if(r.status===402||(r.status===400&&msg.toLowerCase().includes('credit'))){S.lowCredit=true;}"
    "const err=new Error(r.status===529?'Claude está saturado en este momento. Intenta en unos minutos.':msg);err.status=r.status;"
    "const ra=parseFloat(r.headers.get('retry-after')||'');if(!isNaN(ra))err._retryAfter=ra;"
    "if(RETRY.indexOf(r.status)>=0){lastErr=err;continue;}"
    # Red de seguridad: si la API rechaza un parametro opcional (400), reintentar una vez con cuerpo minimo
    "if(r.status===400&&!body._min&&/fallback|thinking|output_config|effort|beta/i.test(msg)){console.warn('[VoucherPro] Claude '+task+': parametro rechazado, reintento minimo: '+msg);"
    "delete body.fallbacks;delete body.thinking;delete body.output_config;delete headers['anthropic-beta'];body._min=1;lastErr=err;attempt--;continue;}"
    "throw err;}"
    "const d=await r.json();"
    "S.sessionTokens=(S.sessionTokens||0)+(d.usage?.input_tokens||0)+(d.usage?.output_tokens||0);"
    "if(d.stop_reason==='refusal')throw new Error('Claude no pudo procesar esta solicitud (rechazo de seguridad). Intenta con otra imagen o documento.');"
    "const txt=(d.content||[]).filter(b=>b&&b.type==='text').map(b=>b.text||'').join('');"
    "if(d.stop_reason==='max_tokens'){console.warn('[VoucherPro] Claude '+task+': respuesta truncada por max_tokens='+maxTok);"
    "if(task==='pdf'||!txt)throw new Error('La respuesta de Claude se cortó (documento muy largo). Intenta de nuevo o divide el PDF.');}"
    "return txt;}"
    "throw lastErr||new Error('No se pudo contactar a Claude.');}\n"
    "async function callClaude(msgs,maxTok=1500,task='scan'){return _claudeReq(task,msgs,maxTok);}\n"
    "async function callClaudePDF(msgs,maxTok=16000){return _claudeReq('pdf',msgs,maxTok);}\n"
)
c = c[:start] + NEW_BLOCK + c[end:]
print('OK   [callClaude/callClaudePDF -> _claudeReq]')

# ---------------------------------------------------------------- call sites: tarea + max_tokens
rep("await callClaude([{role:'user',content:'Responde solo: OK'}],20);",
    "await callClaude([{role:'user',content:'Responde solo: OK'}],200,'test');", label='prueba de API key -> Haiku')
rep("{type:'text',text:pass1}]},],1500);", "{type:'text',text:pass1}]},],4000,'scan');", label='voucher pasada 1')
rep("{type:'text',text:pass2}]},],500);", "{type:'text',text:pass2}]},],2000,'scan');", label='voucher pasada 2')
rep("{type:'text',text:pdfPrompt}]}],8000);", "{type:'text',text:pdfPrompt}]}],16000);", label='PDF max_tokens 16000')
rep("responde: 0.\\n\\n'+cSnippet}]}],80);", "responde: 0.\\n\\n'+cSnippet}]}],200,'email');", label='email monto -> Haiku')
rep("{type:'text',text:p}]}],600);const res=sj(raw);", "{type:'text',text:p}]}],1500,'email');const res=sj(raw);", label='email clasificacion -> Haiku')

# ---------------------------------------------------------------- sj(): respaldo { ... }
rep("const sj=s=>{try{const m=(s||'').match(/```(?:json)?\\s*\\n?([\\s\\S]*?)```/);return JSON.parse(m?m[1].trim():(s||'').replace(/```json|```/g,'').trim())||{};}catch{return{};}};",
    "const sj=s=>{try{const m=(s||'').match(/```(?:json)?\\s*\\n?([\\s\\S]*?)```/);return JSON.parse(m?m[1].trim():(s||'').replace(/```json|```/g,'').trim())||{};}"
    "catch{try{const a=(s||'').indexOf('{'),b=(s||'').lastIndexOf('}');if(a>=0&&b>a)return JSON.parse(s.slice(a,b+1))||{};}catch(_e){}return{};}};",
    label='sj respaldo {..}')

# ---------------------------------------------------------------- texto informativo en Config
rep("🤖 Motor:Claude claude-sonnet-4-20250514</p>",
    "🤖 Motor:Sonnet 5.5 (vouchers y estados de cuenta) · Haiku 5.5 (correos)</p>", label='texto motor en Config')

if 'claude-sonnet-4' in c:
    print('FAIL: quedan referencias a claude-sonnet-4. Aborto.'); sys.exit(1)

m = re.search(r"APP_VERSION='v[\d.]+ · [^']+'", c)
c = c.replace(m.group(0), "APP_VERSION='v5.95 · 28 Nov 2026'", 1)
print('OK   [version] -> v5.95')

with open('index.html', 'w', encoding='utf-8') as f:
    f.write(c)
print(f'Escrito index.html: {orig_len:,} -> {len(c):,} bytes')
