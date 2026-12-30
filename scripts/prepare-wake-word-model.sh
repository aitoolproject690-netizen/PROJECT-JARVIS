#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MODEL="sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01"
URL="https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/${MODEL}.tar.bz2"
WORK="${RUNNER_TEMP:-/tmp}/jarvis-wake-word"
DEST="$ROOT/android/app/src/main/assets/$MODEL"

mkdir -p "$WORK"
curl --fail --location --retry 3 "$URL" -o "$WORK/model.tar.bz2"
tar -xjf "$WORK/model.tar.bz2" -C "$WORK"
SOURCE="$WORK/$MODEL"

mkdir -p "$DEST"
cp "$SOURCE/encoder-epoch-12-avg-2-chunk-16-left-64.onnx" "$DEST/"
cp "$SOURCE/decoder-epoch-12-avg-2-chunk-16-left-64.onnx" "$DEST/"
cp "$SOURCE/joiner-epoch-12-avg-2-chunk-16-left-64.onnx" "$DEST/"
cp "$SOURCE/tokens.txt" "$DEST/"
cp "$SOURCE/bpe.model" "$DEST/"

python -m pip install --disable-pip-version-check --no-warn-script-location sherpa-onnx sentencepiece pypinyin
printf 'HEY JARVIS\n' > "$WORK/keywords_raw.txt"
sherpa-onnx-cli text2token \
  --tokens "$DEST/tokens.txt" \
  --tokens-type bpe \
  --bpe-model "$DEST/bpe.model" \
  "$WORK/keywords_raw.txt" "$DEST/keywords.txt"

test -s "$DEST/keywords.txt"
echo "Prepared local wake-word model:"
ls -lh "$DEST"
