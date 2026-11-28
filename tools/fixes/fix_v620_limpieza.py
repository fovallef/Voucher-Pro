#!/usr/bin/env python3
"""
fix_v620_limpieza.py - Fase 4 del PLAN_MEJORAS_v6.md (limpieza interna)

loadState:
  - Se retiran ~30 migraciones de una sola vez (schema v1-v3, b1bis, v5.41-v5.78). Todas tienen su bandera
    guardada en el dispositivo; las banderas se CONSERVAN para que una vuelta atras a una version vieja no las re-ejecute.
  - Se conservan: lectura de datos, migrateCards, dedup de estados de cuenta, auditoria periodica, persist global,
    reset Gmail v8, migracion v5.96 y processRecurring.
  - Se quitan lecturas duplicadas (msic/bg/dd/gmr/recon/filtros/fl ya se leen al inicio desde v5.94).
  - Dedup de estados de cuenta: ya no fusiona estados SIN fecha de corte y solo reescribe vp_st si elimino algo.
  - Limpieza unica (vp_v62_cleanup): borra vp_t_backup_v1..3, vp_st_backup_v1..3 y vp_b1bis_pre_repair_sv.
Codigo muerto: persistDebounced, detectRecurring.
Service Worker viejo (v5.85-v5.89): la pagina desregistra cualquier SW que siga instalado.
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


def cut(start_marker, end_marker, keep_end=False, label='', replacement=''):
    """Elimina desde start_marker (incluido) hasta end_marker (incluido salvo keep_end)."""
    global c
    if c.count(start_marker) != 1 or c.count(end_marker) != 1:
        print(f'FAIL [{label}]: marcadores no unicos ({c.count(start_marker)}, {c.count(end_marker)})'); sys.exit(1)
    a = c.find(start_marker); b = c.find(end_marker)
    if b < a:
        print(f'FAIL [{label}]: orden de marcadores'); sys.exit(1)
    end = b if keep_end else b + len(end_marker)
    removed = c[a:end]
    c = c[:a] + replacement + c[end:]
    print(f'OK   [{label}] -{len(removed):,} chars')
    return removed


# ---------------------------------------------------------------- dedup de estados de cuenta
rep("{const _sm={};S.statements.forEach(s=>{const k=(s.entity||'')+'|'+(s.bank||'')+'|'+(s.cutDate||'');",
    "{const _n0=S.statements.length;const _sm={};S.statements.forEach(s=>{const k=s.cutDate?((s.entity||'')+'|'+(s.bank||'')+'|'+s.cutDate):('id|'+s.id);",
    label='dedup: no fusiona estados sin fecha de corte')
rep(".sort((a,b)=>(b.uploadedAt||'')<(a.uploadedAt||'')?-1:1);try{localStorage.setItem('vp_st',JSON.stringify(S.statements));}catch(e){}}",
    ".sort((a,b)=>(b.uploadedAt||'')<(a.uploadedAt||'')?-1:1);if(S.statements.length!==_n0){try{localStorage.setItem('vp_st',JSON.stringify(S.statements));}catch(e){}}}",
    label='dedup: escribe solo si cambio')

# ---------------------------------------------------------------- migraciones retiradas
r1 = cut("if(!localStorage.getItem('vp_b1bis_repaired')){", "try{const _lastAt=localStorage.getItem('vp_last_audit');",
         keep_end=True, label='retirar b1bis + schema v1-v3 + v5.41-v5.59')
r2 = cut("if(!localStorage.getItem('vp_v560_unlink_v2')){", "}catch(e){console.warn('schema migration error',e);}",
         label='retirar v5.60-v5.78 + cierre del try de schema')
for marker in ["vp_v541_repair", "vp_v547_stmt_dedup", "vp_v559_unlink_suspects", "vp_t_backup_v1"]:
    if marker not in r1:
        print(f'FAIL: {marker} no estaba en el bloque 1'); sys.exit(1)
for marker in ["vp_v566_msi_propagation", "vp_v578_ml_check", "v5.61 global persist"]:
    if marker not in r2:
        print(f'FAIL: {marker} no estaba en el bloque 2'); sys.exit(1)
if r2.count("try{persist();}") < 1:
    print('FAIL: persist global no encontrado en bloque 2'); sys.exit(1)

# ---------------------------------------------------------------- lecturas duplicadas al final
cut("try{const _msic=localStorage.getItem('vp_msic');", "if(!localStorage.getItem('vp_gv8')){", keep_end=True,
    label='quitar lecturas duplicadas msic/bg/dd')
rep("processRecurring();try{const _gmr=localStorage.getItem('vp_gmr');",
    "MARK_GMR_START", label='marcar lecturas gmr/recon')
cut("MARK_GMR_START", "if(S.reconRes){if(!S.reconRes._stmtId", keep_end=True, label='quitar lecturas duplicadas gmr/recon',
    replacement=(
        # limpieza unica de respaldos internos viejos
        "if(!localStorage.getItem('vp_v62_cleanup')){let _fr=0;['vp_t_backup_v1','vp_t_backup_v2','vp_t_backup_v3','vp_st_backup_v1','vp_st_backup_v2','vp_st_backup_v3','vp_b1bis_pre_repair_sv']"
        ".forEach(k=>{const v=localStorage.getItem(k);if(v!==null){_fr+=v.length;localStorage.removeItem(k);}});"
        "console.log('[VoucherPro] v6.2 limpieza: '+Math.round(_fr/1024)+' KB de respaldos internos viejos liberados');localStorage.setItem('vp_v62_cleanup','1');}"
        "try{persist();}catch(_pe){console.warn('[VoucherPro] persist de arranque fallo',_pe);}"
        "processRecurring();"
    ))
rep("S.hFilter=localStorage.getItem('vp_hf')||'all';S.histMonth=localStorage.getItem('vp_hm')||'';S.histSearch=localStorage.getItem('vp_hs')||'';try{const _fl=localStorage.getItem('vp_fl');if(_fl)S.frictionLog=JSON.parse(_fl);}catch(e){}}catch(e){console.warn('load error',e);}}",
    "}catch(e){console.warn('load error',e);}}", label='quitar re-lectura de filtros/fl')

# ---------------------------------------------------------------- codigo muerto
cut("let _pt=null;function persistDebounced(){", "_pt=setTimeout(persist,600);}", label='persistDebounced (sin uso)')
a = c.find("function detectRecurring(")
b = c.find("function detectDupes(", a)
if a < 0 or b < 0 or c.count("detectRecurring(") != 1:
    print('FAIL [detectRecurring]'); sys.exit(1)
c = c[:a] + c[b:]
print('OK   [detectRecurring (sin uso)]')

# ---------------------------------------------------------------- desregistrar Service Worker viejo
rep("window.__vpLog=_vpLogBuf;",
    "window.__vpLog=_vpLogBuf;try{if(navigator.serviceWorker&&navigator.serviceWorker.getRegistrations){navigator.serviceWorker.getRegistrations().then(function(rs){rs.forEach(function(r){r.unregister();console.log('[VoucherPro] Service Worker viejo desregistrado');});}).catch(function(){});}}catch(_sw){}",
    label='desregistrar SW viejo')

# ---------------------------------------------------------------- version
m = re.search(r"APP_VERSION='v[\d.]+ · [^']+'", c)
c = c.replace(m.group(0), "APP_VERSION='v6.2 · 28 Nov 2026'", 1)
print('OK   [version] -> v6.2')

with open('index.html', 'w', encoding='utf-8') as f:
    f.write(c)
print(f'Escrito index.html: {orig_len:,} -> {len(c):,} bytes ({(orig_len-len(c))*100//orig_len}% menos)')
