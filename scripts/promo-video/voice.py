"""Russian voice-over for the 30 s promo, synthesised offline with Piper (ru_RU-ruslan, a deep male voice) and shaped phrase by
phrase for emotion: pitch glide (st0 -> st1 semitones), speed (length), loudness and variability. Each phrase is fitted to its
window of the video. Usage: python3 voice.py <voices_dir> <out.wav>   (voices: ru_RU-ruslan-medium.onnx[.json] from rhasspy/piper-voices)"""
import subprocess, sys, tempfile, os, wave
import numpy as np
from piper import PiperVoice, SynthesisConfig

VOICES, OUT = sys.argv[1], sys.argv[2]
SR = 44100; N = int(SR * 30)
voice = PiperVoice.load(os.path.join(VOICES, 'ru_RU-ruslan-medium.onnx')); VSR = voice.config.sample_rate
# (text, start, end, st0, st1, length_scale, gain, variability)  st = semitone shift; <1 length = faster
P = [
 ('Стройка без лишних трат?!', .35, 1.95, 1.5, 3.5, .85, 1.25, 1.0),                 # hook: challenge, rising
 ('Да, так можно!', 2.1, 2.95, 3.0, 1.0, .8, 1.35, 1.0),                              # surprise + confidence
 ('Ты всё ещё бегаешь по базарам?', 3.1, 4.7, -.5, 1.5, 1.0, .85, .9),                # sympathetic question
 ('Сравниваешь цены...', 5.25, 6.6, -1.0, -2.5, 1.15, .8, .8),                        # tired
 ('переплачиваешь...', 6.7, 7.95, -2.0, -4.5, 1.3, .75, .8),                          # falling, annoyed
 ('А в Бэ Эм Гэ — просто!', 8.1, 9.2, 2.0, 3.5, .85, 1.25, 1.0),                       # delight
 ('Описал дом: сто шестьдесят квадратов, два этажа, Ташкент —', 9.3, 12.4, 1.0, 1.5, .8, 1.1, 1.0),
 ('и всё!', 12.45, 13.0, 4.0, 2.0, .75, 1.45, 1.0),                                   # sharp accent
 ('Смета готова!', 13.1, 14.0, 3.0, 2.0, .85, 1.25, 1.0),
 ('Восемьдесят один миллион пятьсот десять тысяч', 14.1, 16.3, 0.0, 0.5, 1.1, 1.1, .7),  # slow and clear on the numbers
 ('и ты уже видишь всё: газоблок, цемент, арматуру, кровлю!', 16.4, 19.0, 2.0, 3.0, .8, 1.25, 1.0),
 ('Всё в одной корзине.', 19.6, 20.9, 0.0, -.5, 1.0, 1.0, .6),                         # calm, businesslike, each one a hit
 ('Оплатил через Клик.', 21.0, 22.4, 0.0, -.5, 1.0, 1.0, .6),
 ('Ждёшь доставку.', 22.6, 23.9, 0.0, -1.0, 1.0, 1.0, .6),
 ('Бэ Эм Гэ — стройка в одном месте!', 24.2, 26.2, 3.0, 4.5, .85, 1.4, 1.0),            # finale: loud, drive
 ('Пиши в директ — рассчитаем твою смету', 26.4, 28.3, 2.0, 2.5, .85, 1.3, 1.0),
 ('бесплатно!', 28.4, 29.7, 3.0, 5.5, 1.7, 1.35, 1.0),                                  # stretched, "gift" emotion
]
def synth(text, ls, var):
    cfg = SynthesisConfig(length_scale=ls, noise_scale=.667 * (.8 + .5 * var), noise_w_scale=.8 * (.8 + .5 * var), normalize_audio=True)
    x = np.concatenate([c.audio_float_array for c in voice.synthesize(text, syn_config=cfg)]).astype(np.float64)
    return x
def glide(x, st0, st1):
    """Resample with a playback rate gliding st0 -> st1 semitones (changes pitch and, a little, duration)."""
    rate = 2 ** (np.linspace(st0, st1, 400) / 12); n = len(x)
    pos = [0.0]
    while pos[-1] < n - 1:
        pos.append(pos[-1] + rate[min(399, int(pos[-1] / n * 400))])
    return np.interp(np.array(pos), np.arange(n), x)
def to_sr(x): return np.interp(np.arange(int(len(x) * SR / VSR)) / SR * VSR, np.arange(len(x)), x)
def fit(x, maxdur):
    d = len(x) / SR
    if d <= maxdur: return x
    f = min(1.45, d / maxdur); print(f'  fit x{f:.2f}')
    with tempfile.TemporaryDirectory() as t:
        a, b = os.path.join(t, 'a.wav'), os.path.join(t, 'b.wav')
        with wave.open(a, 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', a, '-filter:a', f'atempo={f}', b], check=True)
        with wave.open(b) as w: return np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float64) / 32767
def slow(x, f):
    with tempfile.TemporaryDirectory() as t:
        a, b = os.path.join(t, 'a.wav'), os.path.join(t, 'b.wav')
        with wave.open(a, 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', a, '-filter:a', f'atempo={f}', b], check=True)
        with wave.open(b) as w: return np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float64) / 32767
mix = np.zeros(N)
for text, a, b, s0, s1, ls, gain, var in P:
    r = 2 ** (((s0 + s1) / 2) / 12)
    x = glide(synth(text, ls * r, var), s0, s1)       # synth slower by the pitch rate so duration stays as intended
    x = to_sr(x); x = x / max(1e-9, np.abs(x).max()) * .7 * min(1.0, gain)
    x = np.tanh(x * gain * 1.4) / np.tanh(1.4)       # emphasis: louder phrases get a bit of saturation
    x = np.concatenate([x[:int(.01 * SR)] * 0, x])[int(.01 * SR):]
    d0 = len(x) / SR; x = fit(x, b - a)
    if text == 'бесплатно!': x = slow(x, .72)       # the "gift" word, drawn out
    print(f'{a:5.2f}-{b:5.2f} nat {d0:4.2f}s  {text}')
    fade = int(.012 * SR); x[:fade] *= np.linspace(0, 1, fade); x[-fade:] *= np.linspace(1, 0, fade)
    i = int(a * SR); mix[i:i + len(x)] += x[:N - i]
# the sigh before "Сравниваешь цены": breathy noise swell + fall
rng = np.random.default_rng(3); n = int(.5 * SR); tt = np.linspace(0, 1, n)
br = np.convolve(rng.standard_normal(n), np.ones(6) / 6, 'same') * np.sin(np.pi * tt) ** 1.5 * .09
i = int(4.75 * SR); mix[i:i + n] += br
# gentle presence: high-pass 80 Hz, light compression
mix = mix - np.convolve(mix, np.ones(int(SR / 80)) / int(SR / 80), 'same')
mix = np.tanh(mix * 1.2) / .83
with wave.open(OUT, 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(mix, -1, 1) * 32767).astype('<i2').tobytes())
