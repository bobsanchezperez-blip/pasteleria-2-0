# Pastelería 2.0 · Sistema de diseño (Bloque 3)

Fecha: 2026-11-10. La fuente única es `creador_fichas/ESTILO_COMUN.css`; lo vigila `creador_fichas/test_estilo.py` (13 pruebas).
Copia de seguridad previa: `creador_fichas/_antes_de_claude_2026-11-10_estilo_comun/`.

## Cómo funciona

- El servidor inserta `ESTILO_COMUN.css` delante del `<style>` de cada página que lleva `data-ui` en `<html>`. Va dentro de la página, igual que el traductor: no hay ruta nueva ni cambio en la política de contenido, y funciona tal cual por el portal.
- **Las variables** (colores y tipografías) valen para todas esas páginas.
- **Cada componente es opcional.** Una página lo recibe solo si lo nombra: `<html lang="es" data-ui="base titulo card btn">`. Así la Colección puede seguir usando `.card` para sus tarjetas con foto sin que la tarjeta común la altere.
- Los componentes no suman prioridad: cualquier regla escrita en la página gana a la común. Para ajustar un detalle en una página basta con escribir solo la propiedad que cambia.

## Variables

| Variable | Valor | Uso |
|---|---|---|
| `--ground` | `#12100E` | Fondo de página |
| `--surface` | `#1C1916` | Tarjetas |
| `--raised` | `#26211D` | Elementos sobre una tarjeta |
| `--line` | `#3A332C` | Bordes |
| `--text` | `#F3ECE4` | Texto |
| `--muted` | `#B3A595` | Texto secundario |
| `--gold`, `--gold-deep` | `#D9A36C`, `#B07A45` | Acento |
| `--ok`, `--warn`, `--bad`, `--blue` | verde, naranja, rojo, azul | Avisos |
| `--ensayo`, `--probada`, `--liberada` | `#E3B65E`, `#93B9D0`, `#8FD0A2` | Estado de una ficha |
| `--display`, `--sans` | serif de títulos, sans de texto | Tipografía |

## Componentes

| Nombre en `data-ui` | Qué da | Páginas que lo usan |
|---|---|---|
| `base` | Caja, cuerpo de página, foco visible | 11 |
| `kicker` | Antetítulo en mayúsculas doradas | 11 |
| `titulo` | `h1` y su énfasis | 9 |
| `lead` | Entradilla | 9 |
| `pagina` | Ancho y márgenes de `main` | 9 |
| `card` | Tarjeta | 8 |
| `subtitulo` | `h3` de sección | 6 |
| `msg` | Mensajes de guardado y error | 6 |
| `pill` | Etiqueta redonda | 6 |
| `btn` | Botón principal, secundario y desactivado | 5 |
| `controles` | Los campos heredan la letra | 5 |
| `hint`, `muted` | Texto de ayuda y atenuado | 5 y 5 |
| `campo` | Campo de formulario con su rótulo | 4 |
| `tabla` | Tablas y filas seleccionables | 4 |
| `vistas` | Pestañas internas de una página | 4 |
| `estado` | Colores de ensayo, probada y liberada | 1 |

## Cambios visibles (decididos, no accidentales)

Se unificaron hacia la variante más usada:

- **Título `h1`:** Glosario, Maridaje y Material lo tenían un 10 % más grande; ahora es igual en todas. Escuela, Macarons y Taller reparten mejor las líneas de un título largo.
- **Interlineado:** Escuela y Glosario pasan de 1,55 a 1,5.
- **Entradilla:** Maridaje y Material pasan a 72 caracteres de ancho.
- **Botón:** en Panadería, «Practicar en el obrador virtual» ya no sale subrayado.
- **Tarjeta:** Macarons y Tarta paramétrica ganan 2 px de relleno.
- **Detalles de 1 px o menos:** texto de ayuda en Escuela y Taller, `h3` en Taller, texto atenuado en Tarta paramétrica.

Todo lo demás quedó idéntico: se compararon 48 capturas (13 vistas y sus pestañas internas, en portátil y móvil) antes y después de mover el CSS, sin un solo píxel de diferencia.

## Impresión de una ficha

- Antes, «Imprimir / PDF» desde una ficha imprimía el recetario entero: **126 páginas**.
- Ahora imprime **solo la ficha abierta** (4 páginas las sencillas, 7 las más largas). Desde la portada del recetario se sigue imprimiendo todo.
- El cambio está en `fichas/build.py` y aplicado a mano, idéntico, en `FICHAS_PRODUCCION.html`. No se regeneró el recetario.

## Lo que no se ha hecho

1. **Una ficha no cabe en una o dos hojas.** Con maridaje y material incluidos ocupa de 4 a 7. Bajar a 2 exige decidir qué secciones no se imprimen; es decisión tuya.
2. **Modo claro:** pendiente, como se acordó. Quedan colores escritos a mano en las páginas.
3. **`CREADOR_FICHAS.html`** conserva su tema claro propio y no usa la hoja común.
4. **`FICHAS_PRODUCCION.html`** (las fichas) tiene su propio estilo dentro de `build.py`; no usa la hoja común.
5. **`FICHAS_PRODUCCION_MOVIL.html` y su `.zip`** no llevan el cambio de impresión; lo tomarán la próxima vez que ejecutes `build.py`.
6. **Las variantes con otro significado se respetan:** `.card` y `.btn` en Colección, `.pill` en Maridaje, `.btn` y los campos en Tarta paramétrica.
7. **La comparación de capturas cubre el estado inicial de cada vista.** No cubre diálogos, filas seleccionadas ni contenido que aparece tras pulsar algo.

## Cómo añadir o cambiar algo

- **Cambiar un color o un componente en toda la web:** edita `ESTILO_COMUN.css`. No hace falta reiniciar: el servidor lo lee en cada petición.
- **Usar un componente en una página:** añade su nombre a `data-ui` y borra de la página las reglas que repita.
- **Ajuste solo en una página:** escribe en ella la propiedad que cambia.
- Después, `python -m unittest test_estilo` debe decir `OK`.
