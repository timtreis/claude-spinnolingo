<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/banner-dark.png">
  <img src="docs/banner-light.png" alt="spinnolingo: learn Spanish from Claude Code's spinner">
</picture>

# spinnolingo

Learn a language while Claude works. spinnolingo replaces the word on Claude Code's spinner ("Pondering…", "Crafting…") with a word from the language you are learning, plus its translation:

```
✻ aprender (to learn)…
```

It ships with the 5000 most frequent Spanish words for English speakers. Words come back on a spaced-repetition schedule (exposure only, no quizzes), and you can add your own vocabulary packs.

![spinnolingo in Claude Code: the spinner shows a Spanish word with its translation on each turn](docs/demo.gif)

> **Claude Code only.** spinnolingo is a Claude Code plugin. It does nothing in claude.ai, the Claude apps or the API.

## Install

```bash
claude plugin marketplace add timtreis/claude-spinnolingo
claude plugin install spinnolingo@spinnolingo
```

Then, inside Claude Code:

```
/spinnolingo:setup
```

Setup asks for the language pack, your level and how many new words you want per day. Nothing in your settings changes before you run it. You need Python 3.9 or newer as `python3` on your PATH. Tested on macOS and Linux; Windows is untested.

## Commands

| Command | What it does |
| --- | --- |
| `/spinnolingo:setup` | Turn spinnolingo on and choose pack, level, new words per day and mode |
| `/spinnolingo:stats` | Words seen and how they are spread over the review boxes |
| `/spinnolingo:switch` | Change to another language pack (progress is kept per pack) |
| `/spinnolingo:disable` | Turn it off and restore your original spinner exactly |

## How it works

Claude Code reads its spinner words from the `spinnerVerbs` key in `~/.claude/settings.json` and shows one of them per turn. Plugins cannot set that key directly, so spinnolingo uses two hooks that run a small Python script:

- `Stop` writes the next word whenever Claude finishes answering.
- `SessionStart` makes sure a word is in place.

Claude Code picks up the change when you send your next message, so a word written as one turn ends appears on the turn after next. In a single window every word is shown exactly once. With several windows open a word can occasionally show twice or not at all. The first word after starting a session or running `/clear` shows twice, and after you interrupt Claude the word stays the same.

**Learning schedule.** Every word you have seen sits in one of six Leitner boxes with review intervals of 0, 1, 3, 7, 14 and 30 days. When a due word is shown, it moves up a box. Words in lower boxes come up more often, and the same word never appears twice in a row. New words come in on about 30% of turns (every turn when nothing is due), up to a daily limit. Claude Code cannot tell whether you knew a word, so words never move down: this is spaced exposure, not graded recall.

**Sentence mode.** Instead of a single word, the spinner can show a very short sentence that uses it, e.g. `Tengo hambre. (I'm hungry.)`. Scheduling stays the same: the sentence is chosen for the word that is due, and words without a suitable sentence are shown on their own. Sentences are at most 48 characters including the translation, so Claude's timer stays visible on an 80-column terminal. Choose the mode in setup, or set `"mode": "sentence"` in the config.

**Levels.** Beginners start with the most frequent words (el, de, que, ...). Intermediate skips the 500 most frequent words and advanced skips 1500, treating them as known.

**Your settings are safe.**

- Only the `spinnerVerbs` key is touched. The rest of `settings.json` stays byte-for-byte identical.
- Your original `spinnerVerbs` (or the fact that you had none) is backed up before the first write, and `/spinnolingo:disable` puts it back exactly.
- If you or another tool change `spinnerVerbs` while spinnolingo is on, it stops writing and leaves your value alone. Run `/spinnolingo:setup` to resume.
- Writes are atomic, and symlinked settings files stay symlinks.
- If `settings.json` is missing, invalid or read-only, the hook does nothing and logs why. It never prints, never blocks Claude and takes a few tens of milliseconds.

### What it runs and changes

| | |
| --- | --- |
| **Runs** | `python3 scripts/rotate.py` at session start and when Claude finishes answering, and `python3 scripts/cli.py` for the `/spinnolingo:*` commands. Standard library only, nothing is installed. |
| **Writes** | The `spinnerVerbs` key in `~/.claude/settings.json`, and `config.json`, `state.json` (progress), `backup.json`, `spinnolingo.log` and a lock file in `~/.claude/spinnolingo/`. With `CLAUDE_CONFIG_DIR` set, both live in that folder instead. |
| **Network** | None. |
| **Claude's context** | Nothing. The hooks print no output. |

## Settings

Setup writes `~/.claude/spinnolingo/config.json`. You can also edit it by hand.

| Key | Default | Meaning |
| --- | --- | --- |
| `pack` | `en-es` | Language pack id |
| `start_rank` | `1` | Frequency rank to start from. The levels set 1, 500 or 1500 |
| `new_per_day` | `20` | New words introduced per day |
| `mode` | `word` | `word`, or `sentence` for a short sentence with its translation |

## Language packs

A pack is a folder `decks/<gloss>-<target>/`, read as "from gloss language to target language": `en-es` gives English translations of Spanish words. It holds:

- `pack.json`: languages, name, version, license, sources and maintainers ([schema](schema/pack.schema.json)).
- `words.tsv`: one word per line with the columns `word`, `translation`, `rank` and optionally `part_of_speech` and `example`.
- `sentences.tsv` (optional, for sentence mode): `word`, `sentence`, `translation` and `source`.

To use your own words, put a pack folder in `~/.claude/spinnolingo/decks/`. A pack there with the same id as a built-in one replaces it. Check it from a clone of this repository with `python3 scripts/validate_packs.py <folder>`. To share a pack, see [CONTRIBUTING.md](CONTRIBUTING.md).

| Built-in pack | Words | Source |
| --- | --- | --- |
| `en-es` Spanish for English speakers | 5000 words, 6057 sentences | Subtitle frequencies (FrequencyWords), lemmas from Universal Dependencies treebanks, translations from English Wiktionary, sentences from Tatoeba (CC BY 2.0 FR), all with hand corrections. CC BY-SA 4.0. Rebuild with `tools/build_en_es.sh` |

## Uninstall

Plugins have no uninstall hook, so restore your spinner first:

```
/spinnolingo:disable
```

then:

```bash
claude plugin uninstall spinnolingo@spinnolingo
claude plugin marketplace remove spinnolingo
rm -rf ~/.claude/spinnolingo   # optional: deletes your progress
```

If you uninstalled without disabling, delete the `spinnerVerbs` entry from `~/.claude/settings.json`, or put back the `raw` value from `~/.claude/spinnolingo/backup.json`.

## Development

```bash
python3 -m pip install pytest jsonschema
python3 -m pytest -q
python3 scripts/validate_packs.py
claude plugin validate . --strict
```

To try changes without touching your real settings, run Claude Code with a throwaway config folder:

```bash
mkdir -p /tmp/sb && echo '{}' > /tmp/sb/settings.json
CLAUDE_CONFIG_DIR=/tmp/sb claude --plugin-dir .
```

Set `SPINNOLINGO_DEBUG=1` to log every write, not only problems.

### Releasing

1. Bump `version` in `.claude-plugin/plugin.json`. Users only receive updates when it changes.
2. Merge to `main` and run `claude plugin tag --push` (creates `spinnolingo--v<version>`).
3. Create a GitHub release from the tag with **Generate release notes**. PR labels (`pack`, `enhancement`, `bug`) sort the notes, see `.github/release.yml`.

## License

Code: MIT. Language packs: the license in each pack's `pack.json` (`en-es` is CC BY-SA 4.0).
