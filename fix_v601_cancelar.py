#!/usr/bin/env python3
"""
fix_v601_cancelar.py - Hotfix: el boton "✖ Cancelar" (abajo) de la pantalla Revisar extraccion no hacia nada.
Causa: dos botones con el mismo id="cancelBtn"; getElementById solo enganchaba el primero ("← Cancelar").
Existe desde v5.50. Fix: el boton de abajo pasa a id="cancelBtn2" y ambos usan el mismo handler.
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

rep('<button class="btn bs"id="cancelBtn"style="margin:0">✖ Cancelar</button>',
    '<button class="btn bs"id="cancelBtn2"style="margin:0">✖ Cancelar</button>', 'boton inferior con id propio')
rep("document.getElementById('cancelBtn')?.addEventListener('click',()=>{S.cur=null;S.screen='main';render();});",
    "document.querySelectorAll('#cancelBtn,#cancelBtn2').forEach(b=>b.addEventListener('click',()=>{S.cur=null;S.screen='main';render();}));",
    'ambos botones cancelan')
m = re.search(r"APP_VERSION='v[\d.]+ · [^']+'", c)
c = c.replace(m.group(0), "APP_VERSION='v6.0.1 · 28 Nov 2026'", 1); print('OK   [version] -> v6.0.1')
with open('index.html', 'w', encoding='utf-8') as f:
    f.write(c)
