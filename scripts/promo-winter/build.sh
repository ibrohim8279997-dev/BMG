#!/usr/bin/env bash
# Builds docs/promo/bmg-winter-30s.mp4 («Первый снег»). Needs: node + playwright, ffmpeg, python3 + numpy + piper-tts.
set -euo pipefail
cd "$(dirname "$0")"; OUT=${1:-../../docs/promo/bmg-winter-30s.mp4}; TMP=${TMPDIR:-/tmp}/bmg-winter; mkdir -p "$TMP" "$(dirname "$OUT")"
VOICES=${VOICES:-$TMP/voices}; mkdir -p "$VOICES"
for e in onnx onnx.json; do [ -s "$VOICES/ru_RU-ruslan-medium.$e" ] || curl -sSL -o "$VOICES/ru_RU-ruslan-medium.$e" "https://huggingface.co/rhasspy/piper-voices/resolve/main/ru/ru_RU/ruslan/medium/ru_RU-ruslan-medium.$e"; done
python3 voice.py "$VOICES" "$TMP/voice.wav" subs.json        # also writes the subtitle timings the page reads
python3 music.py "$TMP/music.wav"; python3 sfx.py "$TMP/sfx.wav"
[ -n "${SKIP_FRAMES:-}" ] || { rm -rf "$TMP/frames"; node render.mjs "$TMP/frames" 30; }
# voice ducks the music (not the effects); voice gets a little more level on top
ffmpeg -y -framerate 30 -i "$TMP/frames/f%05d.png" -i "$TMP/music.wav" -i "$TMP/sfx.wav" -i "$TMP/voice.wav" -filter_complex \
 "[3:a]aformat=channel_layouts=stereo,volume=1.6,asplit=2[v][sc];[1:a]volume=0.36[mu];[mu][sc]sidechaincompress=threshold=0.03:ratio=5:attack=15:release=350[m];[2:a]volume=0.75[fx];[m][fx][v]amix=inputs=3:normalize=0,loudnorm=I=-14:TP=-1.2:LRA=9,aresample=44100[a]" \
 -map 0:v -map "[a]" -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p -c:a aac -b:a 192k -t 30 -movflags +faststart "$OUT"
