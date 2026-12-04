"""Measured checks for each round (dorabotka.md step 4 + zvuk.md section 7).
Usage: python3 checks.py <frames_dir> <music.wav> <sfx.wav> <voice.wav> <final.mp4>"""
import sys, json, os, wave, subprocess, re, numpy as np
from PIL import Image
FR, MU, FX, VO, MP4 = sys.argv[1:6]; SR = 44100
def ld(f):
    w = wave.open(f); x = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(float) / 32768; return x.reshape(-1, w.getnchannels()).mean(1)
# picture: no black / empty / frozen frames
files = sorted(os.listdir(FR)); prev = None; bad = []
for k, f in enumerate(files[::3]):
    a = np.asarray(Image.open(os.path.join(FR, f)).convert('L').resize((108, 192)), float)
    if a.mean() < 8 or a.std() < 4: bad.append((f, 'black/empty', round(a.mean(), 1)))
    if prev is not None and np.abs(a - prev).mean() < .15: bad.append((f, 'frozen vs previous sample', 0))
    prev = a
print(f'frames: {len(files)}; problems: {bad or "none"}')
# sound 2: each event's onset within one frame (33 ms) of its time, in the effects stem
fx = ld(FX); mu = ld(MU); log = json.load(open(os.path.splitext(FX)[0] + '_log.json'))
env = lambda x, t0, t1: np.sqrt(np.mean(x[max(0, int(t0 * SR)):int(t1 * SR)] ** 2) + 1e-12)
late, quiet = [], []
for at, name, g in log:
    if name in ('wind', 'fire', 'beep', 'chime', 'gust'): continue
    swell = name in ('whdeep', 'swish', 'swosh', 'swipe')        # whooshes swell into the cut: judged by audibility only
    pre, post = env(fx, at - .06, at - .005), max(env(fx, at + d, at + d + .02) for d in (0, .01, .02))
    if not swell and post < pre * 1.25: late.append((at, name))
    # sound 6: the effect is louder than the music bed at that moment (music at 0.36 and effects at 0.75 in the mix)
    if .75 * env(fx, at, at + .12) < .36 * env(mu, at, at + .12) * .7: quiet.append((at, name))
print(f'sfx events: {len(log)}; onset not within a frame: {late or "none"}; masked by music: {quiet or "none"}')
# sound 3/4/5 on the final mix: loudness, true peak, silence
o = subprocess.run(['ffmpeg', '-nostdin', '-i', MP4, '-af', 'ebur128=peak=true,silencedetect=n=-50dB:d=0.4,astats=metadata=0', '-f', 'null', '-'], capture_output=True, text=True).stderr
I = re.findall(r'I:\s+(-?[\d.]+) LUFS', o)[-1]; tp = re.findall(r'Peak:\s+(-?[\d.]+) dBFS', o)[-1]
print(f'mix: {I} LUFS integrated, true peak {tp} dBFS; silences: {re.findall(r"silence_start: ([\d.]+)", o) or "none"}; flat factor: {re.findall(r"Flat factor: ([\d.]+)", o)[-1]}')
p = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,width,height,r_frame_rate:format=duration', '-of', 'compact', MP4], capture_output=True, text=True).stdout
print('file:', ' | '.join(p.split()))
