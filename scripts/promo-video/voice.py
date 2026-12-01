"""Russian voice-over for the 30 s promo, synthesised offline with Piper (ru_RU-ruslan, a deep male voice) and shaped phrase by
phrase for emotion: pitch glide (st0 -> st1 semitones), speed (length), loudness and variability. Each phrase is fitted to its
window of the video. Usage: python3 voice.py <voices_dir> <out.wav>   (voices: ru_RU-ruslan-medium.onnx[.json] from rhasspy/piper-voices)"""
import subprocess, sys, tempfile, os, wave
import numpy as np
from piper import PiperVoice, SynthesisConfig

VOICES, OUT = sys.argv[1], sys.argv[2]
SR = 44100; N = int(SR * 30)
voice = PiperVoice.load(os.path.join(VOICES, 'ru_RU-ruslan-medium.onnx')); VSR = voice.config.sample_rate
# (text, start, end, length_scale, gain_dB, variability)
# Clean, single voice: no pitch shifting, no time-stretching, no echo. Intonation comes from the voice model itself
# (punctuation, pace, variability) plus loudness; a phrase that does not fit its window is re-synthesised faster.
P = [
 ('Стройка без лишних трат?!', .35, 1.95, .9, 2.0, 1.0),          # hook: challenge
 ('Да, так можно!', 2.1, 2.95, .85, 2.5, 1.0),                    # surprise + confidence
 ('Ты всё ещё бегаешь по базарам?', 3.1, 4.7, 1.0, -1.0, .9),      # sympathetic question
 ('Сравниваешь цены...', 5.25, 6.6, 1.12, -2.5, .8),              # tired
 ('переплачиваешь...', 6.7, 7.95, 1.2, -3.0, .8),                 # falling, annoyed
 ('А в Би-Эм-Джи — просто!', 8.1, 9.2, .88, 2.0, 1.0),               # delight
 ('Описал дом: сто шестьдесят квадратов, два этажа, Ташкент —', 9.3, 12.4, .85, 1.0, 1.0),
 ('и всё!', 12.45, 13.0, .85, 3.0, 1.0),                           # sharp accent
 ('Смета готова!', 13.1, 14.0, .9, 2.0, 1.0),
 ('Восемьдесят один миллион пятьсот десять тысяч', 14.1, 16.3, 1.0, 1.0, .7),   # clear on the numbers
 ('и ты уже видишь всё: газоблок, цемент, арматуру, кровлю!', 16.4, 19.0, .85, 2.0, 1.0),
 ('Всё в одной корзине.', 19.6, 20.9, 1.0, 0.0, .6),               # calm, businesslike
 ('Оплатил через Клик.', 21.0, 22.4, 1.0, 0.0, .6),
 ('Ждёшь доставку.', 22.6, 23.9, 1.0, 0.0, .6),
 ('Би-Эм-Джи — стройка в одном месте!', 24.2, 26.2, .88, 3.0, 1.0),  # finale: drive
 ('Пиши в директ — рассчитаем твою смету', 26.4, 28.3, .88, 2.5, 1.0),
 ('бесплатно!', 28.4, 29.7, 1.5, 3.0, 1.0),                       # drawn out, "gift"
]
def synth(text, ls, var):
    cfg = SynthesisConfig(length_scale=ls, noise_scale=.667 * (.85 + .3 * var), noise_w_scale=.8 * (.85 + .3 * var), normalize_audio=True)
    return np.concatenate([c.audio_float_array for c in voice.synthesize(text, syn_config=cfg)]).astype(np.float64)
def wav_io(x, sr, filt):
    with tempfile.TemporaryDirectory() as t:
        a, b = os.path.join(t, 'a.wav'), os.path.join(t, 'b.wav')
        with wave.open(a, 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', a, '-af', filt, '-ar', str(SR), b], check=True)
        with wave.open(b) as w: return np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float64) / 32767
def rms(x): return np.sqrt(np.mean(x[np.abs(x) > .02] ** 2)) if np.any(np.abs(x) > .02) else 1e-9
mix = np.zeros(N); cursor = 0.0
for text, a, b, ls, gdb, var in P:
    x = synth(text, ls, var); d = len(x) / VSR
    if d > b - a:                                    # too long for its window: say it faster (still the model's own voice)
        ls2 = max(ls * .7, ls * (b - a) / d * .98); x = synth(text, ls2, var); d = len(x) / VSR
    x = wav_io(x, VSR, f'aresample={SR}:resampler=soxr')
    x = x / rms(x) * .16 * 10 ** (gdb / 20)          # equal loudness, then the emotion offset
    print(f'{a:5.2f}-{b:5.2f} {d:4.2f}s  {text}')
    fade = int(.01 * SR); x[:fade] *= np.linspace(0, 1, fade); x[-fade:] *= np.linspace(1, 0, fade)
    start = max(a, cursor + .06); cursor = start + len(x) / SR   # never overlap the previous phrase
    i = int(start * SR); mix[i:i + len(x)] += x[:N - i]
# the sigh before "Сравниваешь цены": breathy noise swell + fall
rng = np.random.default_rng(3); n = int(.5 * SR); tt = np.linspace(0, 1, n)
br = np.convolve(rng.standard_normal(n), np.ones(6) / 6, 'same') * np.sin(np.pi * tt) ** 1.5 * .09
i = int(4.85 * SR); mix[i:i + n] += br
# clean voice chain over the whole track: cut rumble and boxiness, add a little presence and air, gentle levelling. No echo.
glued = wav_io(mix, SR, 'highpass=f=75,equalizer=f=320:t=q:w=1.2:g=-3,equalizer=f=3200:t=q:w=1:g=2.5,highshelf=f=8000:g=2,acompressor=threshold=0.1:ratio=2.5:attack=10:release=150:makeup=1.4,alimiter=limit=0.95')
with wave.open(OUT, 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(glued[:N], -1, 1) * 32767).astype('<i2').tobytes())
