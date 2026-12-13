"""CLI: `caption-calm check file.srt` / `caption-calm fix in.srt out.srt`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .core import Rules, fix_cues, lint_cues, parse_srt, parse_vtt, to_srt, to_vtt


def _load(path: str):
    text = Path(path).read_text(encoding="utf-8-sig")
    return parse_vtt(text) if path.lower().endswith(".vtt") else parse_srt(text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="caption-calm",
        description="Lint and fix SRT/VTT subtitles for calm narration videos.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "fix"):
        p = sub.add_parser(name)
        p.add_argument("input")
        if name == "fix":
            p.add_argument("output")
        p.add_argument("--max-cps", type=float, default=17.0)
    args = parser.parse_args(argv)

    try:
        cues = _load(args.input)
    except OSError as exc:
        print(f"caption-calm: error: {exc}", file=sys.stderr)
        return 1
    if not cues:
        print("caption-calm: error: no cues found", file=sys.stderr)
        return 1

    rules = Rules(max_cps=args.max_cps)
    if args.command == "check":
        issues = lint_cues(cues, rules)
        for issue in issues:
            print(issue)
        print(f"{len(cues)} cues, {len(issues)} issue(s)")
        return 1 if issues else 0

    fixed = fix_cues(cues, rules)
    out = to_vtt(fixed) if args.output.lower().endswith(".vtt") else to_srt(fixed)
    Path(args.output).write_text(out, encoding="utf-8")
    remaining = lint_cues(fixed, rules)
    print(f"{args.input} -> {args.output}: {len(fixed)} cues, {len(remaining)} issue(s) remain")
    for issue in remaining:
        print(f"  {issue}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
