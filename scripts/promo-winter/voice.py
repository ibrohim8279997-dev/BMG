"""Russian voice-over for the winter promo «Первый снег», synthesised offline with Piper (ru_RU-ruslan, a deep male voice).
Clean, single voice: no pitch shifting, time-stretching or echo; intonation comes from punctuation, pace, variability and loudness.
Each phrase is fitted to its window; the real start/end of every phrase is written to subs.json for the subtitles.
Usage: python3 voice.py <voices_dir> <out.wav> [subs.json]   (voices: ru_RU-ruslan-medium.onnx[.json] from rhasspy/piper-voices)"""
import subprocess, sys, tempfile, os, wave, json
import numpy as np
from piper import PiperVoice, SynthesisConfig

VOICES, OUT = sys.argv[1], sys.argv[2]; SUBS = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'subs.json')
SR = 44100; N = int(SR * 30)
voice = PiperVoice.load(os.path.join(VOICES, 'ru_RU-ruslan-medium.onnx')); VSR = voice.config.sample_rate
# (spoken text, subtitle text, start, end, length_scale, gain_dB, variability). CAPS in subtitles = emphasised word.
P = [
 ('Ооооо...', 'Ооо...', .3, 1.4, 2.5, -1.0, 1.0),                                   # warm wonder
 ('В Ташкенте выпал первый снег!', 'В Ташкенте выпал ПЕРВЫЙ СНЕГ!', 1.45, 3.8, .95, 2.5, 1.0),
 ('А многие думают... стройка — до весны.', 'А многие думают... «стройка — до весны»', 4.35, 6.9, 1.02, -1.0, .8),
 ('И откладывают...', 'И откладывают...', 7.05, 8.6, 1.2, -3.0, .7),                # sad, falling
 ('А умные — уже строят!', 'А УМНЫЕ — УЖЕ СТРОЯТ!', 10.45, 12.3, .9, 3.0, 1.0),      # turn: drive
 ('Представь: за окном снег,', 'Представь: за окном снег,', 12.5, 14.25, 1.0, 0.0, .9),
 ('а ты — в тёплом доме!', 'а ты — в ТЁПЛОМ доме!', 14.35, 16.4, 1.0, 2.0, 1.0),      # lands on the windows lighting up
 ('Газоблок держит тепло,', 'Газоблок держит тепло,', 16.6, 17.95, .9, 1.0, 1.0),
 ('кровля закрыта, утеплитель на месте!', 'кровля закрыта, утеплитель на месте!', 18.0, 19.95, .9, 1.5, 1.0),
 ('Зимой — цены ниже.', 'Зимой — цены НИЖЕ.', 20.2, 21.2, .9, 1.0, .7),
 ('Доставка — быстрее.', 'Доставка — БЫСТРЕЕ.', 21.25, 22.2, .9, 1.0, .7),
 ('К весне — у тебя уже дом!', 'К весне — у тебя уже ДОМ!', 22.3, 24.1, .95, 2.5, 1.0),
 ('Би-Эм-Джи — стройка даже зимой!', 'BMG — стройка даже ЗИМОЙ!', 25.35, 27.05, .9, 3.0, 1.0),
 ('Пиши в директ — рассчитаем зимнюю смету', 'Пиши в директ — рассчитаем зимнюю смету', 27.1, 28.75, .86, 2.0, 1.0),
 ('бесплатно!', 'БЕСПЛАТНО!', 28.75, 29.97, 2.0, 3.0, 1.0),                         # drawn out, "gift"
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
mix = np.zeros(N); cursor = 0.0; subs = []
for text, show, a, b, ls, gdb, var in P:
    x = synth(text, ls, var); d = len(x) / VSR
    if d > b - a:                                    # too long for its window: say it faster (still the model's own voice)
        ls2 = max(ls * .7, ls * (b - a) / d * .98); x = synth(text, ls2, var); d = len(x) / VSR
    x = wav_io(x, VSR, f'aresample={SR}:resampler=soxr')
    x = x / rms(x) * .16 * 10 ** (gdb / 20)          # equal loudness, then the emotion offset
    print(f'{a:5.2f}-{b:5.2f} {d:4.2f}s  {text}')
    fade = int(.01 * SR); x[:fade] *= np.linspace(0, 1, fade); x[-fade:] *= np.linspace(1, 0, fade)
    start = max(a, cursor + .06); cursor = start + len(x) / SR   # never overlap the previous phrase
    i = int(start * SR); mix[i:i + len(x)] += x[:N - i]; subs.append([round(start, 2), round(cursor, 2), show])
for k, sb in enumerate(subs):                        # hold each subtitle until the next phrase (max +0.5 s)
    sb[1] = round(min(subs[k + 1][0] if k + 1 < len(subs) else 30, sb[1] + .5), 2)
json.dump(subs, open(SUBS, 'w'), ensure_ascii=False, indent=0)
# clean voice chain over the whole track: cut rumble and boxiness, add a little presence and air, gentle levelling. No echo.
glued = wav_io(mix, SR, 'highpass=f=75,equalizer=f=320:t=q:w=1.2:g=-3,equalizer=f=3200:t=q:w=1:g=2.5,highshelf=f=8000:g=2,acompressor=threshold=0.1:ratio=2.5:attack=10:release=150:makeup=1.4,alimiter=limit=0.95')
with wave.open(OUT, 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(glued[:N], -1, 1) * 32767).astype('<i2').tobytes())
