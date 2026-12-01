#!/usr/bin/env bash
# Builds docs/promo/bmg-reels-30s.mp4. Needs: node + playwright + three (frontend `npm ci`), ffmpeg, python3 + numpy.
set -euo pipefail
cd "$(dirname "$0")"; OUT=${1:-../../docs/promo/bmg-reels-30s.mp4}; TMP=${TMPDIR:-/tmp}/bmg-promo; rm -rf "$TMP"; mkdir -p "$TMP" "$(dirname "$OUT")"
node render.mjs "$TMP/frames" 30
python3 audio.py "$TMP/music.wav"
# Russian voice-over (Piper, offline): the model is downloaded once from Hugging Face
VOICES=${VOICES:-$TMP/voices}; mkdir -p "$VOICES"
for e in onnx onnx.json; do [ -s "$VOICES/ru_RU-ruslan-medium.$e" ] || curl -sSL -o "$VOICES/ru_RU-ruslan-medium.$e" "https://huggingface.co/rhasspy/piper-voices/resolve/main/ru/ru_RU/ruslan/medium/ru_RU-ruslan-medium.$e"; done
python3 voice.py "$VOICES" "$TMP/voice.wav"
ffmpeg -y -framerate 30 -i "$TMP/frames/f%05d.png" -i "$TMP/music.wav" -i "$TMP/voice.wav" -filter_complex "[1:a][2:a]sidechaincompress=threshold=0.02:ratio=10:attack=15:release=350[m];[m]volume=0.9[m2];[2:a]volume=1.5[v];[m2][v]amix=inputs=2:normalize=0,alimiter=limit=0.95[a]" -map 0:v -map "[a]" -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p -c:a aac -b:a 192k -t 30 -movflags +faststart "$OUT"
