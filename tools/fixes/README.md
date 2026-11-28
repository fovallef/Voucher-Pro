# tools/fixes

Scripts de cambio históricos, uno por versión (v5.x–v6.x). Cada uno aplica reemplazos exactos a `index.html` y aborta sin escribir si algo no coincide.
Se ejecutan desde la raíz del repo (`python3 tools/fixes/fix_vX.py`). Los anteriores a v5.94 ya no aplican sobre el código actual: se conservan como historial.
