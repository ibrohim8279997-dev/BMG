"""Sound design for «Первый снег»: real CC0 recordings from zvuk/ (see zvuk/источники.md) placed on the picture's timeline
-> sfx.wav (stereo). Usage: python3 sfx.py out.wav"""
import sys, os, subprocess, wave, numpy as np
SR = 44100; N = int(SR * 30); D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'zvuk')
L = np.zeros(N); R = np.zeros(N); cache = {}; LOG = []
def load(name):
    if name not in cache:
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', os.path.join(D, name + '.flac'), '-f', 's16le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True, check=True).stdout
        x = np.frombuffer(raw, '<i2').astype(np.float64) / 32768; x = x / max(1e-9, np.abs(x).max())
        if name not in ('wind', 'fire', 'gust', 'chime', 'beep'): x = x[max(0, np.argmax(np.abs(x) > .03) - 88):]   # hit lands on its frame
        cache[name] = x
    return cache[name]
def rate(x, r):                                   # simple varispeed (pitch + length), for heavier or lighter variants
    return np.interp(np.arange(0, len(x) - 1, r), np.arange(len(x)), x) if r != 1 else x
def add(name, at, g=1.0, pan=0.0, off=0.0, dur=None, r=1.0, fade=.02):
    x = load(name)[int(off * SR):]; x = x[:int(dur * SR)] if dur else x; x = rate(x, r).copy()
    f = min(len(x) // 2, int(fade * SR)); x[:min(64, len(x))] *= np.linspace(0, 1, min(64, len(x)))
    if f: x[-f:] *= np.linspace(1, 0, f)
    LOG.append([round(at, 3), name, round(g, 2)])
    i = int(at * SR); n = min(len(x), N - i)
    if n > 0: L[i:i + n] += x[:n] * g * (1 - max(0, pan)); R[i:i + n] += x[:n] * g * (1 + min(0, pan))

# ambience: winter wind for the whole film (loud outside, softer once the house is warm), gusts on the cuts
w = load('wind')[:N]; t = np.arange(len(w)) / SR
lvl = np.interp(t, [0, 4, 10, 16.4, 20, 26, 30], [.55, .5, .55, .3, .25, .4, .3]); L[:len(w)] += w * lvl; R[:len(w)] += np.roll(w, 900) * lvl
add('gust', 3.4, .45, -.3, dur=2.4, fade=.8); add('gust', 8.5, .4, .3, off=2, dur=2.2, fade=.8); add('gust', 25.6, .5, 0, off=3, dur=2.5, fade=.9)
# 0-4 hook: first snow
add('gust', 0.0, .5, fade=.5, dur=2.0); add('whdeep', 0.2, .3); add('swish', .7, .45, off=.0, dur=1.2); add('chime', .95, .35, -.2, dur=4.5, fade=1.5)
add('swosh', 3.85, .7); add('whdeep', 3.9, .55, r=.85)          # flake over the lens -> whip cut
# 4-10 site: crane beeping far away, the man's steps in the snow, the sign falls
add('clanks', 4.15, .12, -.4, off=.6, dur=1.3, r=.6, fade=.5)   # far crane creaks in the wind
add('whdeep', 4.9, .3, r=1.2)                                   # tilt down from the crane
add('crunch', 5.4, .4, -.2, dur=2.7, fade=.4)
add('swish', 8.4, .3, .3, off=1.5, dur=.7); add('thud', 9.22, 1.0, r=.75); add('drop', 9.24, .5, r=.6); add('crunch1', 9.3, .4, r=.8)
add('whdeep', 8.75, .45, r=.9)                                    # pull-back
add('swipe', 9.7, .35, .2)            # flake lands on the phone, screen wakes
# 10-13 phone: typing, press, rows, materials fly out
for k, T in enumerate([10.7, 11.0]): add('click', T, .3, .1, dur=.08, r=.95 + .1 * k)
add('click', 11.36, .7)
for i, T in enumerate([11.45, 11.75, 12.05, 12.35]): add(('swosh', 'swipe', 'swosh', 'swish')[i], T, (.8, .6, .7, .5)[i], (-.6, .6, -.4, .4)[i], r=(.9, 1.1, .8, 1.2)[i], dur=.6)
# 13-20 house assembles: heavy blocks land, metal, then the windows light up warm
for i, T in enumerate([13.18, 13.98, 14.78, 15.58]): add('drop', T, (.8, .6, .9, .7)[i], (i % 2 - .5) * .3, r=(.7, .8, .62, .75)[i])
add('thud', 13.2, .45, r=.8); add('thud', 14.8, .5, r=.7)
add('clanks', 13.9, .18, .3, off=.1, dur=1.4, fade=.4); add('clanks', 15.4, .15, -.3, off=2.0, dur=1.0, fade=.4)
add('ding', 16.38, 1.0); add('chime', 16.9, .3, .2, off=2, dur=4, fade=1.5)
add('crunch1', 18.6, .25, .3)
add('whdeep', 19.55, .7, r=1.1)                                  # tilt up to the sky
# 20-26 benefits, basket, Click
for i in range(3): add('swipe', 20.0 + i, .8, (-.4, .4, -.4)[i]); add('click', 20.3 + i, .7, dur=.1)
for i in range(4): add('drop', 23.8 + i * .14, .55, (i - 1.5) * .2, r=1.3)
add('thud', 23.9, .5, off=.4, dur=.7); add('swish', 24.25, .7, off=.2, dur=1.4); add('click', 24.5, .7); add('ding', 24.62, .5, r=1.2)
# 26-30 finale: whip, logo, rings, CTA, final zoom with snow crunch
add('whdeep', 25.85, .6); add('swosh', 25.93, .7, r=.8); add('chime', 26.3, .45, off=4.5, dur=3.2, fade=1.5)
add('swipe', 27.6, .45); add('click', 28.25, .55)
add('swish', 29.05, .8, off=.0, dur=.9); add('crunch1', 29.4, 1.0, r=.9)
x = np.stack([L, R], 1); x /= max(1e-9, np.abs(x).max()) / .9
import json; json.dump(sorted(LOG), open(os.path.splitext(sys.argv[1] if len(sys.argv) > 1 else 'sfx.wav')[0] + '_log.json', 'w'), ensure_ascii=False)
with wave.open(sys.argv[1] if len(sys.argv) > 1 else 'sfx.wav', 'wb') as f:
    f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR); f.writeframes((x * 32767).astype('<i2').tobytes())
