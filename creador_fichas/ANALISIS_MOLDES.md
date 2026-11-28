# Análisis de moldes

Pestaña **Análisis de moldes** del área Moldes (`/analisis`, `#/analisis`). Todo se calcula en el navegador: el STL no se sube al servidor ni se guarda.

| Parte | Qué metes | Qué te da |
|---|---|---|
| 1 · Modelo STL | Un STL (binario o ASCII) y qué es: pieza o máster, molde de silicona, o caja o pieza impresa | Medidas, volumen, superficie, triángulos, si la malla está cerrada, trozos sueltos, asas o túneles, base plana, retención y si cabe en la impresora. Vista 3D. |
| 2 · Molde de silicona | Volumen de silicona, densidad, % extra, proporción A:B (peso o volumen), pieza × cavidades y material de colada, medidas para la caja | Gramos (o ml) de A y B, total a preparar, silicona neta, colada en ml y g, y avisos (caja en la impresora, densidad rara, paredes finas) |
| 3 · Termoformado VFLEX | Pieza (largo, ancho, alto y % de altura que se forma), margen, separación (automática = altura), piezas necesarias, máquina e impresora | Piezas por lámina en las dos orientaciones, dibujo a escala, láminas necesarias, grosor recomendado y en cuántas piezas imprimir el máster |

Desde la parte 1, los botones «Calcular la silicona de este molde», «Usar como pieza en la colada» y «Usar en el termoformado» pasan las medidas a las otras partes.

## Vista previa de la plancha (parte 3)

Vista 3D de la lámina entera (330 × 250 mm en la Vaquform) con la distribución elegida, en tres modos:

- **Boca arriba, lista para rellenar:** la cara que tocó el máster, con las cavidades y el escalón de la base.
- **Sobre el máster, al sacarla de la máquina:** el máster (base + piezas) y la lámina transparente encima, engrosada con el grosor de la lámina.
- **Rellena:** las cavidades llenas hasta el borde.

Si subes el STL de la pieza y pulsas «Usar en el termoformado», la vista usa su forma real (girada para que el lado largo quede en X, escalada a las medidas del formulario y cortada al % de altura). Si no, usa una forma aproximada redonda y alargada. Es una vista orientativa sobre una rejilla de 0,5 mm: el volumen de la cavidad sale algo mayor que el real, porque la lámina baja recta desde la parte más ancha.

## Umbrales (orientativos)

- **Triángulos (pieza para MoldBoxer):** más de 250.000 aviso, más de 500.000 puede bloquear el equipo. Diezmar a 150.000–250.000.
- **Arista media menor de 0,1 mm:** más detalle del que imprime una boquilla de 0,4 mm.
- **Malla cerrada:** cada arista compartida por dos triángulos. Se comprueba hasta 3.000.000 de triángulos.
- **Base plana:** menos del 15 % de la huella apoyada en el plano inferior.
- **Retención:** más del 12 % de la superficie mirando hacia abajo.
- **Impresora:** cama de 260 mm menos 5 mm de borde por lado = 250 mm útiles; la caja suma la pared (3,5 mm) a cada lado de la silicona.
- **Silicona:** densidad por defecto 1,12 g/ml (la de MoldBoxer); 10 % extra por pérdidas.
- **Termoformado:** Vaquform DT2, zona de 280 × 200 mm. Separación entre piezas al menos igual a su altura para evitar pliegues. Grosor VFLEX: hasta 8 mm de alto 1,0–1,5; hasta 20 mm 1,5–2,0; más de 20 mm 2,0.

## Archivos

- `ANALISIS_MOLDES_LOCAL.html`: la página. Las funciones de cálculo están entre `// >>> CALC` y `// <<< CALC` y se prueban con node.
- `test_analisis_moldes.py`: 6 pruebas (ruta y política de contenido, pestaña, cubo de 1 ml, silicona del molde de 3 cañas, cañas de 120 mm por lámina y vista previa de la plancha).
- Copia de lo que había antes: `_antes_de_claude_2026-11-27_analisis_moldes/`.
