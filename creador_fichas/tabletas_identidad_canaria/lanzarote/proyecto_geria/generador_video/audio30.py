"""Banda sonora sintetizada (24 s): música instrumental, viento, cortes del cuchillo, picón cayendo, transformación."""
import numpy as np
from scipy.signal import butter, sosfilt
from scipy.io import wavfile

SR, T = 48000, 29.4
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
           (12, [50, 57, 62, 65, 69]), (15, [46, 53, 58, 62, 70]), (18, [43, 55, 58, 62, 67]), (21, [45, 57, 61, 64, 69]), (24, [50, 57, 62, 65, 69, 74])]
for k, (t0, notas) in enumerate(acordes):
    e = env(t0, min(T, t0 + (5.4 if t0 >= 24 else 3.6)), att=1.2, rel=(2.6 if t0 >= 24 else 1.4))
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
# --- timple: cuerda pulsada (Karplus-Strong) con resonancia de caja pequeña
from scipy.signal import lfilter
def timple(m, dur=1.4, brillo=0.6, amp=1.0):
    f = nota(m); N = int(SR / f); d = int(dur * SR)
    x = np.zeros(d); ex = rng.uniform(-1, 1, N)
    ex = lfilter([brillo, 1 - brillo], [1], ex)          # ataque de uña/púa
    x[:N] = ex
    g = 0.996 - 0.002 * max(0, m - 72) / 12
    a = np.zeros(N + 2); a[0] = 1; a[N] = -0.5 * g; a[N + 1] = -0.5 * g
    y = lfilter([1], a, x)
    y = y + 0.6 * bp(y, 350, 700) + 0.4 * bp(y, 1800, 3500)   # cuerpo del timple
    return y * np.minimum(1, np.arange(d) / (0.002 * SR)) * amp
def poner(y, t0, pan, v):
    i0 = int(t0 * SR); k = min(len(y), n - i0)
    if k <= 0: return
    L[i0:i0 + k] += y[:k] * v * (1 - pan); R[i0:i0 + k] += y[:k] * v * pan
arp = [62, 65, 69, 74, 69, 65, 58, 62, 65, 70, 65, 62, 60, 65, 69, 72, 69, 65, 60, 64, 67, 72, 67, 64]
for i in range(56):
    t0 = 0.5 * i
    m = arp[i % len(arp)] + 12 * (12 <= t0 < 20)
    if t0 >= 12: continue
    poner(timple(m, brillo=0.55), t0, 0.35 + 0.3 * (i % 2), 0.11)
    if 12 <= t0 < 24 and i % 2 == 0:                      # punteo en corcheas en la parte central
        poner(timple(arp[(i + 3) % len(arp)] + 12, 0.8, 0.7), t0 + 0.25, 0.6, 0.06)
# rasgueos con el acorde de cada tramo (afinación del timple: G4 C5 E4 A4 D5, voces cercanas)
for t0, notas in acordes:
    voz = sorted(set(60 + (m - 60) % 12 for m in notas))[:5]
    if t0 >= 12: continue
    golpes = [0, 1.0, 1.5, 2.0] if t0 >= 9 else [0, 1.5]
    for g_ in golpes:
        if t0 + g_ > T - 0.5: continue
        abajo = int(g_ * 2) % 2 == 0
        for k, m in enumerate(voz if abajo else voz[::-1]):
            poner(timple(m + 12 * (m < 64), 1.1, 0.75), t0 + g_ + 0.012 * k, 0.5, 0.045 if t0 < 24 else 0.06)

# --- melodía de timple sola (original, aire de isa en 3/4), de 12 s al final
melodia = [(69,1),(72,.5),(70,.5),(69,1), (67,.5),(69,.5),(65,1),(62,1),
           (62,.5),(65,.5),(70,1),(69,.5),(67,.5), (65,1),(67,.5),(65,.5),(62,1),
           (67,1),(70,.5),(69,.5),(67,1), (65,.5),(67,.5),(62,1),(70,1),
           (69,1.5),(67,.5),(65,.5),(64,.5), (61,1),(64,1),(69,1),
           (74,1),(72,.5),(70,.5),(69,1), (65,.5),(64,.5),(62,2),
           (69,1),(65,1),(62,3)]
tm = 12.0; BEAT = 0.5
for m, b in melodia:
    dur = b * BEAT; m2 = m + 12
    if b >= 1.5:                       # nota larga: trémolo de púa, como se toca el timple
        k = 0
        while k * 0.085 < dur - 0.05:
            poner(timple(m2, 0.4, 0.5 + 0.2 * (k % 2)), tm + k * 0.085, 0.5, 0.075 * (1 - 0.25 * (k % 2)))
            k += 1
    else:
        poner(timple(m2, max(0.6, dur + 0.5), 0.62), tm, 0.5, 0.17)
    tm += dur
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
pass
# --- pliegues de cartón y precinto (cierre con la caja)
OFF = 23.4
for fr, a in ((14, .5), (26, .6), (44, .35), (56, .4), (60, .5), (92, .55), (94, .7)):
    t0 = OFF + fr / 30; i0 = int(t0 * SR); d = int(0.25 * SR); s_ = np.arange(d) / SR
    swish = bp(rng.standard_normal(d), 600, 4000) * np.sin(np.pi * np.clip(s_ / 0.25, 0, 1)) * 0.10 * a
    click = bp(rng.standard_normal(d), 1500, 6000) * np.exp(-s_ / 0.008) * 0.25 * a * (fr in (44, 56, 94))
    L[i0:i0 + d] += swish + click; R[i0:i0 + d] += swish * 0.9 + click
i0 = int((OFF + 116 / 30) * SR); s_ = np.arange(n - i0) / SR
v = np.sin(2 * np.pi * 2349 * s_) * np.exp(-s_ * 1.6) * 0.06 + np.sin(2 * np.pi * 1175 * s_) * np.exp(-s_ * 1.2) * 0.05
L[i0:] += v; R[i0:] += v
fade = np.clip((T - t) / 1.6, 0, 1)
mix = np.stack([L, R], 1) * fade[:, None]
mix /= np.abs(mix).max() / 0.89
wavfile.write('banda_30.wav', SR, (mix * 32767).astype(np.int16))
print('ok')
