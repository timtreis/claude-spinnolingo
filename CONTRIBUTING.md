# Contributing

The most useful contributions are language packs and corrections to existing ones.

## Pack format

A pack is a folder `decks/<gloss>-<target>/`. `gloss` is the language of the translations and `target` the language being learned, both as ISO 639-1 codes. `en-es` means English translations of Spanish words. `de-es` would be German translations of Spanish words.

### `pack.json`

Must match [`schema/pack.schema.json`](schema/pack.schema.json):

```json
{
  "schema_version": 1,
  "id": "de-es",
  "target": "es",
  "gloss": "de",
  "name": "Spanisch: die 2000 häufigsten Wörter",
  "description": "Optional, up to 500 characters.",
  "version": "1.0.0",
  "license": "CC-BY-SA-4.0",
  "sources": [
    {"name": "Where the words come from", "url": "https://...", "license": "CC-BY-SA-4.0", "notes": "optional"}
  ],
  "maintainers": [{"name": "Your Name", "github": "your-handle"}]
}
```

- `id` must equal the folder name and `<gloss>-<target>`.
- `license` covers `words.tsv` and must be one of: CC0-1.0, CC-BY-4.0, CC-BY-SA-3.0, CC-BY-SA-4.0, ODbL-1.0, PDDL-1.0, MIT, Apache-2.0, BSD-3-Clause, Unlicense. It must be compatible with the licenses of every source.
- Bump `version` when you change the words.

### `words.tsv`

UTF-8, tab-separated, Unix line endings, with this header (the last two columns are optional):

```
word	translation	rank	part_of_speech	example
```

| Column | Rules |
| --- | --- |
| `word` | The word in the target language, dictionary form, at most 24 characters |
| `translation` | Short translation in the gloss language, at most 28 characters. Two meanings can be joined with ` / ` |
| `rank` | Frequency rank, positive whole number, unique. 1 is the most frequent |
| `part_of_speech` | One of `noun verb adj adv pron det prep conj num intj particle phrase other` |
| `example` | Optional example sentence, at most 120 characters. Not shown on the spinner |

No empty required cells, no leading or trailing spaces, no blank lines. A word may appear twice only with different parts of speech.

The spinner shows `word (translation)`. Keep translations short: one or two everyday meanings, not a dictionary entry.

### `sentences.tsv` (optional)

Short sentences for sentence mode, same file conventions, with this header:

```
word	sentence	translation	source
```

| Column | Rules |
| --- | --- |
| `word` | The word from `words.tsv` this sentence is for. A word can have several sentences |
| `sentence` | A short, natural sentence that uses the word |
| `translation` | Its translation |
| `source` | Where it comes from, e.g. `tatoeba:<spanish id>/<english id>`, needed for attribution |

`sentence (translation)` must be at most 48 characters, so it fits on one spinner line next to Claude's timer in an 80-column terminal. No parentheses. Avoid names, violence and anything you would not want to read mid-task. For `en-es`, fix a sentence translation in `tools/overrides/en-es.sentences.tsv`.

## Data you may use

Only data you are allowed to redistribute:

- Your own work.
- Openly licensed data such as Wiktionary (CC BY-SA, with attribution), Universal Dependencies treebanks, Tatoeba sentences (CC BY 2.0 FR, with sentence ids), or frequency lists with an open license.

Do **not** copy from commercial dictionaries, textbooks, apps or websites whose terms do not allow it, even if the data is easy to scrape. List every source in `pack.json` with its license.

If you generate a pack with a script, add the script to `tools/` so it can be rebuilt. See `tools/build_en_es.sh` and `tools/build_pack.py` for the Spanish pack.

## Corrections

For `en-es`, translations come from Wiktionary with hand corrections in `tools/overrides/en-es.tsv`. To fix a translation, add or edit a line there (`word<TAB>part_of_speech<TAB>translation`, or `-` to drop a word), rebuild with `tools/build_en_es.sh` and include both files in your pull request.

## Checks

Run before opening a pull request:

```bash
python3 scripts/validate_packs.py
python3 -m pytest -q
```

CI runs the same checks plus `claude plugin validate . --strict`.

## Code

Python 3.9+ standard library only. The hook must stay fast, silent on stdout and must never raise. Any change to `spinnolingo/settings_io.py` needs tests showing that the rest of `settings.json` is preserved byte for byte.
