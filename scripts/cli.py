#!/usr/bin/env python3
"""spinnolingo command line, used by the /spinnolingo:* skills.

  cli.py setup [--pack ID] [--rotate-on prompt|session] [--words N]
               [--new-per-day N] [--translation-probability P] [--mode replace|append]
  cli.py disable
  cli.py stats
  cli.py switch PACK_ID
  cli.py packs
  cli.py validate FOLDER
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from spinnolingo import config, engine, packs, paths, scheduler, settings_io  # noqa: E402

MIN_PY = (3, 8)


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
        print("Spinner words now: " + ", ".join(words[:8]) + (" ..." if len(words) > 8 else ""))
    return 0 if status.startswith("ok") else 1


def cmd_setup(args):
    if sys.version_info < MIN_PY:
        print("Python %d.%d or newer is required, found %s" % (MIN_PY + (sys.version.split()[0],)))
        return 1
    cfg = config.load()
    updates = {
        "pack": args.pack, "rotate_on": args.rotate_on, "words_per_rotation": args.words,
        "new_per_day": args.new_per_day, "translation_probability": args.translation_probability,
        "mode": args.mode,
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
    cfg["enabled"] = True
    config.save(cfg)
    print("Python %s OK" % sys.version.split()[0])
    print("Config: " + ", ".join("%s=%s" % (k, cfg[k]) for k in config.DEFAULTS))
    return _rotate_and_report(cfg)


def cmd_disable(_args):
    cfg = config.load()
    cfg["enabled"] = False
    config.save(cfg)
    status = settings_io.restore()
    print("spinnolingo disabled. Learning progress is kept in %s." % paths.state_path())
    print("Restore: %s" % status)
    return 0 if not status.startswith("error") else 1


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
    s = scheduler.stats(pack.entries, pstate)
    print("Pack: %s (%s)   enabled: %s   rotation: per %s"
          % (pack.id, pack.meta.get("name", ""), cfg["enabled"], cfg["rotate_on"]))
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


def cmd_validate(args):
    problems = packs.validate(Path(args.folder))
    if problems:
        print("%d problems:" % len(problems))
        for p in problems:
            print("  - " + p)
        return 1
    print("ok")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="spinnolingo")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("setup")
    s.add_argument("--pack")
    s.add_argument("--rotate-on", choices=["prompt", "session"])
    s.add_argument("--words", type=int)
    s.add_argument("--new-per-day", type=int)
    s.add_argument("--translation-probability", type=float)
    s.add_argument("--mode", choices=["replace", "append"])
    s.set_defaults(func=cmd_setup)
    sub.add_parser("disable").set_defaults(func=cmd_disable)
    sub.add_parser("stats").set_defaults(func=cmd_stats)
    sub.add_parser("packs").set_defaults(func=cmd_packs)
    sw = sub.add_parser("switch")
    sw.add_argument("pack")
    sw.set_defaults(func=cmd_switch)
    v = sub.add_parser("validate")
    v.add_argument("folder")
    v.set_defaults(func=cmd_validate)
    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
