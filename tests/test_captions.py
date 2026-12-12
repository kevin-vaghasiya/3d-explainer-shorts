"""Exercise timings and caption rendering without paid calls or a model download."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_shotlist import load_alignment
from caption_video import WIDTH, HEIGHT, YELLOW, strip, timeline


class CaptionsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "sample.json"

    def test_elevenlabs_character_times(self):
        text = "It floats."
        times = {"characters": list(text),
                 "character_start_times_seconds": [i / 10 for i in range(len(text))],
                 "character_end_times_seconds": [(i + 1) / 10 for i in range(len(text))]}
        self.file.write_text(json.dumps({"text": text, "alignment": times}))
        words, provider, _ = load_alignment(self.file, text)
        self.assertEqual(provider, "elevenlabs_alignment")
        self.assertEqual(words, [{"word": "It", "start": 0, "end": .2},
                                 {"word": "floats.", "start": .3, "end": .9}])
        frames = timeline([{"vo": text, "words": words}], 30, 36)
        self.assertEqual(frames[5], (("IT", "FLOATS"), 0))
        self.assertEqual(frames[6][1], -1)
        self.assertEqual(frames[9][1], 1)
        self.assertIsNone(frames[33])
        with self.assertRaises(ValueError):
            load_alignment(self.file, "It sinks.")
        times["characters"][0] = "X"
        self.file.write_text(json.dumps({"normalized_alignment": times}))
        with self.assertRaises(ValueError):
            load_alignment(self.file, text)

    def test_custom_breaks_and_overlapping_times(self):
        words = [{"word": "When", "start": .1, "end": .6},
                 {"word": "the", "start": .2, "end": .3},
                 {"word": "river", "start": .5, "end": .7},
                 {"word": "floods,", "start": .7, "end": 1}]
        shots = [{"vo": "When the river floods,", "words": words}]
        self.file.write_text("WHEN THE RIVER\nFLOODS")
        frames = timeline(shots, 30, 36, self.file)
        self.assertEqual(frames[3][1], 0)
        self.assertEqual(frames[6][1], 1)
        self.assertEqual(frames[12][1], -1)
        self.assertEqual(frames[15][1], 2)
        self.assertEqual(frames[21], (("FLOODS",), 0))
        self.file.write_text("When the river\nsinks")
        with self.assertRaises(ValueError):
            timeline(shots, 30, 36, self.file)
        with self.assertRaises(ValueError):
            timeline([{"vo": "When", "words": []}], 30, 36)

    def test_glyphs_stay_fixed_while_yellow_moves(self):
        from PIL import Image
        masks = []
        for k in (0, 1, -1):
            im = Image.frombytes("RGBA", (WIDTH, HEIGHT), strip(("STEEL", "POSTS"), k))
            masks.append(im.getchannel("A").tobytes())
            counts = []
            for left in (0, WIDTH//2):
                half = im.crop((left, 0, left+WIDTH//2, HEIGHT))
                counts.append(half.tobytes().count(bytes((*YELLOW, 255))))
            self.assertEqual([n > 50 for n in counts], [k == 0, k == 1])
        self.assertEqual(len(set(masks)), 1)
