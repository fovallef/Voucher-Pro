#!/usr/bin/env python3
"""
tests/run_all.py — corre la suite de pruebas automáticas de VoucherPro (Playwright + Chromium headless).

Uso:  python3 tests/run_all.py          (desde la raíz del repo)
Sale con código 1 si alguna prueba falla. Levanta un servidor local en 127.0.0.1:8765 si no hay uno.
Las pruebas simulan Claude, Gmail y Google: no usan red ni API keys reales.
"""
import os, re, subprocess, sys, time, socket

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = 8765

# prueba -> expresiones que DEBEN aparecer en la salida
SUITE = [
    ('smoke_v594.js', [r'budgets \{"restaurantes":5000\} \| msic 1 \| frictionLog 1', r'expect 1\): 1\b', r'expect 2\): 2 \| instance has b64\? false',
                       r'XSS executed\? false', r'has vp_k \(must be false\) false', r'after restore budgets: \{"restaurantes":5000\}', r'CSP violations: none', r'JS errors: none']),
    ('api_client_v595.js', [r'scan thinking\+text\s+\{"comercio":"OXXO"', r'529 x2 then ok \(retries\)\s+"OK" \| calls 3', r'refusal\s+"THROW.*rechazo de seguridad',
                            r'pdf truncated\s+"THROW.*se cortó', r'400 on fallbacks -> minimal retry\s+"OK" \| calls 2', r'401 bad key \(no retry\).*\| calls 1', r'page errors: none']),
    ('gmail_v597.js', [r'1 marked IDs \(expect only m1\): \["m1"\]', r'"c":"MXN","d":"2026-11-25"', r'No se pudo consultar Gmail', r'"entity":"empresarial".*"validCat":true',
                       r'4 after cancel: ids \[\] results 0', r'page errors: none']),
    ('conciliacion_v598.js', [r'UBER TRIP \| 150 \| unrecognized', r'CARGO RARO \| 999 \| unrecognized', r'BEST BUY 03/12 \| 2000 \| matched \| MSI→Laptop',
                              r'meli = reconciled @NEW \| audit: 0', r'MSI commitments: \[\["BEST BUY","2026-09-01"\]\]', r'paid: 2026-11-20 \| statements: 2 \| audit issues: none', r'page errors: none']),
    ('eficiencia_v600.js', [r'1 schema check: OK', r'sent to Claude: 1568x1176', r'schema sent: true', r'retry minimal: OK', r'page errors: none']),
    ('gmail_paralelo_v600.js', [r'max parallel fetches: 4 \| results: 12 \| marked: 12 \| order kept: true \| error: none']),
    ('cancelar_review_v601.js', [r'abajo\)\s+→ screen: main \| borrador descartado: true \| no se guardó nada: true', r'arriba\)\s+→ screen: main \| borrador descartado: true', r'errors: none']),
    ('ids_duplicados.js', [r'review\s+ok', r'settings\s+ok', r'history\s+ok']),
    ('ux_v610.js', [r'alive (\d+) \| alive & on screen \1\b', r'same input kept focused: true \| value Uber', r'after re-render 400 \| after opening/closing detail 400',
                    r'finds real duplicate \(t0/dupA\): true', r'dialogs 1 \| deleted 1', r'detail opened\? false', r'--tx3 #8080a8', r'page errors: none']),
    ('limpieza_v620.js', [r'"backups":0', r'"stmts":"S1,N1,N2"', r'"bg":"\{\\"restaurantes\\":4000\}"', r'"audit":0', r'2nd start: txs 2 stmts 3 \| errors: none']),
    ('sw_retirado_v620.js', [r'after loading v6\.\d+: registrations = 0']),
    ('autoconciliacion_v630.js', [r'"lines":60,"auto":40,"msi":1,"created":10', r'"tipCand":"tip1:77"', r'"ocCand":"oc1:55"', r'taps 5 \| still to decide 3', r'Apple card corrected to American Express \| audit 0',
                                  r'badges 10', r'TOTAL TAPS \(excl\. upload\): 7', r're-upload: txs 57 → 57 \| created again 0 \| audit 0', r'5 undo: auto-created left 0', r'auto-create OFF: created 0 \| errors: none']),
    ('cierre_mes_v640.js', [r'1 dashboard banner: 🗓 Cerrar noviembre de 2026', r'"1 posible\(s\) duplicado\(s\)","1 alta\(s\) automática\(s\) por verificar"', r'← back to: dashboard/close step 1',
                            r'1 cargo\(s\) por decidir Resolver', r'← back to: dashboard/close step 2', r'wizard kept\? 2', r'"Netflix→suscripciones","Starbucks Reforma→restaurantes","Gasolinera Pemex→gasolina","Proveedor Desconocido SA→—"',
                            r'Proveedor Desconocido SA=servicios"\] \| items left 0', r'\$7,429 Gasto MXN · \+293%', r'VoucherPro_cierre_2026-11_personal\.md', r'6 closed: \[\["2026-11","personal",2,', r'Último cierre: noviembre · 2 días',
                            r'banner hidden', r'audit 0 \| errors: none']),
    ('insights_v650.js', [r'📈 Restaurantes subió 80% \$1,800 vs \$1,000 en los mismos días', r'⏳ Terminan 2 planes MSI Liberas \$2,000/mes a partir de diciembre',
                          r'💤 Spotify sin cargo real desde hace 4 meses', r'after hiding MSI \+ restart: \["📈 Restaurantes[^"]*","💤 Spotify[^"]*"\]', r'detail sp0', r'October view: \["💤 Spotify[^"]*"\] \| errors: none']),
    ('estado_repetido_v651.js', [r'A same PDF misread \(card\+cut\): \{"txs":6,"stmts":2,"lines":"UBER TRIP:ignored\(dup\)', r'banner: ⚠️ Parece que este estado de cuenta ya lo habías subido',
                                 r'after "Quitar esta subida duplicada": \{"txs":6,"stmts":1', r'B real Nov statement: \{"txs":9,"stmts":2,"lines":"UBER TRIP:matched\(alta\) \| NETFLIX\.COM:matched\(alta\) \| SANBORNS:matched\(alta\) \| OXXO:ignored\(dup\)"',
                                 r'C "Es nuevo":.*OXXO:unrecognized","audit":0', r'errors: none']),
    ('orden_estados_v652.js', [r'pendientes: 2026-08-15 → 2026-09-28 → 2026-10-15 → 2026-10-20', r'historial: 2026-11-15 → 2026-09-20', r'errors: none']),
    ('vincular_manual_v660.js', [r'MERCADO PAGO\*MP:unrecognized\[cands mueb:55\] \| MERCADOPAGO \*SERV:matched\(alta\)', r'Parece una compra a 12 meses sin intereses', r'toast: ✅ Vinculado: MERCADO PAGO\*MP → Mueblería Roble · 12 MSI \| visible true', r'toast: ✅ Vinculado: MERCADOPAGO \*SERV → Taller de Bicis Norte\n', r'mueb: reconciled msi=12 alias=\["mercado"\]',
                                 r'picker rows: bici \| focus kept: rcPickQ', r'MERCADOPAGO \*SERV:matched→bici \| FARMACIA SAN PABLO:matched→otro \| txs 3 \| bici reconciled \| audit 0',
                                 r'C upload julio: MERCADO PAGO:matched\(msi→mueb\)', r'default list \(no search\): Taller de Bicis Norte', r'after:.*MERCADOPAGO \*SERV:matched→bici.*audit 0', r'errors: none']),
    ('msi_propagacion_v662.js', [r'1 toast: ✅ Vinculado: MERCADO PAGO\*MP → Mueblería Roble · 12 MSI\. También se vincularon 2 mensualidades en otros estados de cuenta\.',
                                 r'after link: SJUN:matched,unrecognized \| SJUL:matched\(msi\),unrecognized \| SAGO:matched\(msi\) \| SBBVA:unrecognized \| SOLD:unrecognized \| audit 0',
                                 r'pending section: 4', r'after restart \(persisted\): SJUN:matched,unrecognized \| SJUL:matched\(msi\)',
                                 r'2 startup pass: SJUN:matched,unrecognized \| SJUL:matched\(msi\),unrecognized \| SAGO:matched\(msi\) \| SBBVA:unrecognized \| SOLD:unrecognized',
                                 r'2nd startup \(idempotent\): SJUN:matched,unrecognized \| SJUL:matched\(msi\),unrecognized \| SAGO:matched\(msi\) \| SBBVA:unrecognized \| SOLD:unrecognized \| errors: none']),
    ('suscripciones_v670.js', [r'1 dashboard card: 🔁Recurrentes mensuales · 4 suscripciones\$443/mes~\$5,315/año estimadoVer todas ›',
                               r'2 screen: settings/subs \| totals: Total al mes · MXN\$442\.92\$5,315 al añoTotal al mes · USDUSD \$2\.99USD \$35\.88 al año',
                               r'row: 📱Netflix\$219/mesAmerican Express · Próximo: 5 dicÚltimo cargo visto: 5 nov \(estado de cuenta\)',
                               r'row: 📱Spotify\$149/mesBBVA · Próximo: 10 dic⚠️ Último cargo visto: 10 ago \(Gmail\) — ¿sigue activa\?',
                               r'row: 📱Amazon Prime\$899/añoAmerican Express · Próximo: 15 mar 2027', r'row: 📱iCloud\+USD \$2\.99/mes', r'cancelled: Canceladas \(1\)',
                               r'3 detail: history/sp \| back label: ← Mis suscripciones', r'back -> settings/subs\n  back -> dashboard/main', r'4 config button: 🔁 Mis suscripciones \(4\)',
                               r'back label: ← Configuración', r'5 empresarial: 1 \| 📦Slack\$300/mesClara', r'6 data untouched: txs 12 → 12 \| errors: none']),
    ('precio_suscripcion_v680.js', [r'A load: labeled 5 \| netflix 08:219\(T\) 09:219 10:219 11:219 \| txs 7', r'default 2026-11 \| amount 219',
                                    r'toast: ✅ Netflix: \$249 desde octubre de 2026 · 2 cargos actualizados', r'netflix 08:219\(T\) 09:219 10:249 11:249 \| prices \[\{"from":"2026-10","amount":249\}\] \| audit 0',
                                    r'row: 📱Netflix\$249/mesAntes \$219 · nuevo precio desde octubre de 2026', r'C spotify row: 📱Spotify\$149/mesCambia a \$169 desde enero de 2027.*\| amounts 149,149,149',
                                    r'total: Total al mes\$398', r'D after editing base amount: Spotify Nov instances 1', r'E december: .*11:249 12:249\(T\) \| spotify dec 159', r'january spotify 169',
                                    r'F panel: true \| dialogs 0 \| default month 2026-12', r'toast: ✅ Vinculado: NETFLIX\.COM → Netflix · Netflix actualizado a \$279 desde diciembre de 2026',
                                    r'12:279\(T\).*"from":"2026-12","amount":279\}\] \| audit 0 \| errors: none']),
    ('sugerir_suscripcion_v681.js', [r'A upload dic: NETFLIX\.COM:unrecognized\[cands nf12:79🔁\] \| SPOTIFY:unrecognized\[cands sp12:70🔁.*\| ICLOUD APPLE:matched\(alta\)',
                                     r'tag: 🔁 Suscripción · monto distinto \(\$279 en el estado\)', r'B spotify panel: 🔁 Spotify: \$149 registrado · \$249 en el estado \| months 2026-12,2026-11,2026-10,2026-09 \| dialogs 0',
                                     r'toast: ✅ Vinculado: SPOTIFY → Spotify · Spotify actualizado a \$249 desde noviembre de 2026', r'spotify: dec 249 reconciled \| prices \[\{"from":"2026-11","amount":249\}\] \| nov 249',
                                     r'C netflix toast: ✅ Vinculado: NETFLIX\.COM → Netflix · monto ajustado a \$279 solo en este cargo', r'netflix: dec 279 reconciled \| template 249 prices null',
                                     r'after: NETFLIX\.COM:matched→nf12 \| SPOTIFY:matched→sp12 .*\| audit 0', r'D S11 opened: SPOTIFY P1234:unrecognized\[cands sp11:68🔁\]',
                                     r'after "Ninguno de estos" \+ reopen: SPOTIFY P1234:unrecognized \| errors: none']),
    ('vincular_suscripcion_v690.js', [r'A upload mayo: MERCADOPAGO\*MAX:unrecognized\[cands sub:max🆕\] \| MERCADOPAGO\*TIENDA:matched\(alta\) \| NETFLIX\.COM:unrecognized\[cands sub:nf🆕\] \| txs 5 → 6',
                                      r'card text: Max \(HBO\) · \$167🔁 Tu suscripción · se registra el cargo de mayo de 2026', r'B recur button dialog: Ya tienes la suscripción "Max \(HBO\)" \(\$167/mes\)\.',
                                      r'toast: ✅ Vinculado: MERCADOPAGO\*MAX → Max \(HBO\)', r'may instance: 167 reconciled tmp:false \| tpl alias \["mercadopago"\]',
                                      r'C netflix panel: 🔁 Netflix: \$249 registrado · \$279 en el estado \| provisional 1', r'after Cancelar: txs 7 → 7', r'linked only-this: 2026-05-05 279 reconciled \| tpl 249',
                                      r'D picker no query subs section: false', r'query "max": sub:max', r'E after restart: provisional 0 \| audit 0 \| errors: none']),
    ('duplicados_v621.js', [r'1 review screen groups: \["VEA Ministries — \$500\.00 MXN","Uber — \$150\.00 MXN","Café Punta del Cielo — \$60\.00 MXN"\]',
                            r'removed vea4g\? true \| kept vea4 \(escaneo\): true \| weekly VEA kept: 4', r'groups \[\] \| rules \[\["Café Punta del Cielo",null\]\]',
                            r'4 after restart: rules 1 \| pairs 0', r'Café group back: \["Café Punta del Cielo — \$60\.00 MXN"\] \| audit: 0 \| errors: none']),
]


def server_up():
    try:
        with socket.create_connection(('127.0.0.1', PORT), timeout=1):
            return True
    except OSError:
        return False


def main():
    srv = None
    if not server_up():
        srv = subprocess.Popen([sys.executable, '-m', 'http.server', str(PORT), '--bind', '127.0.0.1'], cwd=ROOT,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(30):
            if server_up(): break
            time.sleep(0.2)
    failed = []
    try:
        for test, expects in SUITE:
            t0 = time.time()
            try:
                out = subprocess.run(['node', os.path.join('tests', test)], cwd=ROOT, capture_output=True, text=True, timeout=240)
                text = out.stdout + out.stderr
            except subprocess.TimeoutExpired:
                text = 'TIMEOUT'
            # ids_duplicados: cualquier pantalla que no diga "ok" es falla
            missing = [e for e in expects if not re.search(e, text)]
            if test == 'ids_duplicados.js' and any(l.strip() and not l.rstrip().endswith('ok') for l in text.splitlines()):
                missing.append('pantalla con IDs duplicados')
            status = 'PASS' if not missing else 'FAIL'
            print(f'  {status}  {test:<28} {time.time()-t0:5.1f}s')
            if missing:
                failed.append(test)
                for m in missing: print(f'        falta: {m}')
                print('        --- salida ---\n' + '\n'.join('        ' + l for l in text.splitlines()[-15:]))
    finally:
        if srv: srv.terminate()
    print(f'\n  {len(SUITE)-len(failed)}/{len(SUITE)} pruebas pasaron')
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
