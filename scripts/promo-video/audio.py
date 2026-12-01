"""Synthesises the 30 s, 120 BPM electronic/trap-style bed (no voice) -> music.wav. Usage: python3 audio.py out.wav"""
import sys, wave, numpy as np
SR = 44100; DUR = 30.0; N = int(SR * DUR); BPM = 120; BEAT = 60 / BPM
t = np.arange(N) / SR; rng = np.random.default_rng(7); mix = np.zeros(N)
def add(sig, at, gain=1.0):
    i = int(at * SR); n = min(len(sig), N - i)
    if n > 0 and i >= 0: mix[i:i + n] += sig[:n] * gain
def env(n, a, d): x = np.arange(n) / SR; return np.minimum(x / a, 1) * np.exp(-x / d)
def kick(): n = int(.35 * SR); x = np.arange(n) / SR; f = 45 + 110 * np.exp(-x * 28); return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, .002, .12) * 1.4
def clap(): n = int(.25 * SR); x = rng.standard_normal(n); x = np.diff(x, prepend=0); return x * env(n, .001, .05) * .5
def hat(o=.03): n = int(.08 * SR); x = np.diff(rng.standard_normal(n), prepend=0); return x * env(n, .0005, o) * .22
def bass(f, d=.45): n = int(d * SR); x = np.arange(n) / SR; s = np.sin(2 * np.pi * f * x) + .4 * np.sin(4 * np.pi * f * x) + .2 * np.sin(6 * np.pi * f * x); return s * env(n, .005, .25) * .6
def pluck(f, d=.4): n = int(d * SR); x = np.arange(n) / SR; s = sum(np.sin(2 * np.pi * f * k * x) / k for k in (1, 2, 3, 4)); return s * env(n, .002, .12) * .16
def riser(a, b): n = int((b - a) * SR); x = np.linspace(0, 1, n); f = 200 * (20 ** x); s = np.sin(2 * np.pi * np.cumsum(f) / SR) * .12 + np.diff(rng.standard_normal(n), prepend=0) * .1 * x; return s * (x ** 1.5)
def whoosh(c): n = int(.5 * SR); x = np.linspace(0, 1, n); s = np.diff(rng.standard_normal(n), prepend=0) * np.sin(np.pi * x) ** 2; return s * .5
def ding(): n = int(1.6 * SR); x = np.arange(n) / SR; return (np.sin(2 * np.pi * 1760 * x) + .5 * np.sin(2 * np.pi * 2637 * x) + .25 * np.sin(2 * np.pi * 3520 * x)) * env(n, .001, .5) * .5
root = [55.0, 55.0, 65.41, 49.0]  # A1 A1 C2 G1, one per bar
arp = [220.0, 261.63, 329.63, 392.0]
for b in range(int(DUR / BEAT)):
    at = b * BEAT; bar = b // 4; sec = at
    lvl = 0.5 + 0.5 * min(1, sec / 24)
    if sec < 24.0 or True: add(kick(), at, .9 if sec >= 1 else .7)
    if b % 4 in (1, 3) and sec >= 3: add(clap(), at, .8)
    if sec >= 3: add(hat(), at + BEAT / 2, 1)
    if sec >= 8:
        for k in range(4): add(hat(.02), at + k * BEAT / 4, .6)
        add(bass(root[bar % 4]), at, lvl); add(bass(root[bar % 4] * 2, .25), at + BEAT * .75, lvl * .6)
        for k in range(4): add(pluck(arp[(b + k) % 4] * (2 if sec > 24 else 1)), at + k * BEAT / 4 * 1.0, .9)
    elif sec >= 1.5: add(bass(root[bar % 4], .5), at, .6)
for T in (3.0, 8.0, 18.0, 24.0): add(whoosh(T), T - .25, 1)
add(riser(0.0, 1.0), 0.0, .5); add(riser(21.5, 24.0), 21.5, 1); add(riser(26.5, 29.5), 26.5, 1)
add(kick(), 0.0, 1.5); add(ding(), 29.55, 1)
mix = np.tanh(mix * .9); mix /= max(1e-9, np.abs(mix).max()) / .89
fade = np.minimum(1, (DUR - t) / .15); mix *= fade
with wave.open(sys.argv[1] if len(sys.argv) > 1 else 'music.wav', 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32767).astype('<i2').tobytes())
