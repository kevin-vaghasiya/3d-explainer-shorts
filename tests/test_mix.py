"""Small real encodes to check the rendered timeline and late sound cues."""

import array
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

MIX = Path(__file__).resolve().parents[1] / "scripts" / "mix_final.py"


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
class MixTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.source("sine=f=440:d=0.5", "voice.wav")

    def source(self, synth, dst):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", synth, dst],
                       cwd=self.root, check=True)

    def mix(self, *args, voice="voice.wav", error=None, duration=2.0):
        result = subprocess.run([sys.executable, MIX, *args, "--voice", voice, "--out", "mix.mp4"],
                                cwd=self.root, capture_output=True, text=True, timeout=30)
        if error:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stderr)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        info = subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json",
                                        "mix.mp4"], cwd=self.root)
        video, audio = json.loads(info)["streams"]
        self.assertEqual((video["width"], video["height"]), (1080, 1920))
        self.assertEqual((audio["channels"], audio["sample_rate"]), (2, "48000"))
        for track in (video, audio):
            self.assertAlmostEqual(float(track["duration"]), duration, delta=0.001)
        return int(video["nb_frames"])

    def test_tail_and_offset(self):
        self.source("color=size=90x160:rate=30:duration=2", "frame_%04d.png")
        self.source("sine=f=770:d=0.35", "music.wav")
        self.source("sine=f=1500:d=0.2", "ping.wav")
        shots = {"fps": 30, "frame_end": 60,
                 "shots": [{"start": 0.9, "sfx": ["ping", "ping@0.65"]}]}
        (self.root / "shots.json").write_text(json.dumps(shots))
        args = ("--frames", ".", "--shots", "shots.json", "--sfx-dir", ".", "--music", "music.wav")
        self.assertEqual(self.mix(*args), 60)
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", "mix.mp4", "-vn", "-ac", "1",
                                       "-f", "s16le", "-"], cwd=self.root)
        samples = array.array("h", raw)

        def peak(t):
            start = round(t * 48000)
            return max(map(abs, samples[start:start + 1920]))

        # Both effects follow the narration, and the looped music fades to the end.
        for onset in (0.9, 1.55):
            self.assertGreater(peak(onset), 3 * peak(onset - 0.05))
        self.assertGreater(peak(1.82), 2 * peak(1.96))
        (self.root / "frame_0021.png").unlink()
        self.mix(*args, error="Missing frame")

    def test_fractional_second_tail(self):
        # loudnorm processes blocks of 100 ms. The tail here is only one frame.
        self.source("color=size=90x160:rate=30:duration=4.53", "house.mp4")
        self.assertEqual(self.mix("--video", "house.mp4", duration=136/30), 136)

    def test_video_native_fps_and_overrun(self):
        self.source("color=size=90x160:rate=24:duration=2", "video.mp4")
        self.assertEqual(self.mix("--video", "video.mp4"), 48)
        self.source("sine=d=2.5", "long.wav")
        self.mix("--video", "video.mp4", voice="long.wav", error="exceeds video")
