"""Banda sonora sintetizada (24 s): música instrumental, viento, cortes del cuchillo, picón cayendo, transformación."""
import numpy as np
from scipy.signal import butter, sosfilt
from scipy.io import wavfile

SR, T = 48000, 24.0
n = int(SR * T); t = np.arange(n) / SR
rng = np.random.default_rng(1)
def lp(x, f, o=2): return sosfilt(butter(o, f, 'low', fs=SR, output='sos'), x)
def hp(x, f, o=2): return sosfilt(butter(o, f, 'high', fs=SR, output='sos'), x)
def bp(x, a, b, o=2): return sosfilt(butter(o, [a, b], 'band', fs=SR, output='sos'), x)
def env(a, b, att=0.5, rel=0.8):
    e = np.zeros(n); i0, i1 = int(a * SR), int(b * SR)
    seg = np.arange(i1 - i0) / SR
    e[i0:i1] = np.minimum(1, seg / att) * np.minimum(1, (b - a - seg) / rel)
    return np.clip(e, 0, 1)
def nota(m): return 440 * 2 ** ((m - 69) / 12)

L = np.zeros(n); R = np.zeros(n)
# --- pad de cuerdas: Re m - Si b - Fa - Do - Re m - Si b - Sol m - La
acordes = [(0, [50, 57, 62, 65]), (3, [46, 53, 58, 62]), (6, [53, 57, 60, 65]), (9, [48, 55, 60, 64]),
           (12, [50, 57, 62, 65, 69]), (15, [46, 53, 58, 62, 70]), (18, [43, 55, 58, 62, 67]), (21, [45, 57, 61, 64, 69])]
for k, (t0, notas) in enumerate(acordes):
    e = env(t0, min(T, t0 + 3.6), att=1.2, rel=1.4)
    for m in notas:
        f = nota(m)
        for det, pan in ((-0.25, 0.3), (0.25, 0.7)):
            ph = 2 * np.pi * (f + det) * t + rng.uniform(0, 6.28)
            saw = 2 * ((ph / (2 * np.pi)) % 1) - 1
            v = lp(saw * e, 900 + 1800 * (t0 >= 12)) * 0.022
            L += v * (1 - pan); R += v * pan
# volumen general: crece en la transformación
vol = 0.55 + 0.45 * np.clip((t - 10) / 6, 0, 1) - 0.15 * np.clip((t - 16) / 2, 0, 1)
L *= vol; R *= vol
# --- arpegio de piano suave
arp = [62, 65, 69, 74, 69, 65, 58, 62, 65, 70, 65, 62, 60, 65, 69, 72, 69, 65, 60, 64, 67, 72, 67, 64]
for i in range(48):
    t0 = 0.5 * i
    m = arp[i % len(arp)] + (12 if 12 <= t0 < 20 else 0)
    i0 = int(t0 * SR); dur = int(1.6 * SR); s = np.arange(min(dur, n - i0)) / SR
    tone = (np.sin(2 * np.pi * nota(m) * s) + 0.3 * np.sin(4 * np.pi * nota(m) * s)) * np.exp(-s * 3.2) * 0.05
    pan = 0.35 + 0.3 * (i % 2)
    L[i0:i0 + len(s)] += tone * (1 - pan); R[i0:i0 + len(s)] += tone * pan
# --- viento del vuelo
wind = lp(rng.standard_normal(n), 500) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.35 * t)) * env(0, 4.6, 0.8, 1.2) * 0.35
L += wind; R += lp(rng.standard_normal(n), 500) * env(0, 4.6, 0.8, 1.2) * 0.3
# --- cuchillo: cuatro cortes
for i in range(4):
    t0 = (125 + 28 * i) / 30
    i0 = int(t0 * SR); d = int(0.85 * SR); s = np.arange(d) / SR
    e = np.minimum(1, s / 0.04) * np.exp(-s * 3.5)
    shh = bp(rng.standard_normal(d), 2500, 9000) * e * 0.35
    ring = np.sin(2 * np.pi * (2600 + 900 * s) * s) * np.exp(-s * 6) * 0.06
    L[i0:i0 + d] += shh + ring; R[i0:i0 + d] += shh * 0.8 + ring
# --- picón cayendo
for k in range(180):
    t0 = rng.uniform(8.4, 11.5); i0 = int(t0 * SR); d = int(0.03 * SR)
    c = hp(rng.standard_normal(d), 1500) * np.exp(-np.arange(d) / (0.006 * SR)) * rng.uniform(0.02, 0.07)
    p = rng.uniform(0.2, 0.8)
    L[i0:i0 + d] += c * (1 - p); R[i0:i0 + d] += c * p
# --- transformación: subida y destello
rise = bp(rng.standard_normal(n), 300, 6000) * np.clip((t - 12) / 4, 0, 1) ** 2 * (t < 16.2) * 0.18
tone = np.sin(2 * np.pi * (220 * 2 ** (np.clip(t - 12, 0, 4) / 2)) * t) * np.clip((t - 12) / 4, 0, 1) * (t < 16.2) * 0.05
L += rise + tone; R += rise + tone
# --- golpe grave al posarse y campanilla con el texto
for t0, f, dec, a in ((20.4, 55, 2.5, 0.5), (21.5, 1568, 1.5, 0.08), (22.4, 2093, 1.5, 0.06)):
    i0 = int(t0 * SR); s = np.arange(n - i0) / SR
    v = np.sin(2 * np.pi * f * s) * np.exp(-s * dec) * a
    L[i0:] += v; R[i0:] += v
# final
fade = np.clip((T - t) / 1.2, 0, 1)
mix = np.stack([L, R], 1) * fade[:, None]
mix /= np.abs(mix).max() / 0.89
wavfile.write('banda.wav', SR, (mix * 32767).astype(np.int16))
print('ok')
