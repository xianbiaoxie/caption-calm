import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from caption_calm import fix_cues, lint_cues, parse_srt, parse_vtt, to_srt, to_vtt
from caption_calm.cli import main

SRT = """1
00:00:01,000 --> 00:00:03,500
The kettle is on. Sit down a minute.

2
00:00:03,400 --> 00:00:04,000
This cue overlaps and is far too short for its text length here.

3
00:00:06,000 --> 00:00:09,000
Rain on the window,
nothing to fix tonight.
"""


def test_parse_srt():
    cues = parse_srt(SRT)
    assert len(cues) == 3
    assert cues[0].start == 1.0 and cues[0].end == 3.5
    assert "kettle" in cues[0].text


def test_lint_finds_overlap_and_speed():
    kinds = {i.kind for i in lint_cues(parse_srt(SRT))}
    assert "overlap" in kinds
    assert "too-short" in kinds
    assert "reading-too-fast" in kinds


def test_fix_removes_overlap():
    fixed = fix_cues(parse_srt(SRT))
    kinds = {i.kind for i in lint_cues(fixed)}
    assert "overlap" not in kinds
    assert all(c.end > c.start for c in fixed)


def test_round_trip_srt_and_vtt():
    cues = parse_srt(SRT)
    assert parse_srt(to_srt(cues))[1].text == cues[1].text
    vtt = to_vtt(cues)
    assert vtt.startswith("WEBVTT")
    assert parse_vtt(vtt)[0].start == 1.0


def test_clean_file_has_no_issues():
    clean = parse_srt("1\n00:00:01,000 --> 00:00:04,000\nSlow down. Breathe.\n")
    assert lint_cues(clean) == []


def test_cli_check_and_fix(tmp_path, capsys):
    src = tmp_path / "in.srt"
    dst = tmp_path / "out.srt"
    src.write_text(SRT, encoding="utf-8")
    assert main(["check", str(src)]) == 1
    assert main(["fix", str(src), str(dst)]) == 0
    assert dst.exists()
    assert "overlap" not in {i.kind for i in lint_cues(parse_srt(dst.read_text()))}
