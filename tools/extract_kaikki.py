#!/usr/bin/env python3
"""Reduce the kaikki.org Wiktextract dump to the entries a pack build needs.

Reads JSON lines on stdin, keeps entries whose word is in the frequency list,
and writes compact JSON lines to stdout:
    {"w": word, "pos": pos, "s": [{"g": gloss, "t": [tags], "f": [form_of]}]}

Usage:
  curl -sS https://kaikki.org/dictionary/Spanish/kaikki.org-dictionary-Spanish.jsonl \
    | python3 tools/extract_kaikki.py data-cache/es_50k.txt > data-cache/es_wikt.jsonl
"""

import json
import sys


def main(freq_path):
    words = set()
    with open(freq_path, encoding="utf-8") as fh:
        for line in fh:
            parts = line.split()
            if parts:
                words.add(parts[0].lower())
    out = sys.stdout
    for line in sys.stdin:
        try:
            d = json.loads(line)
        except ValueError:
            continue
        w = d.get("word", "")
        if d.get("lang_code") != "es" or w.lower() not in words:
            continue
        senses = []
        for s in d.get("senses", []):
            glosses = s.get("glosses") or []
            senses.append({
                "g": glosses[-1] if glosses else "",
                "t": s.get("tags", []),
                "f": [x.get("word", "") for x in (s.get("form_of") or []) + (s.get("alt_of") or [])],
            })
        out.write(json.dumps({"w": w, "pos": d.get("pos", ""), "s": senses}, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
