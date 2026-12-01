#!/usr/bin/env bash
# Builds docs/promo/bmg-reels-30s.mp4. Needs: node + playwright + three (frontend `npm ci`), ffmpeg, python3 + numpy.
set -euo pipefail
cd "$(dirname "$0")"; OUT=${1:-../../docs/promo/bmg-reels-30s.mp4}; TMP=${TMPDIR:-/tmp}/bmg-promo; rm -rf "$TMP"; mkdir -p "$TMP" "$(dirname "$OUT")"
node render.mjs "$TMP/frames" 30
python3 audio.py "$TMP/music.wav"
ffmpeg -y -framerate 30 -i "$TMP/frames/f%05d.png" -i "$TMP/music.wav" -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p -c:a aac -b:a 192k -t 30 -movflags +faststart "$OUT"
