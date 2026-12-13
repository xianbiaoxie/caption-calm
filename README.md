# caption-calm

Lint and fix SRT/VTT subtitles for calm narration videos — bedtime stories,
sleep ambience with sparse text, slow voiceover.

Broadcast subtitle rules assume fast reading. Calm content needs the opposite:
fewer characters per second, longer minimum cue time, and real silence
between cues so the viewer can breathe. caption-calm checks for that and
fixes timing conservatively. It never rewrites your words.

## Checks

- Overlapping cues and gaps too small to notice
- Cues shorter than 1.2s or longer than 7s
- Reading speed above 17 chars/sec (configurable; broadcast is 20+)
- Lines over 42 chars, more than 2 lines

## Usage

```bash
python -m caption_calm.cli check story.srt
python -m caption_calm.cli fix story.srt story-fixed.srt
python -m caption_calm.cli check story.vtt --max-cps 15
```

`check` exits non-zero when issues are found, so it can gate a publish
checklist. `fix` clamps overlaps, enforces a minimum gap, and extends
too-short cues into following silence; issues it cannot fix by timing alone
(e.g. a line that is simply too long) are reported, not hidden.

## Python API

```python
from caption_calm import parse_srt, lint_cues, fix_cues, to_srt

cues = parse_srt(open("story.srt").read())
print(lint_cues(cues))
open("story-fixed.srt", "w").write(to_srt(fix_cues(cues)))
```

## Development

```bash
python -m pytest tests/
```

Standard library only. MIT license — see [LICENSE](LICENSE).
