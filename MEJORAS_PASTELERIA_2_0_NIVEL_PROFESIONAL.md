# Pastelería 2.0 · Plan para llevarla a nivel profesional

Documento de trabajo para dárselo a Claude (idealmente con Fable 5.2, esfuerzo Alto) en sesiones cortas, una por bloque.
Redactado el 2026-11-10. Todo lo marcado **[verificado]** se ha comprobado en el código; lo marcado **[por auditar]** es una hipótesis que la primera sesión debe confirmar o descartar.

---

## 1. Contexto y reglas que no se negocian

**Qué es.** Pastelería 2.0 (marca Bobmoulds) es una web local de fichas técnicas de pastelería con catálogo, escandallo, escuela, glosario, maridaje, panadería, macarons, tarta paramétrica, Taller de moldes y VR. Código en `products/pasteleria_2_0`.

**Para quién.** Uso interno y de formación (alumnos de pastelería y administración). La demo es educativa y no comercial. Nada se vende todavía a través de ella: la actividad empieza en enero de 2027.

**Reglas inquebrantables** (heredadas del proyecto):

1. **No inventar nada.** Solo datos contrastados. Toda formulación propia lleva la etiqueta «ensayo / no liberado».
2. **Sin Wikipedia** y sin copiar recetas o textos de terceros.
3. **Copia de seguridad antes de sobrescribir**, en carpetas `_antes_de_claude_<fecha>_<tema>`.
4. **Nada de git desde la máquina virtual**: se entregan los comandos de PowerShell para que los ejecute la persona.
5. **No borrar** en las carpetas conectadas: lo descartado va a `_to_delete/`.
6. **Secretos fuera del chat**: nunca pegar claves; enmascarar los valores de `.env`.
7. **MoldBoxer** es un addon comercial de Blender: no se automatiza ni se modifica. El Taller abre Blender con el modelo importado y el molde lo genera la persona dentro de MoldBoxer.
8. **No crear cuentas ni introducir contraseñas** en nombre de la persona.
9. Respuestas en español, concisas.

---

## 2. Estado actual verificado

| Dato | Valor |
|---|---|
| Servidor | Python estándar, `creador_fichas/servidor_codex.py` (1252 líneas), puerto 8765, POST con token y comprobación de `Origin`, CSP |
| Páginas | 14 vistas HTML en `creador_fichas/` (catálogo, escandallo, escuela, glosario, maridaje, material, panadería, macarons, paramétrico, taller, etiquetas, índice, creador) |
| Catálogo | `CATALOGO_LOCAL.html` mete las secciones en **14 iframes** |
| Idiomas | es + en, zh, fr, ko, ja (`i18n/*.json`) |
| Pruebas | 18 archivos `test_*.py` + `test_parametrico_gen.js` |
| Accesibilidad en el catálogo | `lang="es"`, 1 `viewport`, 59 atributos `aria-`, **0 `alt`, 0 `prefers-reduced-motion`, 1 sola `@media`** |
| Instalable/offline | No hay `manifest` ni service worker |
| Prueba rota conocida | `test_i18n.test_fichas_actuales_traducidas`: 153 textos de turrón sin traducir. No la causa el trabajo reciente |
| Ya existe | Portal compartido (`portal_compartido.py`), enlace temporal (`PUBLICAR_ENLACE_TEMPORAL.cmd`), sala VR, profesor virtual (`profesor.py`), cálculo de costes de moldes (`moldes_coste.py`), bandeja de bombones (`bandeja.py`) |

Decisión de hoja de ruta ya tomada: **escandallo + validación con lotes reales y la escuela van antes que la web pública y la tienda**, para que la web salga con todo incluido.

---

## 3. Qué significa «nivel profesional»

Una persona que no conoce el proyecto debe poder abrirlo y, sin ayuda:

- entender en 10 segundos qué es y por dónde empezar;
- encontrar cualquier ficha en menos de 3 clics o con el buscador;
- leer cada ficha como un documento de obrador: ingredientes, gramajes, método, control, conservación, alérgenos y estado (ensayo o liberado);
- usarlo en móvil, tablet y portátil;
- confiar en las cifras (escandallo y escalado correctos, con pruebas);
- compartirlo sin exponer lo interno.

---

## 4. Bloques de trabajo (en este orden)

Cada bloque es una sesión. Para cada uno: hacer copia de seguridad, trabajar con pruebas y acabar con los comandos de git.

### Bloque 0 · Auditoría (sin cambiar nada)

- Arrancar la web, recorrerla en portátil y móvil, y capturar pantallas de cada sección.
- Ejecutar todos los tests y listar los que fallan y por qué.
- Entregar una lista corta de fallos reales, priorizada, y confirmar o descartar cada **[por auditar]** de este documento.

**Hecho cuando:** hay un informe con capturas y una lista de fallos ordenada por impacto.

### Bloque 1 · Seguridad y compartición (antes de exponerla)

- Revisar token, `Origin`, CSP, límites de tamaño, rutas de archivos y permisos de escritura del servidor.
- Revisar el portal compartido y el enlace temporal: qué se expone, a quién y durante cuánto tiempo.
- Un modo de visitante de solo lectura que no enseñe rutas internas, hashes ni datos privados (el mismo enfoque que se usó en la Galería de Creadores: copia de los datos filtrada, límite de peticiones y cabeceras `noindex`).
- Tests para cada regla.

**Hecho cuando:** hay una lista de lo que se expone y de lo que no, con tests en verde, y un riesgo residual escrito.

### Bloque 2 · Navegación y arquitectura de la información

- Sustituir la pila de 14 iframes por una navegación real (rutas con URL propia, botón atrás que funcione, enlaces a una ficha concreta que se puedan compartir). **[por auditar]** si los iframes rompen el atrás, el foco o la indexación interna.
- Buscador global (fichas, glosario, escuela) con resultados agrupados.
- Portada que oriente: «Empieza aquí», últimas fichas, accesos por oficio (pastelería, panadería, moldes, escuela).
- Migas de pan y volver siempre visibles.

**Hecho cuando:** cualquier ficha tiene URL propia y se encuentra con el buscador o en menos de 3 clics.

### Bloque 3 · Diseño visual y sistema de componentes

- Definir un sistema de diseño pequeño: colores, tipografías, espacios, botones, tarjetas, tablas, etiquetas de estado (ensayo / liberado), avisos.
- Una sola hoja de estilos compartida en lugar de estilos repetidos por página. **[por auditar]** cuánto CSS está duplicado.
- Tipografía y jerarquía pensadas para leer fichas largas; impresión en A4 limpia (una ficha = una hoja o dos).
- Modo claro y oscuro coherentes.

**Hecho cuando:** todas las páginas usan los mismos componentes y una ficha se imprime bien.

### Bloque 4 · Responsive, rendimiento y accesibilidad

- Usable en móvil y tablet (hoy hay una sola `@media` en el catálogo).
- `prefers-reduced-motion`, textos alternativos, contraste suficiente, foco visible, navegación completa con teclado, etiquetas en los formularios. Objetivo: cumplir WCAG 2.1 AA.
- Rendimiento: medir el peso de cada página y de `three.js` en VR, cargar lo pesado solo cuando se entra en esa sección, optimizar imágenes.
- Opcional: `manifest` y service worker para instalarla y usarla sin conexión en el obrador.

**Hecho cuando:** hay una auditoría de accesibilidad sin errores graves y las páginas principales cargan rápido en un móvil medio.

### Bloque 5 · Calidad de contenido (fichas, escandallo, escuela)

- Plantilla única de ficha con todos los campos obligatorios; que una ficha incompleta se vea marcada.
- Escandallo: pruebas con casos reales, escalado por piezas y por peso, mermas, costes, y comprobación de cifras con sumas cruzadas.
- Validación con lotes reales: registrar peso objetivo frente a peso real y cuándo una ficha pasa de «ensayo» a «liberada» (solo con datos reales, nunca por decreto).
- Escuela: itinerario con progreso, ejercicios y evaluación; el profesor virtual solo cita datos contrastados.
- Arreglar la prueba rota de traducciones (153 textos de turrón) con traducción revisada, sin inventar términos técnicos.

**Hecho cuando:** ninguna ficha liberada carece de datos de lote real y todos los tests, incluido el de traducciones, pasan.

### Bloque 6 · Idiomas y unidades

- Completar es, en, fr, zh (y ko, ja si se mantienen) con un glosario técnico fijo para que un término se traduzca siempre igual.
- Selector de idioma visible arriba y conmutador métrico/imperial que afecte a todas las cantidades.
- Test que falle si aparece un texto sin traducir en un idioma activo.

**Hecho cuando:** cambiar de idioma o de unidades no deja ningún texto ni cifra sin convertir.

### Bloque 7 · Preparación para el lanzamiento (enero 2027)

- Textos legales y de contacto, política de privacidad y de cookies si se recogen datos.
- Estadísticas respetuosas con la privacidad, si se quieren.
- Copias de seguridad automáticas y procedimiento de recuperación escrito.
- Guía corta de «cómo actualizo una ficha» para no depender de nadie.

**Hecho cuando:** hay una lista de comprobación de lanzamiento con todo marcado.

---

## 5. Cómo trabajar cada sesión

1. Pegar este documento y decir **qué bloque** toca.
2. Pedir primero un **plan corto** y aprobarlo.
3. Cambios pequeños, con copia de seguridad y tests; sin tocar lo que no sea del bloque.
4. Verificar en el navegador con capturas antes y después.
5. Terminar con: qué cambió, qué queda, riesgos, y los comandos de git en PowerShell.

---

## 6. Texto de arranque (copiar y pegar)

> Trabajamos en Pastelería 2.0 (`products/pasteleria_2_0`). Lee `MEJORAS_PASTELERIA_2_0_NIVEL_PROFESIONAL.md` y respeta sus reglas inquebrantables. Hoy toca el **Bloque N**. Empieza con un plan de pasos cortos y espera mi visto bueno. Haz copia de seguridad en `_antes_de_claude_<fecha>_<tema>`, añade o actualiza los tests, verifica en el navegador con capturas y acaba con los comandos de git en PowerShell. No inventes datos: lo que no esté contrastado se marca como «ensayo / no liberado» o se deja fuera.

---

## 7. Qué NO hacer

- No reescribirlo todo de golpe ni cambiar de tecnología sin una razón medida.
- No añadir dependencias externas sin necesidad (el proyecto funciona con la biblioteca estándar de Python).
- No publicar nada ni abrir el túnel sin completar antes el Bloque 1.
- No marcar una ficha como liberada sin lotes reales.
