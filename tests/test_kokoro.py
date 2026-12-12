"""Regression tests for local voice timing, without downloading Kokoro."""
import sys
import unittest
from importlib.util import find_spec
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from kokoro_tts import RATE, align, synthesize


class KokoroTimingTests(unittest.TestCase):
    def test_original_spelling_and_split_tokens(self):
        parts = [("do", 0, 1800), ("nt", 1800, 3600), ("pay", 3600, 7200),
                 ("3500", 7200, 18000)]
        words = align("Don’t pay — $3,500!", parts)
        self.assertEqual([w["word"] for w in words], ["Don’t", "pay", "$3,500!"])
        self.assertEqual(words[0]["end"], 3600 / RATE)
        with self.assertRaises(ValueError):
            align("Don’t pay $3,000!", parts)

    @unittest.skipUnless(find_spec("numpy"), "local voice synthesis requires numpy")
    def test_trimmed_chunks_and_pause_on_the_final_clock(self):
        import numpy as np

        def pipeline(line, voice, speed):
            for word in line.split():
                audio = np.pad(np.full(4800, 0.25, dtype=np.float32), 4800)
                token = SimpleNamespace(text=word, start_ts=0.2, end_ts=0.4)
                tensor = SimpleNamespace(cpu=lambda: SimpleNamespace(numpy=lambda: audio))
                yield SimpleNamespace(tokens=[token], audio=tensor)

        pcm, words = synthesize(["Two chunks.", "Next."], pipeline, "am_michael", 1, 0.1)
        starts = [round(w["start"] * RATE) for w in words]
        ends = [round(w["end"] * RATE) for w in words]
        self.assertEqual(len(words), 3)
        self.assertEqual(starts[2] - starts[1], starts[1] - starts[0] + 2400)
        for start, end in zip(starts, ends):
            self.assertEqual(end - start, 4800)
            self.assertTrue(np.all(pcm[start:end]))
            self.assertEqual(pcm[start - 1], 0)
            self.assertEqual(pcm[end], 0)
