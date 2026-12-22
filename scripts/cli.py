#!/usr/bin/env python3
"""spinnolingo command line, used by the /spinnolingo:* skills.

  cli.py setup [--pack ID] [--level beginner|intermediate|advanced | --start-rank N]
               [--new-per-day N] [--mode word|sentence]
  cli.py disable
  cli.py stats
  cli.py switch PACK_ID
  cli.py packs
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from spinnolingo import config, engine, packs, paths, scheduler  # noqa: E402

def _pack_line(pid, folder):
    entries, _ = packs.read_words(folder / "words.tsv")
    try:
        name = json.loads((folder / "pack.json").read_text(encoding="utf-8")).get("name", "")
    except (OSError, ValueError):
        name = ""
    where = "user" if folder.parent == paths.user_decks_dir() else "built-in"
    return "%-8s %-40s %5d words  (%s)" % (pid, name, len(entries), where)


def cmd_packs(_args):
    found = packs.available()
    if not found:
        print("No packs found.")
        return 1
    for pid, folder in found.items():
        print(_pack_line(pid, folder))
    return 0


def _rotate_and_report(cfg):
    status, words = engine.rotate_now("setup", cfg)
    print("Settings file: %s" % paths.settings_path())
    print("Result: %s" % status)
    if words:
        print("First word: " + words[0])
    return 0 if status.startswith("ok") else 1


def cmd_setup(args):
    cfg = config.load()
    updates = {
        "pack": args.pack, "new_per_day": args.new_per_day, "mode": args.mode,
        "start_rank": config.LEVELS[args.level] if args.level else args.start_rank,
    }
    for k, v in updates.items():
        if v is not None:
            try:
                cfg[k] = config.coerce(k, v)
            except (ValueError, TypeError) as e:
                print("Invalid value: %s" % e)
                return 1
    if cfg["pack"] not in packs.available():
        print("Unknown pack %r. Available packs:" % cfg["pack"])
        cmd_packs(args)
        return 1
    sp = paths.settings_path()
    if not sp.exists():
        sp.parent.mkdir(parents=True, exist_ok=True)
        sp.write_text("{}\n", encoding="utf-8")
        print("Created %s (it did not exist)." % sp)
    previous = config.load()
    cfg["enabled"] = True
    print("Config: " + ", ".join("%s=%s" % (k, cfg[k]) for k in config.DEFAULTS))
    code = _rotate_and_report(cfg)
    # Only stay enabled if the first word actually reached settings.json.
    config.save(cfg if code == 0 else dict(previous, enabled=False))
    return code


def cmd_disable(_args):
    status = engine.disable()
    print("spinnolingo disabled. Learning progress is kept in %s." % paths.state_path())
    print("Restore: %s" % status)
    return 0 if status.startswith("ok") else 1


def cmd_switch(args):
    cfg = config.load()
    if args.pack not in packs.available():
        print("Unknown pack %r. Available packs:" % args.pack)
        cmd_packs(args)
        return 1
    cfg["pack"] = args.pack
    config.save(cfg)
    print("Switched to %s. Progress for each pack is kept separately." % args.pack)
    if not cfg["enabled"]:
        print("spinnolingo is not enabled; run /spinnolingo:setup to start.")
        return 0
    return _rotate_and_report(cfg)


def cmd_stats(_args):
    cfg = config.load()
    pack = packs.load(cfg["pack"])
    if pack is None:
        print("Pack %r not found." % cfg["pack"])
        return 1
    pstate = engine.load_state().get("packs", {}).get(pack.id, {})
    s = scheduler.stats(pack.entries, pstate, cfg["start_rank"])
    print("Pack: %s (%s)   enabled: %s   mode: %s"
          % (pack.id, pack.meta.get("name", ""), cfg["enabled"], cfg["mode"]))
    if s["skipped"]:
        print("Starting level: rank %d (the %d most frequent words are treated as known)"
              % (cfg["start_rank"], s["skipped"]))
    pct = 100.0 * s["words_seen"] / s["total_words"] if s["total_words"] else 0.0
    print("Words seen: %d of %d (%.1f%%)   new today: %d of %d   total exposures: %d"
          % (s["words_seen"], s["total_words"], pct, s["new_today"], cfg["new_per_day"], s["times_shown"]))
    print("Leitner boxes (review interval):")
    top = max(s["boxes"]) or 1
    for b, count in enumerate(s["boxes"]):
        days = scheduler.INTERVAL_DAYS[b]
        label = "same day" if days == 0 else "%d day%s" % (days, "" if days == 1 else "s")
        print("  box %d (%-8s) %5d  %s" % (b, label, count, "#" * round(30 * count / top)))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="spinnolingo")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("setup")
    s.add_argument("--pack")
    lvl = s.add_mutually_exclusive_group()
    lvl.add_argument("--level", choices=sorted(config.LEVELS, key=config.LEVELS.get))
    lvl.add_argument("--start-rank", type=int)
    s.add_argument("--new-per-day", type=int)
    s.add_argument("--mode", choices=config.MODES)
    s.set_defaults(func=cmd_setup)
    sub.add_parser("disable").set_defaults(func=cmd_disable)
    sub.add_parser("stats").set_defaults(func=cmd_stats)
    sub.add_parser("packs").set_defaults(func=cmd_packs)
    sw = sub.add_parser("switch")
    sw.add_argument("pack")
    sw.set_defaults(func=cmd_switch)
    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
