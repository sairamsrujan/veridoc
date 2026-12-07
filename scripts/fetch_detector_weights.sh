#!/usr/bin/env bash
# Official TruFor and B-Free weights from GRIP-UNINA, checked against the MD5 sums published in
# their READMEs. Nothing is unpacked unless the checksum matches. Licences: non-profit research
# use only (see third_party/TruFor/README.md and third_party/B-Free/LICENSE.txt).
set -euo pipefail
cd "$(dirname "$0")/.."
DEST=third_party/weights
mkdir -p "$DEST"

fetch() {  # name url md5
  local name=$1 url=$2 md5=$3 zip="$DEST/$1.zip"
  if [ -d "$DEST/$name" ]; then echo "$name: already present"; return; fi
  curl -fL --retry 5 --retry-delay 20 --connect-timeout 30 -o "$zip.part" "$url"
  local got; got=$(md5 -q "$zip.part" 2>/dev/null || md5sum "$zip.part" | cut -d' ' -f1)
  if [ "$got" != "$md5" ]; then
    echo "$name: MD5 mismatch ($got != $md5); file deleted" >&2
    rm -f "$zip.part"; return 1
  fi
  mv "$zip.part" "$zip"
  mkdir -p "$DEST/$name" && unzip -q "$zip" -d "$DEST/$name" && rm "$zip"
  echo "$name: ok ($(du -sh "$DEST/$name" | cut -f1))"
}

fetch trufor https://www.grip.unina.it/download/prog/TruFor/TruFor_weights.zip \
  7bee48f3476c75616c3c5721ab256ff8
fetch bfree https://www.grip.unina.it/download/prog/B-Free/weights/BFREE_dino2reg4.zip \
  f3f53fa647848b16cf81c913f148a198
