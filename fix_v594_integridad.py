#!/usr/bin/env python3
"""
fix_v594_integridad.py - Fase 0 del PLAN_MEJORAS_v6.md (hotfix de integridad)

0.1 Respaldo JSON completo (exportar / restaurar todas las llaves vp_*)
0.2 loadState: cargar TODAS las llaves antes de cualquier persist(); guard S._loaded
0.3 XSS: esc() en campos que vienen de Claude / email / PDF + CSP defensiva
0.4 Fechas en hora local (CDMX) en vez de UTC: localISO(), pDate(), td/cm/pm
0.5 processRecurring: sin duplicado cuando la plantilla es del periodo actual;
    instancias sin imagen ni vinculos de conciliacion; plantillas canceladas no generan

Cada reemplazo verifica el numero exacto de ocurrencias; si algo no coincide, aborta sin escribir.
"""
import re, sys

with open('index.html', 'r', encoding='utf-8') as f:
    c = f.read()
orig_len = len(c)


def rep(old, new, count=1, label=''):
    global c
    n = c.count(old)
    if n != count:
        print(f'FAIL [{label}]: esperaba {count} ocurrencia(s), encontre {n}. Aborto sin escribir.')
        sys.exit(1)
    c = c.replace(old, new)
    print(f'OK   [{label}] x{count}')


# ---------------------------------------------------------------- 0.4 fechas
rep("const td=()=>new Date().toISOString().slice(0,10);",
    "const localISO=(d)=>{d=d||new Date();return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');};"
    "const pDate=(s)=>{const m=/^(\\d{4})-(\\d{2})-(\\d{2})/.exec(s||'');return m?new Date(+m[1],+m[2]-1,+m[3]):new Date(s);};"
    "const td=()=>localISO();",
    label='0.4 td + helpers localISO/pDate')
rep("const cm=()=>new Date().toISOString().slice(0,7);",
    "const cm=()=>localISO().slice(0,7);", label='0.4 cm')
rep("const pm=()=>{const d=new Date();d.setMonth(d.getMonth()-1);return d.toISOString().slice(0,7);};",
    "const pm=()=>{const d=new Date();d.setDate(1);d.setMonth(d.getMonth()-1);return localISO(d).slice(0,7);};",
    label='0.4 pm (sin desborde dia 31)')
rep("new Date().toISOString().slice(0,10)", "localISO()", count=4, label='0.4 fechas por defecto')
rep("_cmt.startDate=_eff.toISOString().slice(0,10);", "_cmt.startDate=localISO(_eff);", label='0.4 MSI startDate edit')
rep("const _effStr=_eff.toISOString().slice(0,10);", "const _effStr=localISO(_eff);", label='0.4 MSI startDate alta')

# ---------------------------------------------------------------- 0.5 processRecurring
OLD_PR_START = c.find("function processRecurring(){")
OLD_PR_END = c.find("\nasync function callClaude(", OLD_PR_START)
if OLD_PR_START < 0 or OLD_PR_END < 0:
    print('FAIL [0.5]: no encontre processRecurring. Aborto.'); sys.exit(1)
old_pr = c[OLD_PR_START:OLD_PR_END]
if "const thisMonth=now.toISOString().slice(0,7)" not in old_pr:
    print('FAIL [0.5]: processRecurring no tiene la forma esperada. Aborto.'); sys.exit(1)
NEW_PR = (
    "function processRecurring(){const now=new Date();const thisMonth=localISO(now).slice(0,7);const thisYear=String(now.getFullYear());"
    "const curMonthNum=now.getMonth();"
    "const recurring=S.txs.filter(t=>t.isRecurring&&!t.isRecurringInstance&&t.lifecycle!=='cancelled');"
    "let _nNew=0;recurring.forEach(tmpl=>{const _period=tmpl.recurringPeriod||'monthly';const _td=pDate(tmpl.date);if(isNaN(_td))return;"
    "const _tds=String(tmpl.date||'');"
    "const _same=t=>t.id!==tmpl.id&&t.merchant===tmpl.merchant&&t.card===tmpl.card&&Math.abs(parseFloat(t.amount||0)-parseFloat(tmpl.amount||0))<0.01;"
    "if(_period==='annual'){if(_td.getMonth()!==curMonthNum)return;if(_tds.slice(0,4)>=thisYear)return;"
    "if(S.txs.some(t=>_same(t)&&t.date?.startsWith(thisYear)))return;}"
    "else{if(_tds.slice(0,7)>=thisMonth)return;"
    "if(S.txs.some(t=>_same(t)&&t.date?.startsWith(thisMonth)))return;}"
    "const _tday=_td.getDate();const _lastDay=new Date(now.getFullYear(),now.getMonth()+1,0).getDate();"
    "const day=String(Math.min(_tday,_lastDay)).padStart(2,'0');const newDate=thisMonth+'-'+day;"
    "const newTx=Object.assign({},tmpl,{id:'r_'+Date.now()+'_'+Math.random().toString(36).slice(2),date:newDate,status:'pending',lifecycle:'captured',createdAt:now.toISOString(),isRecurringInstance:true});"
    "['b64','mime','scanRaw','statementRef','reconciledAt','_fsmTouched','_legacyReconciled','paidAt','disputeDate','disputeNotes'].forEach(k=>{delete newTx[k];});"
    "S.txs.unshift(newTx);_nNew++;});"
    "if(_nNew){console.log('[VoucherPro] processRecurring: '+_nNew+' instancia(s) creada(s)');try{persist();}catch(_e){}}}"
)
c = c[:OLD_PR_START] + NEW_PR + c[OLD_PR_END:]
print('OK   [0.5 processRecurring reescrito]')

# ---------------------------------------------------------------- 0.2 orden de carga + guard
rep("S.entity=localStorage.getItem('vp_en')||'personal';function migrateCards(",
    "S.entity=localStorage.getItem('vp_en')||'personal';"
    # v5.94: estas llaves se leian DESPUES del persist() global de v5.61 y se sobrescribian con vacio en cada arranque
    "try{const _msic0=localStorage.getItem('vp_msic');if(_msic0)S.msiCommitments=JSON.parse(_msic0);}catch(e){}"
    "try{const _bg0=localStorage.getItem('vp_bg');if(_bg0)S.budgets=JSON.parse(_bg0);}catch(e){}"
    "try{const _dd0=localStorage.getItem('vp_dd');if(_dd0)S.dismissedDupes=JSON.parse(_dd0);}catch(e){}"
    "try{const _gmr0=localStorage.getItem('vp_gmr');if(_gmr0){const _g0=JSON.parse(_gmr0);if(_g0&&_g0.length>0)S.gmailResults=_g0;}}catch(e){}"
    "try{const _rc0=localStorage.getItem('vp_recon');if(_rc0)S.reconRes=JSON.parse(_rc0);}catch(e){}"
    "S.hFilter=localStorage.getItem('vp_hf')||'all';S.histMonth=localStorage.getItem('vp_hm')||'';S.histSearch=localStorage.getItem('vp_hs')||'';"
    "try{const _fl0=localStorage.getItem('vp_fl');if(_fl0)S.frictionLog=JSON.parse(_fl0);}catch(e){}"
    "S._loaded=true;"
    "function migrateCards(",
    label='0.2 carga temprana de llaves + S._loaded')
rep("function persist(){const _save=",
    "function persist(){if(!S._loaded){console.warn('[VoucherPro] persist() bloqueado: el estado no se cargo completo');return;}const _save=",
    label='0.2 guard en persist')

# ---------------------------------------------------------------- 0.3 XSS: esc() en render
rep("'+esc(r.app||'')+' · '+(r.date||'')+(r.time?' '+r.time:'')+'",
    "'+esc(r.app||'')+' · '+esc(r.date||'')+(r.time?' '+esc(r.time):'')+'", label='0.3 rGmail fecha/hora')
rep("margin-left:8px\">'+r.tipo+'</span>", "margin-left:8px\">'+esc(r.tipo)+'</span>", label='0.3 rGmail tipo')
rep("value=\"'+(r.amount||'')+'\"", "value=\"'+esc(r.amount||'')+'\"", label='0.3 gd_amount')
rep("cdsList.map(c=>'<option value=\"'+c+'\"'+(r.card===c?' selected':'')+'>'+c+'</option>')",
    "cdsList.map(c=>'<option value=\"'+esc(c)+'\"'+(r.card===c?' selected':'')+'>'+esc(c)+'</option>')", label='0.3 gd tarjetas')
rep("(r.category===c.id?' selected':'')+'>'+c.ic+' '+c.n+'</option>'",
    "(r.category===c.id?' selected':'')+'>'+esc(c.ic)+' '+esc(c.n)+'</option>'", label='0.3 gd categorias')
rep("'+h(t.card)+'· '+t.date+'</p>", "'+h(t.card)+'· '+esc(t.date)+'</p>", label='0.3 dash fila fecha')
rep("color:var(--tx2)\">'+t.date+'· '+fS(t.amount)+(t.currency", "color:var(--tx2)\">'+esc(t.date)+'· '+fS(t.amount)+esc(t.currency", label='0.3 recon no-reconocido')
rep("color:var(--tx2)\">'+t.date+'</p></div>", "color:var(--tx2)\">'+esc(t.date)+'</p></div>", label='0.3 recon matched')
rep("color:var(--tx2)\">'+t.date+' &middot; cr&eacute;dito", "color:var(--tx2)\">'+esc(t.date)+' &middot; cr&eacute;dito", label='0.3 recon credito')
rep("color:var(--tx2)\">'+m.date+' · Total: '", "color:var(--tx2)\">'+esc(m.date)+' · Total: '", label='0.3 recon MSI fecha')
rep("(m.current_installment?'Mes '+m.current_installment+' de '+m.installments+' &middot; ':'')",
    "(m.current_installment?'Mes '+esc(m.current_installment)+' de '+esc(m.installments)+' &middot; ':'')", label='0.3 recon MSI parcialidad')
rep("'<div class=\"txs\">'+esc(t.card)+'· '+t.date+(t.time?' '+t.time:'')+'</div>'+(t.msi?'<div class=\"txm\">📅 '+t.msi+'MSI",
    "'<div class=\"txs\">'+esc(t.card)+'· '+esc(t.date)+(t.time?' '+esc(t.time):'')+'</div>'+(t.msi?'<div class=\"txm\">📅 '+esc(t.msi)+'MSI",
    label='0.3 rTxRow fecha/hora/msi')
rep("(t.currency!=='MXN'?t.currency+' ':'')+fS(t.amount)+'</div>'+(t.currency!=='MXN'?'<div class=\"cu\">'+t.currency+'</div>':'')",
    "(t.currency!=='MXN'?esc(t.currency)+' ':'')+fS(t.amount)+'</div>'+(t.currency!=='MXN'?'<div class=\"cu\">'+esc(t.currency)+'</div>':'')",
    label='0.3 rTxRow moneda')
rep("color:#6366f1\">'+t.msi+' MSI</span>", "color:#6366f1\">'+esc(t.msi)+' MSI</span>", label='0.3 detalle MSI')
rep("Corte: '+s.cutDate+' · Subido:", "Corte: '+esc(s.cutDate)+' · Subido:", label='0.3 stmtCard corte')
rep("font-size:13px\">'+(r.cut_date||'N/A')+'</p>", "font-size:13px\">'+esc(r.cut_date||'N/A')+'</p>", label='0.3 reconResult corte')
rep("id=\"te_amt\"value=\"'+(t.amount||'')+'\"", "id=\"te_amt\"value=\"'+esc(t.amount||'')+'\"", label='0.3 edit monto')
rep("id=\"te_date\"value=\"'+(t.date||'')+'\"", "id=\"te_date\"value=\"'+esc(t.date||'')+'\"", label='0.3 edit fecha')
rep("id=\"te_time\"value=\"'+(t.time||'')+'\"", "id=\"te_time\"value=\"'+esc(t.time||'')+'\"", label='0.3 edit hora')
rep("id=\"r_amt\"value=\"${t.amount||''}\"", "id=\"r_amt\"value=\"${esc(t.amount||'')}\"", label='0.3 review monto')
rep("id=\"r_date\"value=\"${t.date||''}\"", "id=\"r_date\"value=\"${esc(t.date||'')}\"", label='0.3 review fecha')
rep("id=\"r_time\"value=\"${t.time||''}\"", "id=\"r_time\"value=\"${esc(t.time||'')}\"", label='0.3 review hora')
rep("${esc(t.card)}· ${t.date}</p>", "${esc(t.card)}· ${esc(t.date)}</p>", label='0.3 disputas fecha')
rep("Disputado el ${t.disputeDate||t.date}</p>", "Disputado el ${esc(t.disputeDate||t.date)}</p>", label='0.3 disputas fecha disputa')
rep("${esc(t.card)}· ${t.msi}MSI</p>", "${esc(t.card)}· ${esc(t.msi)}MSI</p>", label='0.3 MSI card')
rep("${rem}meses restantes de ${t.msi}</p>", "${rem}meses restantes de ${esc(t.msi)}</p>", label='0.3 MSI restantes')

# ---------------------------------------------------------------- 0.3 CSP defensiva
CSP = ("<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'self'; "
       "script-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com https://accounts.google.com; "
       "style-src 'self' 'unsafe-inline' https://accounts.google.com; "
       "img-src 'self' data: blob:; font-src 'self' data:; "
       "connect-src 'self' https://api.anthropic.com https://gmail.googleapis.com https://www.googleapis.com https://accounts.google.com https://oauth2.googleapis.com https://api.frankfurter.app; "
       "frame-src https://accounts.google.com; object-src 'none'; base-uri 'self'; form-action 'none'\">")
rep('<meta name="theme-color" content="#09090f">',
    '<meta name="theme-color" content="#09090f">' + CSP, label='0.3 CSP meta')
# Registrar violaciones CSP en el log de diagnostico (vp_log) para detectar bloqueos legitimos en el iPhone
rep("window.__vpLog=_vpLogBuf;",
    "window.__vpLog=_vpLogBuf;document.addEventListener('securitypolicyviolation',function(ev){console.log('[VoucherPro] CSP bloqueo: '+ev.violatedDirective+' '+(ev.blockedURI||''));});",
    label='0.3 log de violaciones CSP')

# ---------------------------------------------------------------- 0.1 Respaldo JSON completo
rep("<button id=\"exportBtn\"class=\"btn bs\"style=\"margin-bottom:8px\">📥 Exportar CSV completo</button>",
    "<button id=\"jsonExportBtn\"class=\"btn bp\"style=\"margin-bottom:8px\">🛟 Respaldo completo (JSON)</button>"
    "<button id=\"jsonImportBtn\"class=\"btn bs\"style=\"margin-bottom:8px\">♻️ Restaurar respaldo JSON</button>"
    "<input type=\"file\"id=\"jsonImportIn\"accept=\".json,application/json\"class=\"hidden\">"
    "<p style=\"font-size:10px;color:var(--tx3);margin:0 0 10px\">El respaldo JSON guarda TODO (transacciones, estados de cuenta, MSI, presupuestos, configuración e imágenes). Guárdalo en Archivos/iCloud.</p>"
    "<button id=\"exportBtn\"class=\"btn bs\"style=\"margin-bottom:8px\">📥 Exportar CSV completo</button>",
    label='0.1 botones respaldo JSON')
rep("document.getElementById('exportBtn')?.addEventListener('click',doExport);",
    "document.getElementById('exportBtn')?.addEventListener('click',doExport);"
    "document.getElementById('jsonExportBtn')?.addEventListener('click',doBackupJSON);"
    "document.getElementById('jsonImportBtn')?.addEventListener('click',()=>document.getElementById('jsonImportIn')?.click());"
    "document.getElementById('jsonImportIn')?.addEventListener('change',doRestoreJSON);",
    label='0.1 handlers respaldo JSON')
BACKUP_FNS = (
    "function doBackupJSON(){try{persist();}catch(e){}const keys={};for(let i=0;i<localStorage.length;i++){const k=localStorage.key(i);"
    "if(k&&k.indexOf('vp_')===0&&k!=='vp_k'&&k.indexOf('_backup_')<0&&k!=='vp_log')keys[k]=localStorage.getItem(k);}"
    "const payload={app:'VoucherPro',format:1,version:APP_VERSION,exportedAt:new Date().toISOString(),txCount:S.txs.length,stmtCount:S.statements.length,keys:keys};"
    "const blob=new Blob([JSON.stringify(payload)],{type:'application/json'});const url=URL.createObjectURL(blob);const a=document.createElement('a');"
    "a.href=url;a.download='VoucherPro_respaldo_'+localISO()+'.json';document.body.appendChild(a);a.click();"
    "setTimeout(()=>{document.body.removeChild(a);URL.revokeObjectURL(url);},1000);"
    "console.log('[VoucherPro] Respaldo JSON: '+Object.keys(keys).length+' llaves, '+S.txs.length+' txs');}\n"
    "function doRestoreJSON(e){const f=e.target?.files?.[0];if(!f)return;const reader=new FileReader();reader.onload=function(ev){"
    "let p;try{p=JSON.parse(ev.target.result);}catch(_e){alert('El archivo no es un JSON válido.');e.target.value='';return;}"
    "if(!p||p.app!=='VoucherPro'||!p.keys||typeof p.keys!=='object'||!p.keys.vp_t){alert('Este archivo no es un respaldo de VoucherPro.');e.target.value='';return;}"
    "const _msg='¿Restaurar respaldo del '+String(p.exportedAt||'?').slice(0,10)+'?\\n\\n'+(p.txCount||0)+' transacciones · '+(p.stmtCount||0)+' estados de cuenta\\n\\n"
    "⚠️ Esto REEMPLAZA todos los datos actuales (tu API key se conserva).';"
    "if(!confirm(_msg)){e.target.value='';return;}"
    "S._loaded=false;const _old=[];for(let i=0;i<localStorage.length;i++){const k=localStorage.key(i);if(k&&k.indexOf('vp_')===0&&k!=='vp_k')_old.push(k);}"
    "_old.forEach(k=>localStorage.removeItem(k));let _fail=0;Object.keys(p.keys).forEach(k=>{if(k.indexOf('vp_')!==0||k==='vp_k')return;"
    "try{localStorage.setItem(k,String(p.keys[k]));}catch(_se){_fail++;console.warn('[VoucherPro] restore fallo en '+k,_se);}});"
    "if(_fail)alert('⚠️ '+_fail+' llave(s) no cupieron en el almacenamiento. Revisa el log.');"
    "location.reload();};reader.readAsText(f);}\n"
)
rep("function doExport(){", BACKUP_FNS + "function doExport(){", label='0.1 funciones doBackupJSON/doRestoreJSON')

# ---------------------------------------------------------------- version
m = re.search(r"APP_VERSION='v[\d.]+ · [^']+'", c)
if not m:
    print('FAIL [version]'); sys.exit(1)
c = c.replace(m.group(0), "APP_VERSION='v5.94 · 28 Nov 2026'", 1)
print('OK   [version] -> v5.94')

with open('index.html', 'w', encoding='utf-8') as f:
    f.write(c)
print(f'Escrito index.html: {orig_len:,} -> {len(c):,} bytes')
