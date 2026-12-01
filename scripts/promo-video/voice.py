"""Russian voice-over for the 30 s promo, synthesised offline with Piper (ru_RU-ruslan, a deep male voice) and shaped phrase by
phrase for emotion: pitch glide (st0 -> st1 semitones), speed (length), loudness and variability. Each phrase is fitted to its
window of the video. Usage: python3 voice.py <voices_dir> <out.wav>   (voices: ru_RU-ruslan-medium.onnx[.json] from rhasspy/piper-voices)"""
import subprocess, sys, tempfile, os, wave
import numpy as np
from piper import PiperVoice, SynthesisConfig

VOICES, OUT = sys.argv[1], sys.argv[2]
SR = 44100; N = int(SR * 30)
voice = PiperVoice.load(os.path.join(VOICES, 'ru_RU-ruslan-medium.onnx')); VSR = voice.config.sample_rate
# (text, start, end, semitones, length_scale, gain_dB, variability)
# One voice throughout: pitch moves at most about 1.5 semitones and is shifted with formants preserved (rubberband), so the
# timbre — the "who is speaking" — never changes; emotion comes from speed, loudness, phrasing and small pitch steps.
P = [
 ('Стройка без лишних трат?!', .35, 1.95, .8, .9, 2.0, 1.0),          # hook: challenge
 ('Да, так можно!', 2.1, 2.95, 1.0, .85, 2.5, 1.0),                    # surprise + confidence
 ('Ты всё ещё бегаешь по базарам?', 3.1, 4.7, 0.0, 1.0, -1.0, .9),      # sympathetic question
 ('Сравниваешь цены...', 5.25, 6.6, -0.5, 1.12, -2.5, .8),              # tired
 ('переплачиваешь...', 6.7, 7.95, -1.0, 1.2, -3.0, .8),                 # falling, annoyed
 ('А в Бэ Эм Гэ — просто!', 8.1, 9.2, 1.0, .88, 2.0, 1.0),               # delight
 ('Описал дом: сто шестьдесят квадратов, два этажа, Ташкент —', 9.3, 12.4, .5, .85, 1.0, 1.0),
 ('и всё!', 12.45, 13.0, 1.0, .85, 3.0, 1.0),                           # sharp accent
 ('Смета готова!', 13.1, 14.0, 1.0, .9, 2.0, 1.0),
 ('Восемьдесят один миллион пятьсот десять тысяч', 14.1, 16.3, 0.0, 1.05, 1.0, .7),   # slow and clear on the numbers
 ('и ты уже видишь всё: газоблок, цемент, арматуру, кровлю!', 16.4, 19.0, 1.0, .85, 2.0, 1.0),
 ('Всё в одной корзине.', 19.6, 20.9, 0.0, 1.0, 0.0, .6),               # calm, businesslike
 ('Оплатил через Клик.', 21.0, 22.4, 0.0, 1.0, 0.0, .6),
 ('Ждёшь доставку.', 22.6, 23.9, -0.3, 1.0, 0.0, .6),
 ('Бэ Эм Гэ — стройка в одном месте!', 24.2, 26.2, 1.0, .88, 3.0, 1.0),  # finale: drive
 ('Пиши в директ — рассчитаем твою смету', 26.4, 28.3, 1.0, .88, 2.5, 1.0),
 ('бесплатно!', 28.4, 29.7, 1.0, 1.15, 3.0, 1.0),                       # drawn out, "gift"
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
def f0(x, sr):
    """Median pitch of voiced frames (autocorrelation)."""
    fr = int(sr * .04); r = []
    for i in range(0, len(x) - fr, fr // 2):
        q = x[i:i + fr]
        if np.sqrt((q ** 2).mean()) < .03: continue
        c = np.correlate(q, q, 'full')[fr - 1:]; lo, hi = int(sr / 300), int(sr / 60); k = lo + np.argmax(c[lo:hi])
        if c[k] > .45 * c[0]: r.append(sr / k)
    return float(np.median(r)) if r else BASE
BASE = 120.0   # the speaker's register (Hz): every phrase is brought here first, then the emotion offset is added
def rms(x): return np.sqrt(np.mean(x[np.abs(x) > .02] ** 2)) if np.any(np.abs(x) > .02) else 1e-9
mix = np.zeros(N)
for text, a, b, st, ls, gdb, var in P:
    x = synth(text, ls, var); d0 = len(x) / VSR
    nat = f0(x / max(1e-9, np.abs(x).max()), VSR); st = float(np.clip(12 * np.log2(BASE / nat), -3, 3)) + st   # same register, then emotion
    tempo = .72 if text == 'бесплатно!' else min(1.45, max(1.0, d0 / (b - a)))
    x = wav_io(x, VSR, f'aresample={SR},rubberband=pitch={2 ** (st / 12):.4f}:tempo={tempo:.3f}:formant=preserved:pitchq=quality:transients=smooth')
    x = x / rms(x) * .16 * 10 ** (gdb / 20)          # same loudness for every phrase, then the emotion offset
    print(f'{a:5.2f}-{b:5.2f} nat {d0:4.2f}s f0 {nat:4.0f}->{BASE * 2 ** ((st - float(np.clip(12 * np.log2(BASE / nat), -3, 3))) / 12):4.0f} tempo x{tempo:.2f}  {text}')
    fade = int(.015 * SR); x[:fade] *= np.linspace(0, 1, fade); x[-fade:] *= np.linspace(1, 0, fade)
    i = int(a * SR); mix[i:i + len(x)] += x[:N - i]
# the sigh before "Сравниваешь цены": breathy noise swell + fall
rng = np.random.default_rng(3); n = int(.5 * SR); tt = np.linspace(0, 1, n)
br = np.convolve(rng.standard_normal(n), np.ones(6) / 6, 'same') * np.sin(np.pi * tt) ** 1.5 * .09
i = int(4.75 * SR); mix[i:i + n] += br
# one chain over the whole track so every phrase sits in the same "room": high-pass, gentle compression, a short room tail
glued = wav_io(mix, SR, 'highpass=f=80,acompressor=threshold=0.08:ratio=3:attack=8:release=180:makeup=1.6,aecho=0.8:0.5:28|47:0.12|0.07,alimiter=limit=0.95')
with wave.open(OUT, 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(glued[:N], -1, 1) * 32767).astype('<i2').tobytes())
