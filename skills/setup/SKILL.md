---
name: setup
description: Turn on spinnolingo. Choose a language pack, a starting level, how many new words to learn per day, and word or sentence mode.
argument-hint: "[pack-id]"
disable-model-invocation: true
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cli.py" *), Bash(python3 --version)
---

Set up spinnolingo, which writes vocabulary into the `spinnerVerbs` key of the user's Claude Code settings.json. Only that key is changed, and the original value is backed up first.

1. Run `python3 --version`. If it fails or is older than 3.9, tell the user to install Python 3.9 or newer and stop.
2. Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cli.py" packs` to list the available packs.
3. Unless the user already gave the choices in "$ARGUMENTS", ask them (in one question round, with these defaults recommended):
   - Pack: one of the listed ids (default `en-es`).
   - Level: `beginner` (start with the most frequent words, default), `intermediate` (skip the 500 most frequent words) or `advanced` (skip the 1500 most frequent words).
   - New words per day (default 20).
   - Mode: `word` (one word with its translation, default) or `sentence` (a very short sentence with its translation that uses the word; words without a sentence are shown on their own).
4. Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cli.py" setup --pack <id> --level <level> --new-per-day <n> --mode <mode>`.
5. Report the result in two or three short lines. Explain that one word (or, in sentence mode, a short sentence) with its translation appears on the spinner per message, and that words come back on a spaced-repetition schedule. Mention that `/spinnolingo:stats` shows progress and `/spinnolingo:disable` restores the original spinner, and that they should run disable before uninstalling the plugin.
