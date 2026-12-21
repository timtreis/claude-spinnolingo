#!/usr/bin/env bash
# Rebuild decks/en-es/words.tsv from the original sources.
# Downloads about 80 MB into data-cache/ and streams the 1.1 GB Wiktionary dump
# through a filter, so only ~10 MB of it is kept. Needs curl and python3.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data-cache
cd data-cache

FW=https://raw.githubusercontent.com/hermitdave/FrequencyWords/master/content/2018/es/es_50k.txt
UD=https://raw.githubusercontent.com/UniversalDependencies
WIKT=https://kaikki.org/dictionary/Spanish/kaikki.org-dictionary-Spanish.jsonl

[ -f es_50k.txt ] || curl -sSfL -o es_50k.txt "$FW"
for tb in AnCora:ancora GSD:gsd; do
  name=${tb%%:*}; short=${tb##*:}
  for split in train dev test; do
    f=es_${short}-${split}.conllu
    [ -f "$f" ] || curl -sSfL -o "$f" "$UD/UD_Spanish-$name/master/es_${short}-ud-${split}.conllu"
  done
done
[ -f es_wikt.jsonl ] || curl -sSfL "$WIKT" | python3 ../tools/extract_kaikki.py es_50k.txt > es_wikt.jsonl

python3 ../tools/build_pack.py --freq es_50k.txt --wikt es_wikt.jsonl --ud ./*.conllu \
  --overrides ../tools/overrides/en-es.tsv --top 5000 \
  --out ../decks/en-es/words.tsv --report report.tsv
python3 ../scripts/validate_packs.py ../decks/en-es
