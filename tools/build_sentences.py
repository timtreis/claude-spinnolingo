#!/usr/bin/env python3
"""Build a pack's sentences.tsv from Tatoeba sentence pairs.

Method
  1. Source: Spanish-English pairs from Tatoeba (CC BY 2.0 FR), as packaged
     by manythings.org/anki with the Tatoeba sentence ids for attribution.
  2. Fit: sentence + " (" + translation + ")" is at most MAX_DISPLAY
     characters, so the spinner keeps Claude's timer on one line in an
     80-column terminal. At least 3 Spanish words.
  3. Filters: no names or other capitalised words inside a sentence, no
     quotes or parentheses, no violence, death, religion or profanity (BLOCK).
  4. Vocabulary: every Spanish word must map to a word in the pack's
     words.tsv (most likely dictionary form, as in build_pack.py), so a
     sentence only uses vocabulary the pack teaches.
  5. Selection: for each pack word, up to PER_WORD sentences containing it,
     preferring sentences whose other words are the most frequent (easiest),
     then the shortest. Each row names the one word it is for.
  6. Overrides: tools/overrides/<pack>.sentences.tsv (sentence, translation)
     fixes translations; "-" drops the sentence.

Usage:
  python3 tools/build_sentences.py --pairs data-cache/spa.txt --words decks/en-es/words.tsv \\
      --freq data-cache/es_50k.txt --wikt data-cache/es_wikt.jsonl --ud data-cache/es_*.conllu \\
      --overrides tools/overrides/en-es.sentences.tsv --out decks/en-es/sentences.tsv
"""

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build_pack as bp  # noqa: E402
from spinnolingo.packs import MAX_SENTENCE_DISPLAY as MAX_DISPLAY  # noqa: E402

PER_WORD = 3
TOKEN = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+")
BLOCK = re.compile(
    r"\b(mat\w*|asesin\w*|kill\w*|murder\w*|suicid\w*|viol[ao]\w*|rape\w*|sex\w*|"
    r"drog\w*|drug\w*|arma|armas|gun\w*|puta\w*|mierda|joder|fuck\w*|shit\w*|"
    r"bitch\w*|cabr[oó]n\w*|idiot\w*|estúpid\w*|stupid\w*|"
    r"muert\w*|muer[eao]\w*|muri\w*|morir\w*|die|dies|dying|dead|death|dios\w*|god\w*)\b", re.I)
ENGLISH_CAPS_OK = {"I", "I'm", "I'll", "I've", "I'd"}


def load_pairs(path):
    """(spanish, english, source ids) with one translation per Spanish sentence."""
    seen = {}
    for line in open(path, encoding="utf-8"):
        cells = line.rstrip("\n").split("\t")
        if len(cells) < 3:
            continue
        en, es = cells[0].strip(), cells[1].strip()
        ids = re.findall(r"#(\d+)", cells[2])
        if es not in seen and len(ids) == 2:
            seen[es] = (en, "tatoeba:%s/%s" % (ids[1], ids[0]))  # Spanish id / English id
    return [(es, en, src) for es, (en, src) in seen.items()]


def plausible(es, en):
    if len(es) + len(en) + 3 > MAX_DISPLAY:
        return False
    if re.search(r"[()\"“”«»\t]", es + en) or BLOCK.search(es + " " + en):
        return False
    es_toks = TOKEN.findall(es)
    if len(es_toks) < 3 or any(t[0].isupper() for t in es_toks[1:]):
        return False
    en_toks = re.findall(r"[A-Za-z']+", en)
    return not any(t[0].isupper() and t not in ENGLISH_CAPS_OK for t in en_toks[1:])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", required=True)
    ap.add_argument("--words", required=True)
    ap.add_argument("--freq", required=True)
    ap.add_argument("--wikt", required=True)
    ap.add_argument("--ud", nargs="+", required=True)
    ap.add_argument("--overrides")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    rank = {}
    for line in open(a.words, encoding="utf-8").read().splitlines()[1:]:
        c = line.split("\t")
        rank[c[0]] = int(c[2])
    freq = bp.load_freq(a.freq)
    freq_of = dict(freq)
    ud, wikt = bp.load_ud(a.ud), bp.load_wikt(a.wikt)
    overrides = {}
    if a.overrides and Path(a.overrides).exists():
        for line in Path(a.overrides).read_text(encoding="utf-8").splitlines():
            if line.strip() and not line.startswith("#"):
                es, tr = line.split("\t")
                overrides[es] = tr

    cache = {}

    def pack_word(token):
        """The pack word for a surface form: its most likely reading, if in the pack."""
        t = token.lower()
        if t not in cache:
            readings = bp.readings(t, ud, wikt, freq_of)
            best = max(readings, key=lambda kv: kv[1])[0][0] if readings else t
            cache[t] = best if best in rank else (t if t in rank else None)
        return cache[t]

    candidates = []
    for es, en, src in load_pairs(a.pairs):
        if es in overrides:
            if overrides[es] == "-":
                continue
            en = overrides[es]
        if not plausible(es, en):
            continue
        words = [pack_word(t) for t in TOKEN.findall(es)]
        if None in words:
            continue
        words = list(dict.fromkeys(words))
        candidates.append((es, en, words, src))

    by_word = defaultdict(list)
    for i, (_, _, words, _) in enumerate(candidates):
        for w in words:
            by_word[w].append(i)
    rows = []
    for w in sorted(by_word, key=rank.get):
        def difficulty(i):
            others = [rank[x] for x in candidates[i][2] if x != w]
            return (max(others, default=0), len(candidates[i][0]), candidates[i][0])
        for i in sorted(by_word[w], key=difficulty)[:PER_WORD]:
            es, en, _, src = candidates[i]
            rows.append((w, es, en, src))
    with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("word\tsentence\ttranslation\tsource\n")
        for row in rows:
            fh.write("\t".join(row) + "\n")
    print("wrote %d rows for %d of %d words" % (len(rows), len(by_word), len(rank)), file=sys.stderr)


if __name__ == "__main__":
    main()
