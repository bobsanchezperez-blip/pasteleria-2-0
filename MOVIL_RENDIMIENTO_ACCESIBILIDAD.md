# Pastelería 2.0 · Móvil, rendimiento y accesibilidad (Bloque 4)

Fecha: 2026-11-11. Cada regla tiene su prueba en `creador_fichas/test_movil_rendimiento.py` (14 pruebas).
Copia de seguridad previa: `creador_fichas/_antes_de_claude_2026-11-11_movil_rendimiento/`.

## 1. Rendimiento

Medido con Chromium simulando un móvil medio (1,6 Mbps de bajada, 150 ms de latencia, procesador 4 veces más lento). Peso transferido y tiempo hasta que la página termina de cargar.

| Página | Peso antes | Peso ahora | Carga antes | Carga ahora |
|---|---|---|---|---|
| Portada (catálogo) | 16,8 MB | 45 KB | 84,2 s | 0,6 s |
| Fichas | 16,7 MB | 352 KB | 83,6 s | 1,9 s |
| Colección | 595 KB | 530 KB | 3,1 s | 2,9 s |
| Glosario | 609 KB | 78 KB | 3,6 s | 0,9 s |
| Maridaje | 155 KB | 26 KB | 1,0 s | 0,6 s |
| Material | 68 KB | 20 KB | 0,8 s | 0,4 s |
| Escandallo | 126 KB | 78 KB | 0,5 s | 0,3 s |
| Escuela | 122 KB | 76 KB | 0,5 s | 0,3 s |
| Etiquetas | 109 KB | 65 KB | 0,5 s | 0,4 s |
| Taller de moldes | 1,3 MB | 319 KB | 6,8 s | 1,8 s |
| Panadería | 70 KB | 38 KB | 0,4 s | 0,3 s |
| Macarons | 49 KB | 27 KB | 0,4 s | 0,3 s |
| Tarta paramétrica | 1,3 MB | 281 KB | 7,5 s | 2,4 s |
| Crear ficha | 57 KB | 19 KB | 0,5 s | 0,4 s |

### Por qué la portada pesaba 17 MB

La portada cargaba por debajo la página de Fichas, y esta descargaba las 17 fotos de todas las fichas aunque solo se viera una. Tres cambios lo arreglan:

- **Las Fichas se cargan al entrar en Fichas**, no al abrir la portada.
- **Cada foto se descarga cuando su ficha se muestra** (`loading="lazy"`).
- **Las fotos se guardan en el navegador.** Su nombre es su huella, así que no cambian nunca; antes se volvían a descargar en cada visita.

### Compresión

El servidor comprime con gzip las páginas y el JavaScript cuando el navegador lo admite; el portal hace lo mismo hacia el túnel. `three.module.js` baja de 1,3 MB a unos 300 KB y solo se descarga al entrar en Taller, Tarta paramétrica, Obrador o VR.

### Glosario

- Las fichas relacionadas de cada término se pliegan cuando son más de tres («En el catálogo · 8 fichas»). No se pierde ninguna: la prueba cuenta que estén todas.
- El navegador no pinta los términos que no están en pantalla, lo que aligera una página de 13 000 elementos.
- En móvil, los filtros de categoría pasan a una fila que se desliza, en lugar de ocupar la primera pantalla.

## 2. Móvil

- **Cabecera del catálogo:** de casi media pantalla a una fila con el buscador y un botón «Menú» (65 px en la portada). El menú despliega áreas, herramientas, idioma, unidades y VR; se cierra al elegir una herramienta o con Esc. Si el área tiene varias herramientas, se queda abierto para elegir cuál.
- **Tamaño de lo que se pulsa:** en pantallas táctiles, botones, selectores y pestañas miden al menos 44 px de alto. Con ratón no cambia nada. Los elementos pulsables por debajo de 40 px en móvil pasan de 834 a 107; los que quedan son casillas de verificación y controles deslizantes.

## 3. Accesibilidad

Auditoría automática con axe (WCAG 2.1 A y AA) sobre las 14 páginas y las 23 fichas una a una.

| | Antes | Ahora |
|---|---|---|
| Errores críticos | 24 | 0 |
| Errores graves | 19 en la primera pasada; al revisar las fichas una a una salieron más de contraste | 0 |

Qué se corrigió:

- **Pestañas:** los botones que marcaban la selección con `aria-selected` no declaraban ser pestañas. Ahora llevan `role="tab"` dentro de un `tablist` (catálogo, Escandallo, Escuela, Etiquetas, Panadería).
- **Tablas con desplazamiento:** 18 tablas y la vista previa de la etiqueta ya se alcanzan con el teclado.
- **Contraste en el esquema de capas de las fichas:** el texto oscuro no se leía sobre algunos colores de capa. Ahora cada capa usa texto oscuro, blanco o negro según su color (24 capas de 90 cambian).
- **Texto alternativo de las fotos:** 11 fotos tenían por descripción un nombre de archivo (`erizo.png`, `WhatsApp Image…jpeg`). Ahora dicen «Imagen de referencia de» y el nombre de la ficha. Las 6 que tenían descripción real la conservan.
- **Contraste** del contador de fichas de la portada.
- **Nombre accesible** de los botones de Macarons y del enlace de marca del creador.

## 4. Lo que queda

1. **Las fotos siguen pesando 16,7 MB en total** (16 PNG de unos 1,5 MB). Ya no se descargan de golpe, pero cada ficha con foto baja 1,5 MB la primera vez. Convertidas a WebP ocuparían alrededor de 1 MB entre todas. No las he tocado: su nombre es su huella y está anotado en `recetas.json`, así que convertirlas exige cambiar ambos. Dime si lo quieres.
2. **Colección** sigue en 530 KB por sus miniaturas, que son esas mismas fotos.
3. **`FICHAS_PRODUCCION_MOVIL.html` (27 MB) y su `.zip`** no se han regenerado; tomarán los cambios cuando ejecutes `build.py`.
4. **Casillas de verificación** (Etiquetas, Material, Tarta paramétrica): la casilla es pequeña, pero se pulsa también sobre su texto.
5. **La auditoría automática no lo ve todo.** axe detecta en torno a la mitad de los problemas de accesibilidad. No se ha probado con un lector de pantalla real ni se ha recorrido con teclado cada página a mano; sí el catálogo (buscador, menú, pestañas y migas).
6. **Imprimir el recetario entero desde su portada:** con las fotos en carga diferida, el navegador debe cargarlas al imprimir. Se fuerza en ese momento, pero conviene mirar la vista previa antes de imprimir las 126 páginas.
7. **Fotos en caché por el portal:** quien tiene sesión guarda las fotos en su navegador durante 7 días. Las páginas y los datos siguen sin guardarse.
8. **Instalable y sin conexión:** no hecho, como se acordó.
9. **Medido en Chromium simulado**, no en un teléfono real ni a través del túnel.

## 5. Dos pruebas existentes que he tenido que cambiar

- `test_servidor.py` exigía que la portada llevara `src="/fichas"`. Ahora exige lo contrario, porque precargar las fichas era la causa de los 17 MB.
- `test_seguridad.py` gana una prueba: el portal comprime después de filtrar lo que ve la cuenta de lectura, y solo las fotos se guardan en el navegador.
