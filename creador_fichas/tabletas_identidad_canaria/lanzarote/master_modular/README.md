# Máster doble modular · La Geria

Máster de termoformado con **dos tabletas por lámina** (Vaquform DT2) y las dos onzas de delante a la derecha de cada tableta convertidas en un **hueco** donde encajan piezas intercambiables. Cambiar de logo es imprimir solo una pieza pequeña, no el máster entero.

## Medidas

- **Máster:** 172,9 × 202,0 × 12,3 mm. Cabe en la cama de 220 × 220 de la Ender-3 V3 KE y en el área de formado de 280 × 200 de la Vaquform DT2 (en la máquina, el lado de 202 mm va en la dirección de 280).
- **Tabletas:** 157 × 80,5 mm, separadas 25 mm, con 8 mm de margen.
- **Hueco:** 51 × 25,5 mm por tableta, suelo plano a 3,8 mm de la mesa, con un pivote de posición en cada onza.
- **Piezas:** 25,26 × 25,26 mm (una onza) o 50,76 × 25,26 mm (rectángulo de dos onzas). Llevan 0,12 mm de holgura por lado.

## Combinaciones

| Versión | Pieza en la posición 4 | Pieza en la posición 5 |
|---|---|---|
| Logo normal | `pieza_onza_geria_pos4` | `pieza_onza_logo_…` |
| Logo ancho | `pieza_rectangulo_logo_…` (ocupa las dos) | |
| Sin logo | `pieza_onza_geria_pos4` | `pieza_onza_geria_pos5` |

Los pivotes de cada posición son distintos: cada pieza solo entra en su sitio y del derecho.

Las juntas caen en el fondo de las ranuras de las onzas y en el canto interior del marco, para que no se vean en el chocolate.

## Imprimir

- `master_doble_la_geria_modular_proyecto.3mf`: el máster, con los mismos ajustes que el molde validado (capa de 0,08 mm, planchado, 5 perímetros, gyroid al 55 %). Hay que volver a pulsar **capa adaptativa**, porque el perfil anterior era de otra pieza. Conviene poner un borde de adherencia estrecho (3–4 mm) o orejas en las esquinas.
- `piezas_master_modular_proyecto.3mf`: onza Geria 4, onza Geria 5, onza con el logo de círculo y rectángulo Saborea Lanzarote. Hay que imprimirlas con **capa fija de 0,08 mm**, sin adaptativa, para que la altura de la superficie coincida con la del máster.

## Probar antes de producir

1. Comprobar que las piezas entran con un ajuste firme. Si entran duras, se lija el canto. Si bailan, se repite con `CLR = 0.08` en `master_doble_modular.py`.
2. Termoformar con todas las piezas puestas y mirar las juntas en la lámina. Si la línea de junta se marca en el marco liso, se rellena con un poco de cera antes de termoformar.
3. Si al desmoldear alguna pieza sale pegada a la lámina, solo hay que volver a colocarla.

## Logo nuevo

```
python pieza_logo_nuevo.py logo.png 1 pieza_onza_logo_cliente.stl     # onza cuadrada
python pieza_logo_nuevo.py logo.png 2 pieza_rectangulo_logo_cliente.stl  # rectángulo de 2 onzas
```

Acepta los mismos ajustes que el generador (por ejemplo, para Saborea: `GERIA_DIL=0.05 GERIA_CANTO=0.035 GERIA_RELIEVE=1.0`).

Ningún logo sin autorización por escrito de su titular.

## Scripts

- `modular_variantes.py`: mapa de alturas de cada variante.
- `master_doble_modular.py`: el máster.
- `pieza_modular.py`: las piezas.
- `hacer_3mf_creality.py`: proyecto 3MF con los ajustes validados.
- `z_ninguno.npz`: tableta sin logo ya calculada.

Los scripts necesitan, en la misma carpeta, `tableta_clasica_geria_gen.py`, `reparar.py`, `hoyos_disposicion.json` y los logos.
