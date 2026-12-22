"""Pieza de logo nueva para el máster doble modular (solo se imprime esta pieza, no el máster).
Uso: python pieza_logo_nuevo.py logo.png 1|2 salida.stl
  1 = onza cuadrada (posición 5, junto a la onza Geria) · 2 = rectángulo de 2 onzas
Ajustes opcionales por variables de entorno, como en el generador: GERIA_DIL, GERIA_HUECOS, GERIA_CANTO, GERIA_RELIEVE, GERIA_NIVELES.
Recuerda: ningún logo sin autorización por escrito de su titular."""
import sys, os, subprocess
logo, n, out = sys.argv[1], sys.argv[2], sys.argv[3]
env = dict(os.environ, GERIA_LOGO=logo, GERIA_LOGO_ONZAS=n)
env.setdefault('GERIA_HUECOS', '1')
tmp = '/tmp/_variante_logo.npz'
subprocess.run([sys.executable, 'modular_variantes.py', 'logo', tmp], check=True, env=env)
subprocess.run([sys.executable, 'pieza_modular.py', tmp, 'logo2' if n == '2' else 'logo1', out], check=True)
