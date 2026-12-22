#!/usr/bin/env bash
# Rebuild decks/en-es/words.tsv and sentences.tsv from the original sources.
# Downloads about 90 MB into data-cache/ and streams the 1.1 GB Wiktionary dump
# through a filter, so only ~10 MB of it is kept. Needs curl and python3.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data-cache
cd data-cache

FW=https://raw.githubusercontent.com/hermitdave/FrequencyWords/master/content/2018/es/es_50k.txt
UD=https://raw.githubusercontent.com/UniversalDependencies
WIKT=https://kaikki.org/dictionary/Spanish/kaikki.org-dictionary-Spanish.jsonl
PAIRS=https://www.manythings.org/anki/spa-eng.zip

# Every download goes to a .part file and is renamed only after it succeeds,
# so an interrupted run never leaves a truncated file that a rerun would reuse.
fetch() { curl -sSfL -o "$1.part" "$2" && mv "$1.part" "$1"; }

[ -f es_50k.txt ] || fetch es_50k.txt "$FW"
for tb in AnCora:ancora GSD:gsd; do
  name=${tb%%:*}; short=${tb##*:}
  for split in train dev test; do
    f=es_${short}-${split}.conllu
    [ -f "$f" ] || fetch "$f" "$UD/UD_Spanish-$name/master/es_${short}-ud-${split}.conllu"
  done
done
if [ ! -f es_wikt.jsonl ]; then
  curl -sSfL "$WIKT" | python3 ../tools/extract_kaikki.py es_50k.txt > es_wikt.jsonl.part
  mv es_wikt.jsonl.part es_wikt.jsonl
fi
if [ ! -f spa.txt ]; then
  fetch spa-eng.zip "$PAIRS"
  python3 -c "import zipfile; zipfile.ZipFile('spa-eng.zip').extract('spa.txt')"
fi

python3 ../tools/build_pack.py --freq es_50k.txt --wikt es_wikt.jsonl --ud ./es_*.conllu \
  --overrides ../tools/overrides/en-es.tsv --top 5000 \
  --out ../decks/en-es/words.tsv --report report.tsv
python3 ../tools/build_sentences.py --pairs spa.txt --words ../decks/en-es/words.tsv \
  --freq es_50k.txt --wikt es_wikt.jsonl --ud ./es_*.conllu \
  --overrides ../tools/overrides/en-es.sentences.tsv --out ../decks/en-es/sentences.tsv
python3 ../scripts/validate_packs.py ../decks/en-es
