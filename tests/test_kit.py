#!/usr/bin/env python3
"""End-to-end checks for the kit. Draws its own sample clips with ffmpeg into a temp folder.

  python3 tests/test_kit.py

Needs ffmpeg and ffprobe on PATH (or VR_FFMPEG / VR_FFPROBE). Exits 0 when all pass.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(ROOT, "skills", "video-replicate", "scripts")
ST = os.path.join(ROOT, "skills", "style-copy", "scripts", "style_tokens.py")
sys.path.insert(0, S)
import vrlib  # noqa: E402

ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")


def run(script, *args):
    path = script if os.path.isabs(script) else os.path.join(S, script)
    p = subprocess.run([sys.executable, path] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=ENV)
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


class Kit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.d = cls.tmp.name
        rc, out, err = run("make_sample.py", "--out", cls.d)
        assert rc == 0, err
        cls.ref = os.path.join(cls.d, "ref.mp4")
        cls.work = os.path.join(cls.d, "work")
        rc, out, err = run("measure.py", cls.ref, "--out", cls.work)
        assert rc == 0, err
        cls.style = {}
        for n in ("lookA_1", "lookA_2", "lookA_3", "lookA_holdout", "lookB"):
            o = os.path.join(cls.d, "st", n)
            rc, out, err = run("measure.py", os.path.join(cls.d, "style", n + ".mp4"), "--out", o, "--no-frames")
            assert rc == 0, err
            cls.style[n] = os.path.join(o, "measurement.json")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def p(self, *parts):
        return os.path.join(self.d, *parts)

    def test_help_everywhere(self):
        scripts = [os.path.join(S, f) for f in sorted(os.listdir(S)) if f.endswith(".py") and f != "vrlib.py"] + [ST]
        self.assertEqual(len(scripts), 10)
        for s in scripts:
            rc, out, _ = run(s, "--help")
            self.assertEqual(rc, 0, s)
            self.assertIn("Usage:", out, s)

    def test_template_equals_defaults(self):
        with open(os.path.join(ROOT, "templates", "replicate-config.example.json"), encoding="utf-8") as f:
            t = json.load(f)
        self.assertIn("EXAMPLE", t["_note"])
        self.assertEqual({k: v for k, v in t.items() if not k.startswith("_")}, vrlib.DEFAULTS)
        self.assertEqual(vrlib.load_config(os.path.join(ROOT, "templates", "replicate-config.example.json")), vrlib.DEFAULTS)

    def test_cuts_found(self):
        rc, out, _ = run("detect_shots.py", self.ref, "--truth", self.p("cuts.txt"), "--require", "1.0", "--json", self.p("shots.json"))
        self.assertEqual(rc, 0, out)
        with open(self.p("shots.json"), encoding="utf-8") as f:
            cuts = json.load(f)["cuts"]
        self.assertEqual(len(cuts), 2)
        for got, want in zip(cuts, (2.0, 3.5)):
            self.assertAlmostEqual(got, want, delta=0.1)

    def test_measure_outputs(self):
        for n in ("measurement.json", "measurement.md", "plan.json", "frames.json"):
            self.assertTrue(os.path.isfile(os.path.join(self.work, n)), n)
        self.assertTrue(os.listdir(os.path.join(self.work, "sheets")))
        with open(os.path.join(self.work, "measurement.json"), encoding="utf-8") as f:
            m = json.load(f)
        self.assertEqual((m["source"]["width"], m["source"]["height"]), (360, 640))
        self.assertEqual(m["pacing"]["shots"], 3)
        self.assertEqual(m["colour"]["theme"], "dark")
        self.assertGreater(m["audio"]["onsets_per_min"], 60)
        with open(os.path.join(self.work, "plan.json"), encoding="utf-8") as f:
            self.assertEqual([s["frames"] for s in json.load(f)["shots"]], [60, 45, 75])

    def test_zoom_frames(self):
        rc, _, err = run("sample_frames.py", self.ref, "--out", self.p("zoom"), "--range", "1.8,2.2", "--fps", "10", "--full")
        self.assertEqual(rc, 0, err)

    def test_route(self):
        plan = self.p("plan_route.json")
        with open(os.path.join(self.work, "plan.json"), encoding="utf-8") as f:
            data = json.load(f)
        vrlib.write_json(plan, data)
        rc, out, _ = run("route.py", plan)
        self.assertEqual(rc, 1, out)
        for s, t in zip(data["shots"], ("2d-motion", "still-slideshow", "generated-footage")):
            s["type"] = t
        vrlib.write_json(plan, data)
        rc, out, _ = run("route.py", plan, "--write")
        self.assertEqual(rc, 0, out)
        with open(plan, encoding="utf-8") as f:
            shots = json.load(f)["shots"]
        self.assertEqual([s["engine"] for s in shots], ["remotion", "ffmpeg", "manual"])
        self.assertTrue(shots[2].get("noise"))
        data["shots"][0]["type"] = "no-such-type"
        vrlib.write_json(plan, data)
        self.assertEqual(run("route.py", plan)[0], 1)

    def test_diff_close_passes(self):
        rc, out, _ = run("frame_diff.py", self.ref, self.p("rebuild_close.mp4"), "--shots", os.path.join(self.work, "plan.json"))
        self.assertEqual(rc, 0, out)
        self.assertIn("PASS", out)

    def test_diff_off_fails_then_stops(self):
        log, sheet = self.p("log.json"), self.p("worst.png")
        for i in range(3):
            rc, out, _ = run("frame_diff.py", self.ref, self.p("rebuild_off.mp4"), "--shots", os.path.join(self.work, "plan.json"),
                             "--log", log, "--sheet", sheet)
            self.assertEqual(rc, 1, out)
            self.assertIn("shot 2", out)
            self.assertNotIn("shot 1", out.split("FAIL:")[-1])
        self.assertIn("STOP", out)
        self.assertTrue(os.path.getsize(sheet) > 0)

    def test_diff_gates(self):
        rc, out, _ = run("frame_diff.py", self.ref, self.p("style", "lookB.mp4"))
        self.assertEqual(rc, 1, out)
        rc, out, _ = run("frame_diff.py", self.ref, self.ref)
        self.assertEqual(rc, 0, out)
        self.assertEqual(run("frame_diff.py", self.ref, self.p("missing.mp4"))[0], 2)
        rc, out, _ = run("frame_diff.py", self.ref, self.p("rebuild_off.mp4"), "--shots", os.path.join(self.work, "plan.json"),
                         "--noise", "2", "--noise-min", "0.1")
        self.assertEqual(rc, 1, out)  # noise relaxes SSIM, the colour gate still fails
        self.assertIn("shot 2 colour", out)
        rc, out, _ = run("frame_diff.py", self.ref, self.p("rebuild_off.mp4"), "--shots", os.path.join(self.work, "plan.json"),
                         "--noise", "2", "--noise-min", "0.1", "--allow", "colour")
        self.assertEqual(rc, 0, out)

    def test_compare(self):
        m = os.path.join(self.work, "measurement.json")
        rc, out, _ = run("compare.py", m, self.p("rebuild_close.mp4"))
        self.assertEqual(rc, 0, out)
        rc, out, _ = run("compare.py", m, self.p("style", "lookB.mp4"))
        self.assertEqual(rc, 1, out)

    def test_style_tokens(self):
        tok = self.p("tokens.json")
        rc, out, err = run(ST, "build", self.style["lookA_1"], self.style["lookA_2"], self.style["lookA_3"], "--out", tok)
        self.assertEqual(rc, 0, err)
        rc, out, _ = run(ST, "check", tok, self.style["lookA_holdout"])
        self.assertEqual(rc, 0, out)
        rc, out, _ = run(ST, "check", tok, self.style["lookB"])
        self.assertEqual(rc, 1, out)
        with open(tok, encoding="utf-8") as f:
            t = json.load(f)
        t["by_eye"]["typography"] = "kept"
        vrlib.write_json(tok, t)
        run(ST, "build", self.style["lookA_1"], self.style["lookA_2"], self.style["lookA_3"], "--out", tok)
        with open(tok, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["by_eye"]["typography"], "kept")

    def test_example_tokens_shape(self):
        with open(os.path.join(ROOT, "templates", "style-tokens.example.json"), encoding="utf-8") as f:
            t = json.load(f)
        self.assertIn("EXAMPLE", t["_note"])
        for k in ("ranges", "palettes", "by_eye", "do_not_copy", "palette_max_distance"):
            self.assertIn(k, t)
        rc, out, _ = run(ST, "check", os.path.join(ROOT, "templates", "style-tokens.example.json"), self.style["lookA_holdout"])
        self.assertEqual(rc, 0, out)


if __name__ == "__main__":
    if not (os.environ.get("VR_FFMPEG") or __import__("shutil").which("ffmpeg")):
        print("ffmpeg not found: install it or set VR_FFMPEG and VR_FFPROBE", file=sys.stderr)
        sys.exit(2)
    unittest.main(verbosity=1)
