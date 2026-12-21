#!/usr/bin/env python3
"""Build a pack's words.tsv from frequency, treebank and Wiktionary data.

Method
  1. Frequency: surface-form counts from an OpenSubtitles-based list
     (FrequencyWords, CC BY-SA 4.0). Subtitles approximate everyday speech.
  2. Disambiguation: for each surface form, P(lemma, POS | form) is estimated
     from hand-annotated Universal Dependencies treebanks (UD Spanish AnCora,
     CC BY 4.0, and UD Spanish GSD, CC BY-SA 4.0). Each form's count is split
     over its readings by these probabilities; readings under 5% are ignored.
     Forms seen fewer than MIN_UD times in the treebanks fall back to
     Wiktionary "form of" links, split in proportion to each candidate
     lemma's own frequency.
  3. Units: verbs, nouns, adjectives and determiners are counted as
     dictionary forms (fue -> ser, casas -> casa, muchas -> mucho). Articles
     and pronouns keep their surface form (la, los, me, se) because learners
     need those forms individually.
  4. Gloss: the first Wiktionary sense (en.wiktionary, CC BY-SA 4.0) of the
     matching part of speech that is not archaic, obsolete, rare or a form-of,
     shortened to its first comma/semicolon segment without parentheses.
     Words whose main sense is vulgar or offensive are dropped.
  5. One row per word: ranked by its total count over all parts of speech
     and labelled with the most frequent one.
  6. Overrides: tools/overrides/<pack>.tsv (word, pos, translation) replaces
     glosses that do not work as short translations. "-" drops the entry.
     Overrides are original work by the pack maintainers.

Usage:
  python3 tools/build_pack.py --freq data-cache/es_50k.txt --wikt data-cache/es_wikt.jsonl \
      --ud data-cache/*.conllu --overrides tools/overrides/en-es.tsv \
      --top 5000 --out decks/en-es/words.tsv --report data-cache/report.tsv
"""

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from spinnolingo.packs import MAX_TRANSLATION, MAX_WORD  # noqa: E402

MIN_UD = 3
MIN_SHARE = 0.05
CONTENT = {"verb", "noun", "adj"}
# Determiners are pooled too (muchas -> mucho), except the articles, whose
# forms (el, la, los, las, un, una) are worth learning individually.
LEMMATIZE = CONTENT | {"det", "num"}
KEEP_SURFACE = {"el", "un", "uno"}
UD_POS = {
    "NOUN": "noun", "VERB": "verb", "AUX": "verb", "ADJ": "adj", "ADV": "adv",
    "PRON": "pron", "DET": "det", "ADP": "prep", "CCONJ": "conj", "SCONJ": "conj",
    "NUM": "num", "INTJ": "intj", "PART": "particle",
}
WIKT_POS = {
    "noun": "noun", "verb": "verb", "adj": "adj", "adv": "adv", "pron": "pron",
    "det": "det", "article": "det", "prep": "prep", "conj": "conj", "num": "num",
    "intj": "intj", "particle": "particle", "contraction": "prep",
}
# Wiktionary sometimes files a word under a neighbouring part of speech.
COMPATIBLE = {"det": ("det", "pron", "adj"), "pron": ("pron", "det"), "adj": ("adj", "det"),
              "adv": ("adv", "adj", "conj"), "conj": ("conj", "adv"), "num": ("num", "det", "adj")}
SKIP_SENSE_TAGS = {"archaic", "obsolete", "rare", "dated", "form-of", "alt-of",
                   "misspelling", "abbreviation", "initialism", "historical"}
BAD_TAGS = {"vulgar", "offensive", "derogatory", "slur", "pejorative", "ethnic"}


# --------------------------------------------------------------- loading

def load_freq(path):
    out = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            parts = line.split()
            if len(parts) == 2 and parts[1].isdigit():
                out.append((parts[0].lower(), int(parts[1])))
    return out


def load_wikt(path):
    by_word = defaultdict(list)
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            d = json.loads(line)
            by_word[d["w"]].append(d)
    return by_word


def load_ud(paths):
    """form -> Counter((lemma, pos)) from CoNLL-U files (syntactic words only)."""
    dist = defaultdict(Counter)
    mwt_end = -1
    mwt_form = None
    for p in paths:
        with open(p, encoding="utf-8") as fh:
            for line in fh:
                if not line.strip() or line.startswith("#"):
                    mwt_end = -1
                    continue
                f = line.rstrip("\n").split("\t")
                if "-" in f[0]:
                    # Multiword token such as "del" = de + el: credit each part.
                    a, b = f[0].split("-")
                    mwt_end, mwt_form = int(b), f[1].lower()
                    continue
                if "." in f[0]:
                    continue
                pos = UD_POS.get(f[3])
                if pos is None:
                    continue
                form = f[1].lower()
                if int(f[0]) <= mwt_end:
                    form = mwt_form
                    # parts of a contraction keep their own surface lemma
                    dist[form][(f[2].lower(), pos, "part")] += 1
                    continue
                dist[form][(f[2].lower(), pos, "")] += 1
    return dist


# --------------------------------------------------------------- glossing

def is_lemma_sense(s):
    return not s["f"] and not (set(s["t"]) & {"form-of", "alt-of"}) and s["g"]


def shorten(gloss):
    g = gloss
    for _ in range(2):
        g = re.sub(r"\([^()]*\)", "", g)
    g = re.split(r"[;,:/]", g)[0]
    g = re.sub(r"\s+", " ", g).strip().rstrip(".!").strip()
    g = re.sub(r"^(the|a|an) ", "", g)
    return g


def pick_gloss(entries, pos):
    """First usable short gloss for word in part of speech pos.

    Returns a string, None if nothing usable, or False if the word's main
    sense is offensive (the word should be dropped).
    """
    for want in COMPATIBLE.get(pos, (pos,)):
        for d in entries:
            if WIKT_POS.get(d["pos"]) != want:
                continue
            senses = [s for s in d["s"] if is_lemma_sense(s)]
            for i, s in enumerate(senses):
                tags = set(s["t"])
                if i == 0 and tags & BAD_TAGS:
                    return False
                if tags & SKIP_SENSE_TAGS:
                    continue
                g = shorten(s["g"])
                if g and len(g) <= MAX_TRANSLATION and not g.lower().startswith(
                        ("used ", "indicates ", "expresses ", "denotes ")):
                    return g
    return None


def load_overrides(path):
    out = {}
    if path and Path(path).exists():
        for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip() or line.startswith("#"):
                continue
            cells = line.split("\t")
            if len(cells) != 3:
                raise SystemExit("%s:%d: expected word<TAB>pos<TAB>translation (pos may be empty)" % (path, n))
            out[cells[0]] = (cells[1], cells[2])
    return out


# --------------------------------------------------------------- building

def readings(form, ud, wikt, freq_of):
    """List of ((word, pos), share) for one surface form."""
    d = ud.get(form)
    if d and sum(d.values()) >= MIN_UD:
        total = sum(d.values())
        merged = Counter()
        for (lemma, pos, part), n in d.items():
            word = lemma if (pos in LEMMATIZE and lemma not in KEEP_SURFACE or part) else form
            merged[(word, pos)] += n
        return [(k, n / total) for k, n in merged.items() if n / total >= MIN_SHARE]
    # Fallback: Wiktionary.
    entries = [e for e in wikt.get(form, []) if e["pos"] in WIKT_POS]
    if not entries:
        return []
    out = []
    for e in entries:
        pos = WIKT_POS[e["pos"]]
        if any(is_lemma_sense(s) for s in e["s"]):
            out.append(((form, pos), float(freq_of.get(form, 0) + 1)))
        elif pos in CONTENT:
            for t in {f for s in e["s"] for f in s["f"] if f}:
                out.append(((t, pos), float(freq_of.get(t, 0) + 1)))
    # Keep the most likely reading only: without annotated data, a split
    # over every dictionary sense mostly spreads counts onto rare readings.
    if not out:
        return []
    best = max(out, key=lambda kv: kv[1])[0]
    return [(best, 1.0)]


def build(freq, ud, wikt, overrides, top):
    freq_of = dict(freq)
    pooled = defaultdict(Counter)   # word -> Counter(pos -> count)
    first = {}
    for i, (form, count) in enumerate(freq):
        for (word, pos), share in readings(form, ud, wikt, freq_of):
            pooled[word][pos] += count * share
            first.setdefault(word, i)
    # One row per word: ranked by its total count, labelled with its most
    # frequent part of speech.
    order = sorted(pooled, key=lambda w: (-sum(pooled[w].values()), first[w]))
    rows, report = [], []
    for word in order:
        if len(rows) >= top:
            break
        if (not word.isalpha() or word != word.lower() or len(word) > MAX_WORD
                or len(word) < 2 and word not in ("a", "y", "o", "e", "u")):
            continue
        pos_order = [p for p, _ in pooled[word].most_common()]
        pos = pos_order[0]
        if word in overrides:
            o_pos, tr = overrides[word]
            pos = o_pos or pos
            if tr == "-":
                report.append((word, pos, "dropped: override", ""))
                continue
            rows.append((word, tr, len(rows) + 1, pos))
            report.append((word, pos, "override", tr))
            continue
        tr = None
        for p in pos_order:
            tr = pick_gloss(wikt.get(word, []), p)
            if tr is not None:
                pos = p
                break
        if tr is False:
            report.append((word, pos, "dropped: offensive", ""))
        elif tr is None:
            report.append((word, pos, "dropped: no gloss", ""))
        elif tr.lower() == word:
            report.append((word, pos, "dropped: same as gloss", ""))
        else:
            rows.append((word, tr, len(rows) + 1, pos))
            report.append((word, pos, "wiktionary", tr))
    return rows, report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--freq", required=True)
    ap.add_argument("--wikt", required=True)
    ap.add_argument("--ud", nargs="+", required=True)
    ap.add_argument("--overrides")
    ap.add_argument("--top", type=int, default=5000)
    ap.add_argument("--out", required=True)
    ap.add_argument("--report", help="write every decision here for review")
    a = ap.parse_args()
    rows, report = build(load_freq(a.freq), load_ud(a.ud), load_wikt(a.wikt),
                         load_overrides(a.overrides), a.top)
    with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("word\ttranslation\trank\tpart_of_speech\n")
        for w, t, r, p in rows:
            fh.write("%s\t%s\t%d\t%s\n" % (w, t, r, p))
    if a.report:
        with open(a.report, "w", encoding="utf-8") as fh:
            for r in report:
                fh.write("\t".join(r) + "\n")
    n_over = sum(1 for r in report if r[2] == "override")
    print("wrote %d words (%d from overrides), dropped %d"
          % (len(rows), n_over, sum(1 for r in report if r[2].startswith("dropped"))), file=sys.stderr)


if __name__ == "__main__":
    main()
