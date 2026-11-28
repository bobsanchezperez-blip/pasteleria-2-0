# Pastelería 2.0 · Auditoría (Bloque 0) y primeras mejoras

Fecha: 2026-11-10. Capturas en `antes/` y `despues/` (14 vistas × portátil 1366 px y móvil 375 px).
La web se recorrió con una copia del proyecto en un navegador automatizado; los tests se ejecutaron también sobre la carpeta real.

## 1. Resultado en una frase

La web está en mejor estado de lo que dice el plan: todas las páginas cargan sin errores de consola, tienen `lang`, `viewport`, un `h1` y textos alternativos. Los fallos reales eran de **navegación** (atrás, recargar y enlaces a una ficha), de **búsqueda** (no había buscador global) y de **datos pendientes** en tres tests.

## 2. Tests

Se ejecutan con `python -m unittest discover -p "test_*.py"` (no hace falta pytest). 116 tests antes, 125 ahora.

| Test que falla | Causa | Quién lo arregla |
|---|---|---|
| `test_escandallo.test_todas_las_fichas_tienen_precio_en_todos_sus_ingredientes` | 4 ingredientes sin materia prima con precio: Almendra molida, Pistacho pelado, Pistacho pelado troceado, Queso azul (tipo Cabrales o similar) | Chago: hacen falta precios reales de proveedor. No se inventan |
| `test_etiquetas.test_todas_las_fichas_tienen_etiqueta_completa` | En la ficha P20-19, «Almendra molida» no está asignada a una materia prima, así que la etiqueta queda incompleta | Chago decide a qué materia prima corresponde |
| `test_i18n.test_fichas_actuales_traducidas` | 153 textos de las fichas de turrón sin traducir (ya conocido) | Bloque 5 |

Los dos primeros **no figuraban en el plan**: el documento solo citaba el de traducciones. `test_parametrico_gen.js` pasa.

## 3. Hipótesis [por auditar]

| Hipótesis | Veredicto | Evidencia |
|---|---|---|
| Los iframes rompen el botón atrás | **Confirmada, y corregida** | Tras visitar dos secciones, «atrás» sacaba de la web; recargar devolvía siempre a Inicio; ninguna ficha tenía dirección propia |
| Los iframes rompen el foco | Parcial | El foco se queda en la pestaña pulsada, lo cual es correcto. Faltaba un enlace «Saltar al contenido» (añadido) |
| Hay CSS duplicado | **Confirmada, sin corregir** | 83 KB de CSS repartidos en 13 páginas; unos 16 KB (19 %) son reglas idénticas repetidas; 120 colores distintos escritos a mano. Es trabajo del Bloque 3 |

## 4. Correcciones a la tabla «Estado actual» del plan

- **«0 `alt`»**: es cierto solo en `CATALOGO_LOCAL.html`, que no tiene imágenes. Las páginas con imágenes (Fichas, Colección) no tienen ninguna sin `alt`.
- **«1 sola `@media`»**: también es solo el catálogo. Las demás páginas tienen entre 1 y 3 y se adaptan al móvil.
- **«0 `prefers-reduced-motion`»**: lo tenían 2 páginas de 13. Ahora lo tienen todas.
- **Catálogo**: 23 fichas.

## 5. Fallos encontrados, por impacto

| # | Fallo | Estado |
|---|---|---|
| 1 | Atrás, recargar y enlaces a una sección o ficha no funcionaban | **Corregido** |
| 2 | No había buscador global | **Corregido** |
| 3 | 4 ingredientes sin precio y 1 etiqueta incompleta (tests en rojo) | Pendiente de datos reales |
| 4 | Etiquetas en móvil: la página se desbordaba a lo ancho (626 px en una pantalla de 375) y la vista previa de la etiqueta quedaba cortada por la izquierda | **Corregido** |
| 5 | Escandallo: 64 campos sin nombre accesible; Panadería: 2 | **Corregido** |
| 6 | Movimiento reducido ignorado en 11 páginas | **Corregido** |
| 7 | Material en móvil: 426 botones de 28 px de alto (lo recomendable es 44) | Pendiente (Bloque 4) |
| 8 | Glosario: una sola página de 610 KB y 91 000 px de alto en móvil | Pendiente (Bloque 4) |
| 9 | `FICHAS_PRODUCCION_MOVIL.html` pesa 27 MB; `three.module.js` 1,3 MB (solo se carga en VR y obrador) | Pendiente (Bloque 4) |
| 10 | 153 textos de turrón sin traducir | Pendiente (Bloque 5) |
| 11 | CSS duplicado y sin sistema de diseño común | Pendiente (Bloque 3) |
| 12 | Sin `manifest` ni service worker | Opcional (Bloque 4) |

La seguridad (Bloque 1) **no se ha auditado** en esta sesión. Sigue vigente la regla de no abrir el túnel ni publicar nada hasta completarlo.

## 6. Qué se ha cambiado

Copia de seguridad: `creador_fichas/_antes_de_claude_2026-11-10_navegacion_buscador/` (17 archivos, comprobados por hash).

**Navegación (`CATALOGO_LOCAL.html`)**
- Cada sección tiene dirección propia: `/catalogo#/escandallo`, `/catalogo#/glosario`…
- Cada ficha también: `/catalogo#/catalogo/P20-03`. El enlace se puede copiar y compartir.
- Atrás y adelante recorren las secciones y las fichas visitadas. Recargar mantiene la sección.
- El título de la pestaña del navegador refleja la sección.
- Las vistas siguen siendo iframes: no se ha reescrito nada, solo se gobierna el historial.

**Buscador global (`CATALOGO_LOCAL.html`, `buscador.py`, ruta `/api/buscar`)**
- Busca en fichas, glosario, cursos y secciones, con resultados agrupados.
- Ignora tildes y mayúsculas; admite el código de ficha (`p20-03`).
- Teclado: `Ctrl+K` o `/` para enfocar, flechas y Enter para elegir, Esc para cerrar.
- El índice solo copia campos que ya existen (nombre, subtítulo, perfil, componentes, alias). No expone fórmulas ni rutas.
- Un resultado de glosario abre el glosario filtrado por ese término (`/glosario?q=…`).

**Accesibilidad y móvil**
- Enlace «Saltar al contenido» y foco visible en el buscador y los selectores.
- `prefers-reduced-motion` en las 13 páginas.
- Nombres accesibles en los campos de Escandallo y Panadería.
- Etiquetas sin desbordamiento en móvil.

**Idiomas**: 9 textos nuevos de interfaz traducidos en `en`, `fr`, `zh`, `ko`, `ja`. Son textos de interfaz, no términos técnicos.

**Tests**: `test_buscador.py` (9 tests nuevos, en verde). El resto queda igual que antes: mismos 3 fallos de datos.

## 7. Riesgos y límites

- La comprobación en navegador se hizo con Chromium. No se ha probado en Safari ni en el navegador del Quest.
- No se ha probado el portal compartido (`portal_compartido.py`) con la nueva barra; su test sigue en verde.
- `FICHAS_PRODUCCION.html` no se ha tocado (se genera con `fichas/build.py`), así que no tiene la regla de movimiento reducido.
- En `_to_delete/` queda `auditoria_snapshot_2026-11-10.tgz` (147 MB), la copia usada para auditar. Se puede borrar.

## 8. Siguiente paso recomendado

Bloque 1 (seguridad), como marca el plan. Antes, si quieres los tests en verde, hacen falta los 4 precios y la asignación de «Almendra molida».
