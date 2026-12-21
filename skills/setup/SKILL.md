---
name: setup
description: Turn on spinnolingo. Choose a language pack, how often the spinner words rotate, and how often translations are shown.
argument-hint: "[pack-id]"
disable-model-invocation: true
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cli.py" *), Bash(python3 --version)
---

Set up spinnolingo, which writes vocabulary into the `spinnerVerbs` key of the user's Claude Code settings.json. Only that key is changed, and the original value is backed up first.

1. Run `python3 --version`. If it fails or is older than 3.8, tell the user to install Python 3.8 or newer and stop.
2. Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cli.py" packs` to list the available packs.
3. Unless the user already gave the choices in "$ARGUMENTS", ask them (in one question round, with these defaults recommended):
   - Pack: one of the listed ids (default `en-es`).
   - Rotation: `prompt` (new words every message, default) or `session` (new words when a session starts).
   - Recall mode: how often the translation is shown, as a probability from 0 to 1 (default 0.5; lower means more active recall).
   - New words per day (default 20).
4. Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cli.py" setup --pack <id> --rotate-on <prompt|session> --translation-probability <p> --new-per-day <n>`.
5. Report the result in two or three short lines. Mention that `/spinnolingo:stats` shows progress and `/spinnolingo:disable` restores the original spinner, and that they should run disable before uninstalling the plugin.
