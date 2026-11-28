# Pastelería 2.0 · Simulador VR de neurogastronomía

Fecha: 2026-11-11. Modo nuevo **Neurogastronomía** dentro de la experiencia VR (`/vr`). Pruebas: `creador_fichas/test_neuro.py` (10 pruebas).
Copia de seguridad previa: `creador_fichas/_antes_de_claude_2026-11-11_vr_neurogastronomia/`.

## Qué es

Una mesa con un cuenco y una despensa de esferas. Coges un ingrediente con la mano, lo sueltas en el cuenco y ves cómo combina con lo que ya hay dentro. Usa la enciclopedia de sabores que ya tenía el proyecto, sin añadir datos propios:

- **FlavorDB2** (`fichas/flavordb2.json`): 689 ingredientes y 1.787 moléculas de aroma.
- **Base de maridaje** (`fichas/maridaje.json`): familias de aroma, gustos, combinaciones clásicas y reglas de contraste.

## Cómo se usa

1. Entra en VR → **Neurogastronomía** (o el botón «Neuro» del menú inferior).
2. A la izquierda eliges grupo (Pastelería, Fruta, Hierbas y flores, Especias…) y pasas de página. Al señalar una esfera ves cuántas moléculas tiene y sus notas más repetidas.
3. **Coge** una esfera: gatillo o pellizco (índice y pulgar), o agarre; con el ratón, arrastra. La despensa no se vacía: coges una copia.
4. **Suéltala en el cuenco** (hasta 6). Si la sueltas fuera, desaparece. Para sacar una del cuenco, cógela y suéltala fuera.
5. Dentro del cuenco aparecen **hilos** entre cada pareja: más gruesos y brillantes cuantas más moléculas de aroma comparten. Por cada hilo viajan motas de color (una por nota común: cítrico, floral, tostado…). Si hay tres o más ingredientes y comparten moléculas todos, brilla una esfera de «puente» en el centro. El aro del cuenco cambia de color con el veredicto.
6. A la derecha: veredicto del conjunto (Sí, combinan / Muy probable / Posible / Arriesgado), las parejas ordenadas, el motivo de la elegida y las moléculas que comparten. «Sugerir pareja» propone tres ingredientes de pastelería con más moléculas en común con lo que hay en el cuenco.
7. Arriba: **mapa sensorial** del cuenco (gustos, trigémino, grasa; familias de aroma; notas que dominan) y avisos de equilibrio sacados de las reglas de contraste de la base.

## De dónde sale cada cosa

| Lo que ves | Origen |
|---|---|
| Moléculas compartidas, nivel de afinidad, puente común | FlavorDB2, con la regla de `fichas/flavordb.py` (alta ≥ 20 moléculas o ≥ 35 %, media ≥ 8 o ≥ 15 %) |
| «Combinación conocida», contraste, similitud | Base de maridaje (45 clásicos, 9 reglas de contraste) |
| Gustos, familias de aroma | Base de maridaje (solo los ingredientes que la base conoce: se indica «n de m») |
| Avisos de equilibrio | Reglas de contraste de la base (si hay «graso» y no hay «ácido»…) |
| Nombres en español | Tabla `ES_EN` de `flavordb.py`; el resto de FlavorDB2 sale con su nombre en inglés |

El cálculo corre en las gafas (`vr/neuro_core.js`) y es el mismo que el del servidor: `test_neuro.py` lo comprueba contra `flavordb.combine` con 80 combinaciones al azar más dos clásicas.

## Lo que hay que saber

1. **Es una herramienta creativa, no una garantía.** La hipótesis del food pairing (Ahn y otros, 2011) dice que compartir moléculas ayuda a encontrar parejas, no que gusten. El propio panel lo avisa. Cata siempre en pequeño antes de fijar una fórmula.
2. **El «mapa sensorial» es un modelo sencillo.** Agrupa lo que la base distingue por vía (gusto, trigémino, boca). No mide nada del cerebro ni de una persona; la idea de que el cerebro construye el sabor sumando gusto, aroma retronasal, trigémino y textura es la de la neurogastronomía (Shepherd, 2012).
3. **La base de maridaje es orientativa** (lo dice su propio fichero). El profesor virtual la sigue excluyendo del corpus «contrastado».
4. **Ingredientes solo de la base propia** (Lavanda, Yuzu, Haba tonka, Violeta, Caramelo, Praliné, Azahar, Chocolate blanco y con leche): FlavorDB2 no los tiene. Se muestran como «base propia» y se comparan por los compuestos orientativos de la base, sin hilos gruesos.
5. **Ingredientes del resto de FlavorDB2** (unos 600): tienen moléculas pero no gustos ni familias, así que el mapa sensorial no los cuenta.
6. **Una diferencia con el servidor, a propósito:** el catálogo, si no encuentra un ingrediente exacto, aproxima por coincidencia parcial. El simulador solo usa coincidencias exactas (p. ej. «Azahar» queda como «base propia» en vez de enlazarse a una entrada aproximada).
7. **Nombres y notas en inglés:** FlavorDB2 trae los nombres de moléculas y algunas notas (`pepper`, `tobacco`) en inglés; solo se traducen las que ya traducía `DESCRIPTORS`.

## Acceso y seguridad

- Ruta nueva `/api/vr/neuro` (solo lectura, ~75 KB comprimida) y dos ficheros de código, `/vr/neuro.js` y `/vr/neuro_core.js`.
- **Portal compartido:** una cuenta de lectura puede usarlo (igual que la experiencia VR).
- **Puerta VR (wifi/túnel):** el código es público como el resto de la VR; la enciclopedia por el túnel exige estar en una sala, como `/api/vr/datos`.
- Sin escrituras: el simulador no guarda nada en el servidor.

## Cambios en lo que ya existía

- `vr/app.js`: modo `neuro` en el menú y en `?modo=neuro`; coger con el gatillo o el pellizco (`grabOnSelect`), ganchos `onGrab`/`onDrop`, y arrastre con ratón. Los demás modos no usan estos ganchos y se comportan igual. Al cambiar de modo se suelta lo que se llevaba en la mano (antes quedaba colgado).
- `vr/index.html`: tarjeta del modo y una línea de ayuda. Los textos de ayuda que ya estaban traducidos no se han tocado.
- `servidor_codex.py`, `portal_compartido.py`, `vr/servidor_red.py`: rutas nuevas.
- `i18n/{en,fr,zh,ko,ja}.json`: 51 textos nuevos de interfaz en cada idioma. Los textos que llevan nombres de ingredientes mezclados con palabras fijas se quedan en español.

## Lo que NO se ha probado

1. **Con unas Quest reales.** Se ha probado en Chromium con ratón (arrastrar a un cuenco, pulsar paneles, idioma inglés). La ruta de mandos y manos (gatillo/pellizco para coger, soltar al abrir) usa el mismo código de soltar, pero no la he visto funcionar con gafas. Es lo primero que hay que mirar.
2. **El seguimiento de manos** (pellizco) y la **vibración**, por el mismo motivo.
3. **La sala compartida:** el modo no se sincroniza entre participantes (cada uno tiene su cuenco); no está en la lista de modos compartidos.
4. **Rendimiento en Quest 2:** hay unas 30 esferas, hasta 15 hilos y unas 200 motas; debería ir sobrado, pero no está medido.
5. **Tamaño de letra en gafas:** los paneles están pensados a 1 m; los de los lados quedan cortados en la vista de ordenador (se ven enteros girando la cabeza).
6. **Los tres tests en rojo de antes siguen igual** (precios, etiqueta de «Almendra molida» y traducciones de turrón).

## Ideas para después

- Guardar combinaciones y abrir una ficha de ensayo con ellas.
- Sincronizar el cuenco en la sala compartida (que el profesor muestre una mezcla a los alumnos).
- Gráfico de la rueda de aromas en 3D en vez de barras.
