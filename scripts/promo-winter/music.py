"""Cozy electronic + trap bed for «Первый снег», 110 BPM, synthesised in code (no samples) -> music.wav (stereo).
Form follows the cut: 0-4 bells + pad (snow hook) · 4-10 filtered, sparse (everyone waits) · 10.45 drop (smart ones build)
· 20-26 brighter, rolls on hats · 26-30 finale with a held chord. Usage: python3 music.py out.wav"""
import sys, wave, numpy as np
SR = 44100; DUR = 30.0; N = int(SR * DUR); BPM = 110; BEAT = 60 / BPM; BAR = 4 * BEAT
rng = np.random.default_rng(11); L = np.zeros(N); R = np.zeros(N)
def add(sig, at, g=1.0, pan=0.0):
    i = int(at * SR); n = min(len(sig), N - i)
    if n > 0 and i >= 0: L[i:i + n] += sig[:n] * g * (1 - max(0, pan)); R[i:i + n] += sig[:n] * g * (1 + min(0, pan))
def env(n, a, d): x = np.arange(n) / SR; return np.minimum(x / a, 1) * np.exp(-x / d)
def lp(x, fc):                                   # one-pole low-pass
    a = np.exp(-2 * np.pi * fc / SR); y = np.empty_like(x); s = 0.0
    for i in range(len(x)): s = (1 - a) * x[i] + a * s; y[i] = s
    return y
hz = lambda m: 440 * 2 ** ((m - 69) / 12)
# warm progression in C: Fmaj9 · G6 · Em7 · Am9 (one bar each)
CH = [[53, 57, 60, 64, 67], [55, 59, 62, 64, 69], [52, 55, 59, 62, 67], [57, 60, 64, 67, 71]]
ROOT = [41, 43, 40, 45]
def rhodes(m, d):                                # soft electric piano: FM tine + body, slow tremolo
    n = int(d * SR); x = np.arange(n) / SR; f = hz(m)
    s = np.sin(2 * np.pi * f * x + 1.2 * np.exp(-x * 6) * np.sin(2 * np.pi * f * 2 * x)) + .25 * np.sin(2 * np.pi * f * 2 * x) * np.exp(-x * 3)
    return s * env(n, .006, .9) * (1 + .12 * np.sin(2 * np.pi * 4.5 * x)) * .09
def pad(ms, d):
    n = int(d * SR); x = np.arange(n) / SR; s = np.zeros(n)
    for m in ms:
        for dt in (-.11, .0, .12): s += ((x * hz(m) * 2 ** (dt / 12)) % 1 * 2 - 1)
    s = lp(s, 900); a = np.minimum(1, x / .6) * np.minimum(1, (d - x) / .5); return s * a * .018
def bell(m):                                     # music-box bell for the snow
    n = int(1.4 * SR); x = np.arange(n) / SR; f = hz(m)
    return (np.sin(2 * np.pi * f * x) + .4 * np.sin(2 * np.pi * f * 2.76 * x) * np.exp(-x * 5)) * env(n, .002, .45) * .11
def k808(m, d=.9):
    n = int(d * SR); x = np.arange(n) / SR; f = hz(m) * (1 + 1.6 * np.exp(-x * 40))
    return np.tanh(2.2 * np.sin(2 * np.pi * np.cumsum(f) / SR)) * env(n, .002, .45) * .5
def kick():
    n = int(.3 * SR); x = np.arange(n) / SR; f = 48 + 120 * np.exp(-x * 30); return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, .001, .1) * .9
def snap():
    n = int(.18 * SR); s = np.diff(rng.standard_normal(n), prepend=0); s = s - lp(s, 1200); return s * env(n, .001, .045) * .55
def hat(d=.025): n = int(.06 * SR); s = np.diff(np.diff(rng.standard_normal(n), prepend=0), prepend=0); return s * env(n, .0005, d) * .07
def vinyl(): n = N; s = (rng.random(n) > .9993) * rng.standard_normal(n) * .08; return lp(s, 3000) + lp(rng.standard_normal(n), 800) * .006

nb = int(DUR / BEAT) + 1
for b in range(nb):
    at = b * BEAT; bar = int(at // BAR) % 4; inbar = b % 4
    if inbar == 0:                                # chord per bar
        for m in CH[bar]: add(pad(CH[bar], BAR + .3) if m == CH[bar][0] else np.zeros(1), at, 1 if at < 26 else 1.4)
        if at >= 3.9: [add(rhodes(m, BAR), at + j * .012, .9 if 4 <= at < 10.4 else 1.2, (j - 2) * .25) for j, m in enumerate(CH[bar][1:])]
    if at < 4.2:                                   # snow bells, arpeggio
        add(bell(CH[bar][(b * 2) % 5] + 24), at, .9, -.4); add(bell(CH[bar][(b * 2 + 2) % 5] + 24), at + BEAT / 2, .7, .4)
    elif at < 10.4:                                # waiting: heartbeat kick, no hats
        if inbar in (0, 2): add(kick(), at, .45)
    else:                                          # drop: trap groove
        drop = at >= 10.45
        if inbar == 0 or (inbar == 2 and b % 8 == 6): add(k808(ROOT[bar] - 12 + 24), at, .9 if at < 26 else 1.0)
        if inbar in (0,) or (b % 8 == 3): add(kick(), at, .8)
        if inbar in (1, 3): add(snap(), at, .8)
        roll = (20 <= at < 26 and inbar == 3) or (at >= 26 and inbar in (2, 3))
        steps = 6 if roll else 2
        for k in range(steps): add(hat(), at + k * BEAT / steps, .9 if k % 2 == 0 else .6, .3)
        if at >= 20 and inbar in (0, 2): add(bell(CH[bar][(b) % 5] + 24), at + BEAT * .75, .5, -.3)
# held final chord and the last hit
for m in CH[0] + [65 + 12]: add(rhodes(m, 3.0), 29.62, 1.4)
add(k808(29 + 12, 2.0), 29.62, 1.0); add(kick(), 29.62, 1.0)
v = vinyl(); L += v; R += v
x = np.stack([L, R], 1); x = np.tanh(x * 1.6); x /= np.abs(x).max() / .85
t = np.arange(N) / SR
duck = np.ones(N)                                 # make room for the key effects: warm ding, basket thud, final crunch
for a, b, d in [(16.3, 17.0, .5), (20.25, 20.5, .6), (21.25, 21.5, .6), (22.25, 22.5, .6), (23.75, 24.25, .55), (29.35, 29.6, .35)]: duck = np.minimum(duck, 1 - (1 - d) * np.clip(np.minimum((t - a) / .05, (b - t) / .15), 0, 1))
x *= duck[:, None]; x *= np.minimum(1, t / .4)[:, None] * np.minimum(1, (DUR - t) / .25)[:, None]
with wave.open(sys.argv[1] if len(sys.argv) > 1 else 'music.wav', 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype('<i2').tobytes())
