---
name: stats
description: Show spinnolingo learning progress (words seen, Leitner box distribution).
disable-model-invocation: true
allowed-tools: Bash(python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cli.py" stats)
---

## Current progress

!`python3 "${CLAUDE_PLUGIN_ROOT}/scripts/cli.py" stats`

Show the progress above to the user in a compact form, keeping the box bars. Add one sentence explaining that words move up a box each time they come back on the spinner after their review interval, and that box 5 is the longest interval.
