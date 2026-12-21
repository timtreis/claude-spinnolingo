---
name: switch
description: Switch spinnolingo to another language pack. Progress for each pack is kept.
argument-hint: "[pack-id]"
disable-model-invocation: true
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cli.py" *)
---

1. If "$ARGUMENTS" names a pack id, use it. Otherwise run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cli.py" packs` and ask the user which pack to use.
2. Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cli.py" switch <pack-id>` and report the result in one or two lines.
