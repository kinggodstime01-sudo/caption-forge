# CaptionForge

Turn long subtitle cues into short, readable captions for TikTok, Reels and
YouTube Shorts.

Most transcription tools output sentence-length SRT cues. On a phone screen
those are walls of text. CaptionForge splits each cue into chunks of a few
words, redistributes the timing proportionally to word length, and can warn
you about captions that flash by too fast to read.

- **Zero dependencies** — Python 3.9+ standard library only
- Splits cues to a maximum word count (default: 4 words per caption)
- Proportional timing: longer words stay on screen slightly longer
- Optional uppercase output for bold short-form caption styles
- SRT and WebVTT output
- `--check` mode flags captions over a readable characters-per-second limit

## Usage

```bash
python captionforge.py sample.srt
python captionforge.py input.srt -o captions.srt --max-words 3 --uppercase
python captionforge.py input.srt --format vtt -o captions.vtt
python captionforge.py input.srt --check
```

Example output:

```srt
1
00:00:00,000 --> 00:00:01,400
Nobody believed this tiny

2
00:00:01,400 --> 00:00:02,800
change would double the
```

## As a library

```python
from captionforge import parse_srt, split_cues, format_srt

cues = split_cues(parse_srt(open("input.srt").read()), max_words=4)
print(format_srt(cues))
```

## Tests

```bash
python -m unittest
```

## Roadmap

- ASS output with word-by-word highlight timing for karaoke-style captions
- Silence-aware splitting using word-level timestamps (Whisper JSON input)
- Reading-speed auto-fix: merge or extend cues that fail `--check`

## Contributing

Issues and pull requests are welcome. Please include a failing test with bug
fixes, and keep the zero-dependency rule: standard library only.

## License

MIT — see [LICENSE](LICENSE).
