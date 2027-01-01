# Pórtico pulverizador de manteca de cacao

Máquina de sobremesa de 3 ejes (X, Y, Z) que pinta tabletas de chocolate ya desmoldadas con manteca de cacao de 4 colores. Las tabletas entran por la izquierda en una cinta transportadora, se paran bajo el cabezal, se pintan y salen por la derecha.

Diseño 3D editable (privado): https://claude.ai/artifact/DmEn9wAzniPRrU68no3rY7

## Datos principales

- Tabletas: 157 × 80,5 mm, avance a pasos con sensor fotoeléctrico y guías laterales (sin cámara).
- Cabezal: 4 válvulas de pulverización por aire en cuadrado de 52 mm, cada una con vaso inoxidable de 30 mL calefactado (banda de 20 W máx.) y termostato de corte KSD301 de 65 °C en serie.
- Ejes: X e Y por correa GT2 y guías MGN12; Z por husillo T8 × 2 de una entrada (el T8 × 8 de la Ender no sirve: no sujeta el cabezal sin corriente).
- Cinta: banda PU blanca alimentaria de 120 mm, túneles de entrada y salida de 150 mm.
- Seguridad: cabina de policarbonato con puerta con interruptor de lengüeta 2 NC, seta de emergencia, relé de seguridad que corta drivers, calentadores y válvula de descarga de aire, base IEC con fusible e interruptor, portafusibles por circuito, toma de tierra en caja, tapa, bandeja y bastidor de la cinta.
- Electrónica: fuente Mean Well LRS-350-24, placa Creality 4.2.2 + driver TMC2209 para la cinta, controlador de temperatura de 4 canales.

## Carpetas

- `01_modelo/`: STEP del conjunto y STEP de cada pieza de taller (`piezas_taller/`).
- `02_planos/`: DXF de las piezas de chapa para corte láser. Los planos acotados de cada pieza están en la pestaña "Build it" del diseño (botón "Show drawing").
- `03_impresion_ender3v2/`: las dos bandejas de piezas de PETG para la Ender 3 V2 (PETG a 240 °C como máximo; cinco piezas llevan soportes). Imprimirlas antes de desmontar nada de la Ender.
- `04_esquemas/`: esquema eléctrico y neumático completo, con el mantenimiento.
- `05_compras/`: lista de compra completa (todo como compra nueva; la columna "Nota" indica qué impresora podría aportar la pieza).
- `06_registro/`: documentación para el registro (pendiente).

## Pendiente

- Prueba de resistencia de los soportes de PETG y de las patas de la cinta.
- Presupuesto con proveedores.
- Memoria técnica para el registro.
- Prueba manual del color con aerógrafo sobre tableta fría antes de fabricar.

Nada de esto se ha construido ni probado. Antes de conectar la máquina, una persona cualificada debe revisar el diseño, sobre todo la parte eléctrica y la neumática.
