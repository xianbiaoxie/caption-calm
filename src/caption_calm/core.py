"""Subtitle linting/fixing tuned for slow, calm narration.

Checks: overlaps, too-short/too-long cues, reading speed (chars/sec),
line length and line count, gaps too small to breathe. Fixes are
conservative: clamp overlaps, extend short cues into following silence,
merge tiny gaps. Text itself is never rewritten.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

TS_RE = re.compile(
    r"(\d+):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d+):(\d{2}):(\d{2})[,.](\d{3})"
)


@dataclass
class Cue:
    start: float  # seconds
    end: float
    text: str

    @property
    def duration(self) -> float:
        return self.end - self.start

    @property
    def chars(self) -> int:
        return len(self.text.replace("\n", " ").strip())

    @property
    def cps(self) -> float:
        return self.chars / self.duration if self.duration > 0 else float("inf")


@dataclass
class Issue:
    cue_index: int  # 1-based
    kind: str
    detail: str

    def __str__(self) -> str:
        return f"cue {self.cue_index}: {self.kind} ({self.detail})"


@dataclass
class Rules:
    max_cps: float = 17.0  # calm narration: slower than broadcast 20+
    min_duration: float = 1.2
    max_duration: float = 7.0
    max_line_chars: int = 42
    max_lines: int = 2
    min_gap: float = 0.08  # seconds of silence between cues


def _ts_to_seconds(h, m, s, ms) -> float:
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


def _parse_blocks(text: str) -> list[Cue]:
    cues = []
    for block in re.split(r"\n\s*\n", text.strip()):
        match = TS_RE.search(block)
        if not match:
            continue
        start = _ts_to_seconds(*match.groups()[:4])
        end = _ts_to_seconds(*match.groups()[4:])
        lines = block[match.end():].strip().splitlines()
        body = "\n".join(line.strip() for line in lines if line.strip())
        if body:
            cues.append(Cue(start, end, body))
    return cues


def parse_srt(text: str) -> list[Cue]:
    return _parse_blocks(text)


def parse_vtt(text: str) -> list[Cue]:
    body = re.sub(r"^WEBVTT.*?\n", "", text.strip(), count=1, flags=re.S)
    return _parse_blocks(body)


def _fmt(seconds: float, sep: str) -> str:
    seconds = max(0.0, seconds)
    h = int(seconds // 3600)
    m = int(seconds % 3600 // 60)
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".", sep)


def to_srt(cues: list[Cue]) -> str:
    parts = []
    for i, cue in enumerate(cues, 1):
        parts.append(f"{i}\n{_fmt(cue.start, ',')} --> {_fmt(cue.end, ',')}\n{cue.text}\n")
    return "\n".join(parts)


def to_vtt(cues: list[Cue]) -> str:
    parts = ["WEBVTT\n"]
    for cue in cues:
        parts.append(f"{_fmt(cue.start, '.')} --> {_fmt(cue.end, '.')}\n{cue.text}\n")
    return "\n".join(parts)


def lint_cues(cues: list[Cue], rules: Rules | None = None) -> list[Issue]:
    rules = rules or Rules()
    issues: list[Issue] = []
    for i, cue in enumerate(cues, 1):
        if cue.duration <= 0:
            issues.append(Issue(i, "non-positive-duration", f"{cue.duration:.2f}s"))
            continue
        if cue.duration < rules.min_duration:
            issues.append(Issue(i, "too-short", f"{cue.duration:.2f}s < {rules.min_duration}s"))
        if cue.duration > rules.max_duration:
            issues.append(Issue(i, "too-long", f"{cue.duration:.2f}s > {rules.max_duration}s"))
        if cue.cps > rules.max_cps:
            issues.append(Issue(i, "reading-too-fast", f"{cue.cps:.1f} cps > {rules.max_cps}"))
        lines = cue.text.splitlines()
        if len(lines) > rules.max_lines:
            issues.append(Issue(i, "too-many-lines", f"{len(lines)} lines"))
        for line in lines:
            if len(line) > rules.max_line_chars:
                issues.append(
                    Issue(i, "line-too-long", f"{len(line)} chars > {rules.max_line_chars}")
                )
                break
        if i < len(cues):
            gap = cues[i].start - cue.end
            if gap < 0:
                issues.append(Issue(i, "overlap", f"overlaps next cue by {-gap:.2f}s"))
            elif gap < rules.min_gap:
                issues.append(Issue(i, "gap-too-small", f"{gap:.3f}s"))
    return issues


def fix_cues(cues: list[Cue], rules: Rules | None = None) -> list[Cue]:
    """Return a fixed copy: no overlaps, min duration/gap where silence allows."""
    rules = rules or Rules()
    fixed = [Cue(c.start, c.end, c.text) for c in cues]
    for i, cue in enumerate(fixed):
        next_start = fixed[i + 1].start if i + 1 < len(fixed) else None
        # Extend too-short cues into following silence.
        if cue.duration < rules.min_duration:
            wanted = cue.start + rules.min_duration
            if next_start is None:
                cue.end = wanted
            else:
                cue.end = min(wanted, next_start - rules.min_gap)
        # Clamp overlaps / enforce minimum gap.
        if next_start is not None and cue.end > next_start - rules.min_gap:
            cue.end = max(cue.start + 0.1, next_start - rules.min_gap)
        if cue.end <= cue.start:
            cue.end = cue.start + 0.1
    return fixed
