#!/usr/bin/env python3
"""Tests with a generated video (colour pattern and tones), not a real recording."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import render_shorts as r

# Tone from 0-10s, silence 10-13s, tone 13-26s
AUDIO = "aevalsrc='0.1*sin(2*PI*330*t)*(lt(t,10)+gte(t,13))':s=44100:d=26"


def make_video(path, filters="null", audio=True):
    args = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=25:duration=26"]
    if audio:
        args += ["-f", "lavfi", "-i", AUDIO, "-c:a", "aac"]
    args += ["-vf", filters, "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(path)]
    subprocess.run(args, check=True)


SRT = """1
00:00:00,500 --> 00:00:05,000
Sorting algorithms are crucial for

2
00:00:04,000 --> 00:00:09,500
organizing data. We explore bubble sort.

3
00:00:13,200 --> 00:00:19,000
Merge sort splits the {array} then merges.

4
00:00:19,000 --> 00:00:25,000
Quick sort uses a pivot 2 times.
"""


class Logic(unittest.TestCase):
    def test_words_do_not_overlap(self):
        words = r.read_words(SRT)
        self.assertTrue(all(a["end"] <= b["start"] + 1e-6 for a, b in zip(words, words[1:])))

    def test_keep_and_remap(self):
        keep = r.keep_ranges(26, [(10, 13)])
        self.assertEqual(len(keep), 2)
        self.assertAlmostEqual(r.remap(14, keep), 14 - (keep[1][0] - keep[0][1]), places=5)
        self.assertEqual(r.keep_ranges(10, []), [(0.0, 10.0)])
        self.assertEqual(r.keep_ranges(10, [(0, 2), (8, 10)]), [(54 / 30, 246 / 30)])

    def test_subtitle_text_is_escaped(self):
        ass = r.build_ass([{"text": "{\\x}", "start": 0, "end": 1}], set(), "", 1, "DejaVu Sans")
        self.assertIn("(/x)", ass)


class Render(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.temp.name)
        make_video(cls.dir / "source file.mp4")
        (cls.dir / "captions.srt").write_text(SRT)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def render(self, moments, source="source file.mp4", out="out", extra=(), duration=26):
        job = {"videoId": "test", "title": "Sorting Algorithms", "durationSeconds": duration, "moments": moments}
        (self.dir / "job.json").write_text(json.dumps(job))
        code = r.main([
            "--source", str(self.dir / source), "--job", str(self.dir / "job.json"),
            "--captions", str(self.dir / "captions.srt"), "--out", str(self.dir / out),
            "--preset", "ultrafast", *extra,
        ])
        return code, json.loads((self.dir / out / "render-report.json").read_text())["clips"]

    def moment(self, name, start, end):
        return {"momentId": name, "startSeconds": start, "endSeconds": end, "suggestedHook": "Why sorting matters"}

    def test_clips_format_silence_sync_and_loudness(self):
        code, clips = self.render([self.moment("a", 0.5, 25)])
        self.assertEqual(code, 0, clips)
        clip = clips[0]
        self.assertEqual((clip["width"], clip["height"]), (1080, 1920))
        self.assertGreater(clip["silenceRemovedSeconds"], 2)
        self.assertTrue(Path(clip["preview"]).is_file())
        info = r.probe(clip["file"])
        self.assertLess(abs(float(info["video"]["duration"]) - float(info["audio"]["duration"])), 0.12)
        log = r.ffmpeg("-i", clip["file"], "-af", "loudnorm=print_format=json", "-f", "null", "-").stderr
        loudness = float(json.loads(log[log.rindex("{"):])["input_i"])
        self.assertAlmostEqual(loudness, -14, delta=1.5)
        # Running again must not render the same clip twice
        self.assertEqual(self.render([self.moment("a", 0.5, 25)])[1][0]["status"], "already_exists")

    def test_keep_silence(self):
        code, clips = self.render([self.moment("b", 0.5, 25)], out="keep", extra=["--keep-silence"])
        self.assertEqual(clips[0]["silenceRemovedSeconds"], 0)

    def test_bad_moment_does_not_stop_the_others(self):
        code, clips = self.render([self.moment("bad", 5, 90), self.moment("good", 13.2, 25)], out="mix")
        self.assertEqual(code, 1)
        self.assertEqual([c["status"] for c in clips], ["failed", "rendered"])

    def test_black_bars_and_no_audio(self):
        make_video(self.dir / "bars.mp4", "scale=960:720,pad=1280:720:160:0", audio=False)
        code, clips = self.render([self.moment("c", 0.5, 22)], source="bars.mp4", out="bars")
        self.assertEqual(code, 0, clips)
        self.assertTrue(clips[0]["blackBarsRemoved"])
        self.assertFalse(clips[0]["hasAudio"])

    def test_wrong_source_is_refused(self):
        with self.assertRaises(SystemExit):
            self.render([self.moment("d", 0, 20)], duration=806)


if __name__ == "__main__":
    unittest.main()
