---
name: disable
description: Turn off spinnolingo and restore the original spinner words exactly as they were.
disable-model-invocation: true
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cli.py" disable)
---

Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cli.py" disable` and report the result in one or two lines. Learning progress is kept, so running `/spinnolingo:setup` later continues where the user left off. If the result starts with "error", say clearly that the original spinner was not fully restored and pass on what the message says to do. Do not describe it as a success.
