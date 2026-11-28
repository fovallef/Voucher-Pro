#!/usr/bin/env python3
"""
fix_v652_orden_estados.py - Conciliar: estados de cuenta en orden cronologico (pedido de Francisco)

Antes: una sola lista "Historial de Estados de Cuenta" en el orden en que se guardaron (desordenada).
Ahora: "⏳ Pendientes de conciliar" (con cargos por decidir) del mas antiguo al mas reciente por fecha de corte,
y "📄 Historial" (ya conciliados) del mas reciente al mas antiguo. Desempate por banco.
Ademas elimina un template literal anidado (regla Safari de CLAUDE.md).
"""
import re, sys
with open('index.html', 'r', encoding='utf-8') as f:
    c = f.read()

def rep(old, new, label):
    global c
    n = c.count(old)
    if n != 1:
        print(f'FAIL [{label}]: esperaba 1, encontre {n}. Aborto.'); sys.exit(1)
    c = c.replace(old, new); print(f'OK   [{label}]')

rep("${stmts.length?`<p class=\"stit\"style=\"margin-top:4px\">📄 Historial de Estados de Cuenta(${stmts.length})</p>${stmts.map(s=>stmtCard(s)).join('')}`:''}",
    "${_stmtSections(stmts)}", label='Conciliar usa secciones ordenadas')
rep("function stmtCard(s){",
    "function _stmtUnrec(s){return s.statement_txs?s.statement_txs.filter(t=>t.status==='unrecognized').length:(s.unrecognized||0);}"
    "function _stmtSections(stmts){if(!stmts.length)return'';const key=s=>String(s.cutDate||s.uploadedAt||'');const tie=(a,b)=>String(a.bank||'').localeCompare(String(b.bank||''));"
    "const P=stmts.filter(s=>_stmtUnrec(s)>0).sort((a,b)=>key(a).localeCompare(key(b))||tie(a,b));const H=stmts.filter(s=>_stmtUnrec(s)===0).sort((a,b)=>key(b).localeCompare(key(a))||tie(a,b));"
    "return(P.length?'<p class=\"stit\" style=\"margin-top:4px;color:#f87171\">⏳ Pendientes de conciliar ('+P.length+') · del más antiguo al más reciente</p>'+P.map(s=>stmtCard(s)).join(''):'')"
    "+(H.length?'<p class=\"stit\" style=\"margin-top:'+(P.length?'12':'4')+'px\">📄 Historial de Estados de Cuenta ('+H.length+')</p>'+H.map(s=>stmtCard(s)).join(''):'');}\n"
    "function stmtCard(s){", label='funcion de secciones')
m = re.search(r"APP_VERSION='v[\d.]+ · [^']+'", c)
c = c.replace(m.group(0), "APP_VERSION='v6.5.2 · 28 Nov 2026'", 1); print('OK   [version] -> v6.5.2')
with open('index.html', 'w', encoding='utf-8') as f:
    f.write(c)
