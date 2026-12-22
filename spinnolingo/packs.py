"""Language packs: discovery, loading and validation.

A pack is a folder named <gloss>-<target> (e.g. en-es: English glosses for
learners of Spanish) containing:

  pack.json   metadata, see schema/pack.schema.json
  words.tsv   UTF-8, tab-separated, header row, columns:
              word, translation, rank [, part_of_speech] [, example]
  sentences.tsv  optional, for sentence mode. Columns:
              word (from words.tsv, the word the sentence is for),
              sentence, translation, source

Packs in the user's folder (~/.claude/spinnolingo/decks) override built-in
packs with the same id, so anyone can replace the vocabulary locally.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional, Tuple

from . import paths

SCHEMA_VERSION = 1
REQUIRED_COLUMNS = ("word", "translation", "rank")
OPTIONAL_COLUMNS = ("part_of_speech", "example")
MAX_WORD = 24
MAX_TRANSLATION = 28
MAX_EXAMPLE = 120
# "sentence (translation)" must fit on one spinner line next to Claude's
# timer in an 80-column terminal (measured with Claude Code 2.1.355).
MAX_SENTENCE_DISPLAY = 48
SENTENCE_COLUMNS = ("word", "sentence", "translation", "source")
PARTS_OF_SPEECH = {
    "noun", "verb", "adj", "adv", "pron", "det", "article", "prep", "conj",
    "num", "intj", "particle", "phrase", "other",
}
# Licenses whose terms allow redistribution in this repository.
ALLOWED_LICENSES = {
    "CC0-1.0", "CC-BY-4.0", "CC-BY-SA-3.0", "CC-BY-SA-4.0", "ODbL-1.0",
    "PDDL-1.0", "MIT", "Apache-2.0", "BSD-3-Clause", "Unlicense",
}
# ISO 639-1 two-letter codes.
ISO_639_1 = set("""
aa ab ae af ak am an ar as av ay az ba be bg bh bi bm bn bo br bs ca ce ch co
cr cs cu cv cy da de dv dz ee el en eo es et eu fa ff fi fj fo fr fy ga gd gl
gn gu gv ha he hi ho hr ht hu hy hz ia id ie ig ii ik io is it iu ja jv ka kg
ki kj kk kl km kn ko kr ks ku kv kw ky la lb lg li ln lo lt lu lv mg mh mi mk
ml mn mr ms mt my na nb nd ne ng nl nn no nr nv ny oc oj om or os pa pi pl ps
pt qu rm rn ro ru rw sa sc sd se sg si sk sl sm sn so sq sr ss st su sv sw ta
te tg th ti tk tl tn to tr ts tt tw ty ug uk ur uz ve vi vo wa wo xh yi yo za
zh zu
""".split())
_SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


class Entry(NamedTuple):
    word: str
    translation: str
    rank: int
    pos: str = ""

    @property
    def key(self) -> str:
        return self.word + "|" + self.pos


class Sentence(NamedTuple):
    word: str
    text: str
    translation: str
    source: str


class Pack(NamedTuple):
    id: str
    path: Path
    meta: dict
    entries: List[Entry]


# ------------------------------------------------------------------ discovery

def available() -> Dict[str, Path]:
    """Map pack id -> folder. User packs override built-in ones."""
    found: Dict[str, Path] = {}
    for root in (paths.builtin_decks_dir(), paths.user_decks_dir()):
        if root.is_dir():
            for d in sorted(root.iterdir()):
                if (d / "pack.json").is_file() and (d / "words.tsv").is_file():
                    found[d.name] = d
    return found


def load(pack_id: str) -> Optional[Pack]:
    """Load a pack leniently for runtime use: bad rows are skipped."""
    folder = available().get(pack_id)
    if folder is None:
        return None
    try:
        meta = json.loads((folder / "pack.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        meta = {}
    entries, _ = read_words(folder / "words.tsv")
    entries.sort(key=lambda e: e.rank)
    return Pack(pack_id, folder, meta, entries)


def sentences_for(pack: Pack, word: str) -> List[Sentence]:
    """The sentences.tsv rows for one word (fast, unvalidated: the validator checks the file)."""
    prefix = word + "\t"
    try:
        with open(pack.path / "sentences.tsv", encoding="utf-8") as fh:
            rows = [line.rstrip("\n").split("\t") for line in fh if line.startswith(prefix)]
    except OSError:
        return []
    return [Sentence(*r) for r in rows if len(r) == 4 and all(r)]


def read_sentences(path: Path, known: Optional[set] = None) -> Tuple[List[Sentence], List[str]]:
    """Parse sentences.tsv. Returns (valid sentences, list of problems)."""
    problems: List[str] = []
    out: List[Sentence] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as e:
        return [], ["%s: cannot read (%s)" % (path.name, e)]
    if not lines or tuple(lines[0].lstrip("\ufeff").split("\t")) != SENTENCE_COLUMNS:
        return [], ["%s: header must be %s" % (path.name, "\\t".join(SENTENCE_COLUMNS))]
    seen = set()
    for n, line in enumerate(lines[1:], start=2):
        where = "%s:%d" % (path.name, n)
        cells = line.split("\t")
        if len(cells) != len(SENTENCE_COLUMNS):
            problems.append("%s: expected %d columns, found %d" % (where, len(SENTENCE_COLUMNS), len(cells)))
            continue
        word, text, tr, source = cells
        bad = [c for c in SENTENCE_COLUMNS if not cells[SENTENCE_COLUMNS.index(c)].strip()]
        if bad:
            problems.append("%s: empty %s" % (where, ", ".join(bad)))
            continue
        if any(c != c.strip() for c in cells):
            problems.append("%s: leading or trailing spaces" % where)
            continue
        if len(text) + len(tr) + 3 > MAX_SENTENCE_DISPLAY:
            problems.append("%s: sentence plus translation longer than %d characters"
                            % (where, MAX_SENTENCE_DISPLAY))
            continue
        if any(ch in text + tr for ch in "()"):
            problems.append("%s: parentheses are not allowed (the spinner adds them)" % where)
            continue
        if known is not None and word not in known:
            problems.append("%s: word %r is not in words.tsv" % (where, word))
            continue
        if (word, text) in seen:
            problems.append("%s: duplicate sentence %r for %r" % (where, text, word))
            continue
        seen.add((word, text))
        out.append(Sentence(word, text, tr, source))
    return out, problems


def read_words(path: Path) -> Tuple[List[Entry], List[str]]:
    """Parse words.tsv. Returns (valid entries, list of problems)."""
    problems: List[str] = []
    entries: List[Entry] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as e:
        return [], ["%s: cannot read (%s)" % (path.name, e)]
    if not lines:
        return [], ["%s: empty file" % path.name]
    header = lines[0].lstrip("\ufeff").split("\t")
    if tuple(header[:3]) != REQUIRED_COLUMNS:
        return [], ["%s: header must start with %s" % (path.name, "\\t".join(REQUIRED_COLUMNS))]
    extra = header[3:]
    for col in extra:
        if col not in OPTIONAL_COLUMNS:
            problems.append("%s: unknown column %r" % (path.name, col))
    if len(set(header)) != len(header):
        problems.append("%s: duplicate column names" % path.name)
    idx = {name: i for i, name in enumerate(header)}
    for n, line in enumerate(lines[1:], start=2):
        where = "%s:%d" % (path.name, n)
        if not line.strip():
            problems.append("%s: blank line" % where)
            continue
        cells = line.split("\t")
        if len(cells) != len(header):
            problems.append("%s: expected %d columns, found %d" % (where, len(header), len(cells)))
            continue
        row = {name: cells[i] for name, i in idx.items()}
        bad = False
        for name in REQUIRED_COLUMNS:
            if not row[name].strip():
                problems.append("%s: empty %s" % (where, name))
                bad = True
        for name, value in row.items():
            if value != value.strip():
                problems.append("%s: %s has leading or trailing spaces" % (where, name))
                bad = True
        if bad:
            continue
        if len(row["word"]) > MAX_WORD:
            problems.append("%s: word longer than %d characters" % (where, MAX_WORD))
            bad = True
        if "(" in row["translation"] or ")" in row["translation"]:
            problems.append("%s: translation must not contain parentheses (the spinner adds them)" % where)
            bad = True
        if len(row["translation"]) > MAX_TRANSLATION:
            problems.append("%s: translation longer than %d characters" % (where, MAX_TRANSLATION))
            bad = True
        if len(row.get("example", "")) > MAX_EXAMPLE:
            problems.append("%s: example longer than %d characters" % (where, MAX_EXAMPLE))
            bad = True
        pos = row.get("part_of_speech", "")
        if pos and pos not in PARTS_OF_SPEECH:
            problems.append("%s: unknown part_of_speech %r" % (where, pos))
            bad = True
        try:
            rank = int(row["rank"])
            if rank < 1 or str(rank) != row["rank"]:
                raise ValueError
        except ValueError:
            problems.append("%s: rank must be a positive integer" % where)
            bad = True
        if not bad:
            entries.append(Entry(row["word"], row["translation"], rank, pos))
    return entries, problems


# ----------------------------------------------------------------- validation

def validate_meta(meta: object, folder_name: str) -> List[str]:
    p: List[str] = []
    if not isinstance(meta, dict):
        return ["pack.json: top level must be an object"]
    required = ("schema_version", "id", "target", "gloss", "name", "version",
                "license", "sources", "maintainers")
    for k in required:
        if k not in meta:
            p.append("pack.json: missing %r" % k)
    allowed = set(required) | {"description"}
    for k in meta:
        if k not in allowed:
            p.append("pack.json: unknown field %r" % k)
    if p:
        return p
    if meta["schema_version"] != SCHEMA_VERSION:
        p.append("pack.json: schema_version must be %d" % SCHEMA_VERSION)
    for k in ("target", "gloss"):
        if meta[k] not in ISO_639_1:
            p.append("pack.json: %s %r is not an ISO 639-1 code" % (k, meta[k]))
    if meta["target"] == meta["gloss"]:
        p.append("pack.json: target and gloss must differ")
    expected = "%s-%s" % (meta["gloss"], meta["target"])
    if meta["id"] != expected:
        p.append("pack.json: id must be %r (<gloss>-<target>)" % expected)
    if folder_name != meta["id"]:
        p.append("folder name %r must equal id %r" % (folder_name, meta["id"]))
    if not isinstance(meta["name"], str) or not meta["name"].strip():
        p.append("pack.json: name must be a non-empty string")
    if not isinstance(meta["version"], str) or not _SEMVER.match(meta["version"]):
        p.append("pack.json: version must look like 1.0.0")
    if meta["license"] not in ALLOWED_LICENSES:
        p.append("pack.json: license %r not in allowed list %s" % (meta["license"], sorted(ALLOWED_LICENSES)))
    srcs = meta["sources"]
    if not isinstance(srcs, list) or not srcs:
        p.append("pack.json: sources must be a non-empty list")
    else:
        for i, s in enumerate(srcs):
            if not isinstance(s, dict) or not str(s.get("name", "")).strip() or not str(s.get("license", "")).strip():
                p.append("pack.json: sources[%d] needs name and license" % i)
    mts = meta["maintainers"]
    if not isinstance(mts, list) or not mts:
        p.append("pack.json: maintainers must be a non-empty list")
    else:
        for i, m in enumerate(mts):
            if not isinstance(m, dict) or not str(m.get("name", "")).strip():
                p.append("pack.json: maintainers[%d] needs a name" % i)
    return p


def validate(folder: Path) -> List[str]:
    """Full validation for CI and contributors. Returns a list of problems."""
    problems: List[str] = []
    try:
        meta = json.loads((folder / "pack.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return ["pack.json: missing"]
    except ValueError as e:
        return ["pack.json: invalid JSON (%s)" % e]
    problems += validate_meta(meta, folder.name)
    if not (folder / "words.tsv").is_file():
        return problems + ["words.tsv: missing"]
    entries, row_problems = read_words(folder / "words.tsv")
    problems += row_problems
    seen_keys: Dict[str, int] = {}
    seen_ranks: Dict[int, str] = {}
    for e in entries:
        if e.key in seen_keys:
            problems.append("duplicate word %r (same part_of_speech) at ranks %d and %d"
                            % (e.word, seen_keys[e.key], e.rank))
        seen_keys[e.key] = e.rank
        if e.rank in seen_ranks:
            problems.append("duplicate rank %d (%r and %r)" % (e.rank, seen_ranks[e.rank], e.word))
        seen_ranks[e.rank] = e.word
    if not entries and not row_problems:
        problems.append("words.tsv: no entries")
    if (folder / "sentences.tsv").is_file():
        problems += read_sentences(folder / "sentences.tsv", {e.word for e in entries})[1]
    return problems
