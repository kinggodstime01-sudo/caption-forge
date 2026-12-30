import unittest

from captionforge import (
    check_cues, format_srt, format_vtt, parse_srt, split_cues,
)

SAMPLE = """1
00:00:00,000 --> 00:00:04,000
This is a long caption that needs splitting into pieces

2
00:00:04,500 --> 00:00:06,000
<i>Short one</i>
"""


class ParseTests(unittest.TestCase):
    def test_parses_cues_and_strips_tags(self):
        cues = parse_srt(SAMPLE)
        self.assertEqual(len(cues), 2)
        self.assertEqual(cues[1].text, "Short one")
        self.assertEqual(cues[0].duration_ms, 4000)

    def test_skips_malformed_blocks(self):
        self.assertEqual(parse_srt("not a subtitle file"), [])


class SplitTests(unittest.TestCase):
    def test_splits_to_max_words(self):
        cues = split_cues(parse_srt(SAMPLE), max_words=4)
        self.assertTrue(all(len(c.text.split()) <= 4 for c in cues))

    def test_timing_stays_inside_original_cue(self):
        cues = split_cues(parse_srt(SAMPLE), max_words=3)
        first_block = [c for c in cues if c.start_ms < 4500]
        self.assertEqual(first_block[0].start_ms, 0)
        self.assertEqual(first_block[-1].end_ms, 4000)
        for prev, nxt in zip(cues, cues[1:]):
            self.assertLessEqual(prev.end_ms, nxt.start_ms + 1)

    def test_uppercase(self):
        cues = split_cues(parse_srt(SAMPLE), max_words=4, uppercase=True)
        self.assertTrue(all(c.text == c.text.upper() for c in cues))

    def test_rejects_bad_max_words(self):
        with self.assertRaises(ValueError):
            split_cues(parse_srt(SAMPLE), max_words=0)


class FormatTests(unittest.TestCase):
    def test_srt_round_trip(self):
        cues = split_cues(parse_srt(SAMPLE), max_words=4)
        again = parse_srt(format_srt(cues))
        self.assertEqual([c.text for c in again], [c.text for c in cues])

    def test_vtt_header(self):
        cues = split_cues(parse_srt(SAMPLE), max_words=4)
        self.assertTrue(format_vtt(cues).startswith("WEBVTT"))

    def test_check_flags_fast_cues(self):
        fast = parse_srt(
            "1\n00:00:00,000 --> 00:00:00,500\n"
            "way too many characters for half a second\n"
        )
        self.assertTrue(check_cues(fast))


if __name__ == "__main__":
    unittest.main()
