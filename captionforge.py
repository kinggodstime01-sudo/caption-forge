"""Core SRT parsing, cue splitting and formatting.

No third-party dependencies: Python 3.9+ standard library only.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_TAG_RE = re.compile(r"<[^>]+>")
_TIME_RE = re.compile(
    r"(\d+):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->\s*"
    r"(\d+):(\d{2}):(\d{2})[,.](\d{1,3})"
)


@dataclass
class Cue:
    start_ms: int
    end_ms: int
    text: str

    @property
    def duration_ms(self) -> int:
        return max(0, self.end_ms - self.start_ms)

    @property
    def chars_per_second(self) -> float:
        if self.duration_ms == 0:
            return float("inf")
        return len(self.text) / (self.duration_ms / 1000.0)


def _to_ms(h: str, m: str, s: str, ms: str) -> int:
    return ((int(h) * 60 + int(m)) * 60 + int(s)) * 1000 + int(ms.ljust(3, "0"))


def _fmt_ms(total_ms: int, sep: str) -> str:
    total_ms = max(0, int(total_ms))
    h, rem = divmod(total_ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def clean_text(text: str) -> str:
    """Strip markup tags and collapse whitespace."""
    return " ".join(_TAG_RE.sub("", text).split())


def parse_srt(content: str) -> list[Cue]:
    """Parse SRT content into cues. Malformed blocks are skipped."""
    cues: list[Cue] = []
    blocks = re.split(r"\n\s*\n", content.replace("\r\n", "\n").strip())
    for block in blocks:
        lines = [ln for ln in block.split("\n") if ln.strip()]
        if not lines:
            continue
        match = None
        time_idx = None
        for i, line in enumerate(lines):
            match = _TIME_RE.search(line)
            if match:
                time_idx = i
                break
        if match is None or time_idx is None:
            continue
        start = _to_ms(*match.groups()[:4])
        end = _to_ms(*match.groups()[4:])
        text = clean_text(" ".join(lines[time_idx + 1:]))
        if text and end > start:
            cues.append(Cue(start, end, text))
    cues.sort(key=lambda c: c.start_ms)
    return cues


def split_cues(
    cues: list[Cue],
    max_words: int = 4,
    uppercase: bool = False,
    min_duration_ms: int = 400,
) -> list[Cue]:
    """Split each cue into chunks of at most ``max_words`` words.

    Chunk timing is distributed proportionally to word length, so longer
    words stay on screen slightly longer. Chunks never overlap the next
    original cue.
    """
    if max_words < 1:
        raise ValueError("max_words must be at least 1")
    out: list[Cue] = []
    for cue in cues:
        words = cue.text.split()
        if not words:
            continue
        chunks = [words[i:i + max_words] for i in range(0, len(words), max_words)]
        weights = [sum(len(w) for w in chunk) + len(chunk) for chunk in chunks]
        total_weight = sum(weights) or 1
        cursor = cue.start_ms
        for idx, (chunk, weight) in enumerate(zip(chunks, weights)):
            if idx == len(chunks) - 1:
                end = cue.end_ms
            else:
                share = round(cue.duration_ms * weight / total_weight)
                end = min(cue.end_ms, cursor + max(min_duration_ms, share))
            text = " ".join(chunk)
            out.append(Cue(cursor, max(end, cursor + 1),
                           text.upper() if uppercase else text))
            cursor = end
    return out


def format_srt(cues: list[Cue]) -> str:
    parts = []
    for i, cue in enumerate(cues, 1):
        parts.append(
            f"{i}\n{_fmt_ms(cue.start_ms, ',')} --> {_fmt_ms(cue.end_ms, ',')}\n{cue.text}\n"
        )
    return "\n".join(parts)


def format_vtt(cues: list[Cue]) -> str:
    parts = ["WEBVTT\n"]
    for cue in cues:
        parts.append(
            f"{_fmt_ms(cue.start_ms, '.')} --> {_fmt_ms(cue.end_ms, '.')}\n{cue.text}\n"
        )
    return "\n".join(parts)


def check_cues(cues: list[Cue], max_cps: float = 20.0) -> list[str]:
    """Return human-readable warnings for cues that are hard to read."""
    warnings = []
    for i, cue in enumerate(cues, 1):
        if cue.chars_per_second > max_cps:
            warnings.append(
                f"cue {i}: {cue.chars_per_second:.1f} chars/sec "
                f"(over {max_cps:.0f}) - \"{cue.text}\""
            )
        if cue.duration_ms < 400:
            warnings.append(f"cue {i}: only {cue.duration_ms}ms on screen")
    return warnings


import argparse
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="captionforge",
        description="Split long SRT cues into short, readable captions "
                    "for TikTok, Reels and YouTube Shorts.",
    )
    parser.add_argument("input", help="input .srt file")
    parser.add_argument("-o", "--output", help="output file (default: stdout)")
    parser.add_argument("--max-words", type=int, default=4,
                        help="maximum words per caption (default: 4)")
    parser.add_argument("--uppercase", action="store_true",
                        help="uppercase caption text")
    parser.add_argument("--format", choices=["srt", "vtt"], default="srt",
                        help="output format (default: srt)")
    parser.add_argument("--check", action="store_true",
                        help="also report captions that are too fast to read")
    args = parser.parse_args(argv)

    content = Path(args.input).read_text(encoding="utf-8-sig")
    cues = split_cues(parse_srt(content), max_words=args.max_words,
                      uppercase=args.uppercase)
    if not cues:
        print("No valid cues found in input.", file=sys.stderr)
        return 1

    rendered = format_vtt(cues) if args.format == "vtt" else format_srt(cues)
    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
        print(f"Wrote {len(cues)} captions to {args.output}", file=sys.stderr)
    else:
        sys.stdout.write(rendered)

    if args.check:
        for warning in check_cues(cues):
            print(f"warning: {warning}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
