# spinnolingo

Learn a language while Claude works. spinnolingo replaces the words on Claude Code's spinner ("Pondering…", "Crafting…") with vocabulary from the language you are learning, with a translation:

```
✻ aprender (to learn)…
```

It ships with the 5000 most frequent Spanish words for English speakers. Words come back on a spaced-repetition schedule, and you can add or replace the vocabulary with your own packs.

![spinnolingo in Claude Code: the spinner shows "qué (what)", "un (a / an, m.)" and "ir (to go)" while Claude answers](docs/demo.gif)

> **Claude Code only.** spinnolingo is a Claude Code plugin. It works in the terminal CLI and wherever Claude Code shows its spinner. It does nothing in claude.ai, the Claude apps or the API.

## Install

```bash
claude plugin marketplace add timtreis/claude-spinnolingo
claude plugin install spinnolingo@spinnolingo
```

Then, inside Claude Code:

```
/spinnolingo:setup
```

Setup asks for the language pack, how often the words change, and how often translations are shown. Nothing is changed in your settings before you run setup. You need Python 3.9 or newer (`python3` on your PATH).

## Commands

| Command | What it does |
| --- | --- |
| `/spinnolingo:setup` | Turn spinnolingo on and choose pack, rotation and recall mode |
| `/spinnolingo:stats` | Words seen and how they are spread over the review boxes |
| `/spinnolingo:switch` | Change to another language pack (progress is kept per pack) |
| `/spinnolingo:disable` | Turn it off and restore your original spinner exactly |

## How it works

Claude Code reads the spinner words from the `spinnerVerbs` key of `~/.claude/settings.json` and picks up changes on the next turn. Plugins cannot set that key directly, so spinnolingo uses two hooks (`SessionStart` and `UserPromptSubmit`) that run a small Python script. The script picks about 20 words and writes them into `spinnerVerbs`.

**Your settings are safe.**

- Only the `spinnerVerbs` key is touched. The rest of the file stays byte-for-byte identical.
- Before the first write, your original `spinnerVerbs` (or the fact that you had none) is backed up to `~/.claude/spinnolingo/backup.json`. `/spinnolingo:disable` puts it back exactly.
- Writes are atomic (temp file plus rename). Symlinked settings files stay symlinks.
- If `settings.json` is missing, not valid JSON or not writable, the hook does nothing and logs the reason to `~/.claude/spinnolingo/spinnolingo.log`. It never prints, never blocks a prompt and finishes in a few tens of milliseconds.

**Learning schedule.** Every word you have seen sits in one of six Leitner boxes with review intervals of 0, 1, 3, 7, 14 and 30 days. When a word is due and goes back on the spinner, it moves up a box. Each rotation fills its slots with due words first, preferring lower boxes, and keeps at least a quarter of the slots for new words in frequency order, up to a daily limit. Claude Code cannot tell whether you read or knew a word, so words are never moved down: this is spaced *exposure*, not graded recall.

**Active recall.** By default each word shows its translation half the time, so you sometimes have to remember it yourself.

## What it runs and changes

| | |
| --- | --- |
| **Runs** | `python3 scripts/rotate.py` from the plugin folder at session start and on every prompt (hooks), and `python3 scripts/cli.py` when you use a `/spinnolingo:*` command. Python standard library only, no packages are installed. |
| **Writes** | The `spinnerVerbs` key in `~/.claude/settings.json`, and its own files in `~/.claude/spinnolingo/`: `config.json`, `state.json` (learning progress), `backup.json` (your original spinner), `spinnolingo.log` and a `.lock` file. If `CLAUDE_CONFIG_DIR` is set, both locations are inside that folder instead. |
| **Reads** | `settings.json` and the language packs. |
| **Network** | None. Nothing is sent or fetched. |
| **Claude's context** | Nothing. The hooks print no output, so they add no tokens to your conversations. |

## Settings

Stored in `~/.claude/spinnolingo/config.json`. Setup writes them for you, but you can also edit the file.

| Key | Default | Meaning |
| --- | --- | --- |
| `pack` | `en-es` | Language pack id |
| `rotate_on` | `prompt` | `prompt`: new words with every message. `session`: only when a session starts |
| `words_per_rotation` | `20` | Words written to the spinner at a time |
| `new_per_day` | `20` | New words introduced per day |
| `translation_probability` | `0.5` | Chance that a word is shown with its translation |
| `mode` | `replace` | `replace`: only vocabulary. `append`: mixed with Claude's own words |

## Language packs

A pack is a folder `decks/<gloss>-<target>/`, read as "from gloss language to target language": `en-es` gives English translations for Spanish words. It holds two files:

- `pack.json`: languages, name, version, license, sources and maintainers ([schema](schema/pack.schema.json)).
- `words.tsv`: one word per line with the columns `word`, `translation`, `rank` and optionally `part_of_speech` and `example`.

**Use your own words.** Put a pack folder in `~/.claude/spinnolingo/decks/`. A pack there with the same id as a built-in pack replaces it, and `/spinnolingo:switch` lists it. Check it from a clone of this repository with:

```bash
python3 scripts/validate_packs.py ~/.claude/spinnolingo/decks/en-es
```

**Share a pack.** See [CONTRIBUTING.md](CONTRIBUTING.md).

### Built-in packs

| Pack | Words | Source |
| --- | --- | --- |
| `en-es` Spanish for English speakers | 5000 | Subtitle frequencies (FrequencyWords), lemmas from Universal Dependencies treebanks, translations from English Wiktionary plus hand corrections. CC BY-SA 4.0. Rebuild with `tools/build_en_es.sh` |

## Uninstall cleanly

Plugins have no uninstall hook, so restore your spinner first:

```
/spinnolingo:disable
```

then

```bash
claude plugin uninstall spinnolingo@spinnolingo
claude plugin marketplace remove spinnolingo
rm -rf ~/.claude/spinnolingo   # optional: deletes your learning progress
```

If you already uninstalled without disabling, open `~/.claude/settings.json` and delete the `spinnerVerbs` entry, or restore its old value from `~/.claude/spinnolingo/backup.json` (the `raw` field).

## Development

```bash
python3 -m pip install pytest jsonschema
python3 -m pytest -q
python3 scripts/validate_packs.py
claude plugin validate . --strict
```

Never point development runs at your real settings file. Use a sandbox:

```bash
export SPINNOLINGO_SETTINGS_PATH=/tmp/sb/settings.json SPINNOLINGO_HOME=/tmp/sb/home
echo '{}' > /tmp/sb/settings.json
claude --plugin-dir .
```

(Claude Code itself still reads your real settings in that run. To watch the words appear in the spinner without touching them, also set `CLAUDE_CONFIG_DIR=/tmp/sb` and point `SPINNOLINGO_SETTINGS_PATH` at `/tmp/sb/settings.json`.)

### Releasing

1. Bump `version` in `.claude-plugin/plugin.json`. Users only receive updates when it changes.
2. Merge to `main`, then tag with `claude plugin tag --push` (creates `spinnolingo--v<version>`).
3. Create a GitHub release from the tag with **Generate release notes**. PR labels (`pack`, `enhancement`, `bug`) sort the notes into sections, see `.github/release.yml`.

## License

Code: MIT. Language packs: the license in each pack's `pack.json` (`en-es` is CC BY-SA 4.0).
