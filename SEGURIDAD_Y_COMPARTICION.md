# Pastelería 2.0 · Seguridad y compartición (Bloque 1)

Fecha: 2026-11-10. Cada regla de este documento tiene su prueba en `creador_fichas/test_seguridad.py` (26 pruebas).
Copia de seguridad previa: `creador_fichas/_antes_de_claude_2026-11-10_seguridad/`.

## 1. Las tres puertas

| Puerta | Puerto | Quién llega | Para qué |
|---|---|---|---|
| Servidor local (`servidor_codex.py`) | 8765 | Solo este PC (y las Quest por cable USB) | Todo: crear, editar, costes, taller, BrainSpark |
| Portal compartido (`portal_compartido.py`) | 8766 | Personas invitadas, por el túnel de Cloudflare | Ver la web con usuario y contraseña |
| Puerta VR (`vr/servidor_red.py`) | 8443 | Gafas por wifi o invitados a una sala | Solo la experiencia VR |

El túnel (`PUBLICAR_ENLACE_TEMPORAL.cmd`) publica únicamente el portal 8766. El enlace vive mientras la ventana siga abierta y cambia cada vez.

## 2. Qué se expone y a quién

### Sin iniciar sesión
- La pantalla de acceso, la de aceptar invitación y `robots.txt`.
- Nada más: cualquier otra dirección redirige al acceso sin contenido.

### Cuenta de lectura
**Ve:** Catálogo, Fichas, Colección, Glosario, Maridaje, Material, Escuela, Etiquetas, Panadería, Macarons, la experiencia VR, las imágenes de las fichas, las traducciones y el buscador.

**Puede usar:** la calculadora de pan (calcular, temperatura del agua, fricción). Son cálculos; no guardan nada.

**No ve ni puede:**
- Escandallo, lotes, consultoría, taller de moldes, tarta paramétrica, creador de fichas, BrainSpark, profesor virtual.
- Guardar, editar o borrar cualquier cosa.
- El token del servidor local: el portal lo quita de todas las páginas.
- La ruta de la carpeta de moldes del PC, el precio de la silicona y las notas del obrador: el portal las quita de `/api/obrador` y `/api/vr/datos`.

### Cuenta de edición
- Todo lo de lectura, más crear y editar fichas, escandallo, etiquetas, escuela, taller (subir y revisar modelos) y profesor virtual.
- **No puede** abrir Blender ni MoldBoxer en el PC: esas dos acciones quedan reservadas al administrador.
- **No puede** hablar con BrainSpark (nadie puede por el portal).

### Administrador
- Todo lo anterior, más crear invitaciones y abrir MoldBoxer.
- La recuperación de contraseña solo funciona sentado en el PC, nunca por el túnel.

## 3. Reglas que se han añadido

| Regla | Dónde |
|---|---|
| El servidor local solo responde si le llaman como `127.0.0.1:8765` o `localhost:8765`. Corta el ataque de «DNS rebinding», con el que una web maliciosa abierta en el PC podía leer fichas, costes y el token | `servidor_codex.py` |
| En las escrituras se comprueban origen y token **antes** de leer el cuerpo (antes se leían hasta 110 MB primero) | `servidor_codex.py` |
| Los accesos fallidos se cuentan por la IP real que indica Cloudflare: 5 fallos en 15 minutos hacen esperar solo a quien falla | `portal_compartido.py` |
| Tope global de 60 fallos en 15 minutos contra ataques repartidos. Desde el propio PC no se aplica: tú siempre puedes entrar | `portal_compartido.py` |
| Límite de peticiones: 600 por minuto con sesión, 60 por minuto sin sesión | `portal_compartido.py` |
| `X-Robots-Tag: noindex` en todas las respuestas y `robots.txt` que lo prohíbe todo | `portal_compartido.py` |
| Las páginas no se pueden incrustar en otra web (`X-Frame-Options`) | `portal_compartido.py` |
| La lista de lectura ya no acepta prefijos sueltos (`/api/escuelaX` ya no pasa por parecerse a `/api/escuela`) | `portal_compartido.py` |

## 4. Lo que ya estaba bien y se ha comprobado

- Contraseñas guardadas con scrypt, mínimo 12 caracteres.
- Sesión de 12 horas en cookie `HttpOnly`, `SameSite=Strict` y `Secure` por el túnel.
- Invitaciones de un solo uso que caducan a los 7 días.
- Protección CSRF en cerrar sesión, cambiar contraseña y crear invitaciones.
- La puerta VR tiene lista cerrada de rutas y quita el token.

## 5. Riesgo residual

1. **Quien tiene cuenta de edición puede gastar cuota de IA** (crear fichas desde foto, profesor virtual) y subir archivos de hasta 36 MB. Es lo que ese rol necesita; da cuentas de edición solo a personas de confianza.
2. **El visitante ve fichas completas con gramajes.** Es el propósito de la demo. Si algún día hay fichas que no quieras enseñar, hace falta un filtro por ficha, que hoy no existe.
3. **El visitante ve en Etiquetas los datos de empresa** (razón social, dirección, RGSEAA, contacto) si los rellenas. Son los datos que van impresos en una etiqueta.
4. **Los nombres de las imágenes son su huella SHA-256.** No revelan nada del PC; solo identifican el archivo.
5. **Las pestañas que el visitante no puede abrir se le ocultan** (Escandallo, Taller, Tarta paramétrica, Crear ficha). Es comodidad, no la barrera: la barrera es el portal, que responde «Cuenta de lectura» aunque alguien escriba la dirección a mano.
6. **Las páginas usan `script-src 'unsafe-inline'`.** Todo el código va dentro de cada página; quitarlo exige separar los scripts (Bloque 3).
7. **El límite de peticiones vive en memoria:** se reinicia al reiniciar el portal.
8. **Sin revisar a fondo en esta sesión:** las salas VR (`vr/sala.py`) y el WebSocket. Solo se ha leído la lista de rutas de la puerta VR.
9. **Probado con un servidor de pruebas y con Chromium**, no con el túnel real de Cloudflare. La primera vez que lo abras conviene comprobar que un fallo de contraseña desde el móvil no te bloquea en el PC.

## 6. Pendiente de que lo mires tú

`.gitignore` ignora `*.key` y `.env`, pero no he visto reglas para estos archivos, que no deben subirse nunca:

- `creador_fichas/private/` (usuarios, contraseñas cifradas y sesiones)
- `creador_fichas/vr/certificado/sala_clave.txt` (clave de organizador de las salas)

Comprueba si git los sigue (si no sale nada, está bien):

```powershell
cd C:\BRAIN_SPARK_LAB
git ls-files products/pasteleria_2_0/creador_fichas/private products/pasteleria_2_0/creador_fichas/vr/certificado
```

## 7. Antes de abrir el túnel

1. Reinicia el servidor local y el portal para que carguen los cambios.
2. Ejecuta `python -m unittest test_seguridad` en `creador_fichas`: debe decir `OK`.
3. Entra con una cuenta de lectura y comprueba que no ves Escandallo.
4. Cierra la ventana del túnel cuando termines: el enlace deja de existir.
