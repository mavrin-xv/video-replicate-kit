#!/usr/bin/env python3
"""Generate small sample videos from ffmpeg sources, so every script can be tried with no media of your own.

Usage:
  python3 make_sample.py --out DIR

Nothing here is footage: every clip is flat colour, a moving box and beeps, drawn by
ffmpeg when you run the command. Writes into DIR:

  ref.mp4             the "reference": 360x640, 30 fps, 6 s, three shots, cuts at 2.0 s and 3.5 s
  cuts.txt            those two cut times, for detect_shots.py --truth
  rebuild_close.mp4   a near copy (colours and box a little off): frame_diff.py must pass it
  rebuild_off.mp4     shot 2 on the wrong background with the box in the wrong place: frame_diff.py must fail it on shot 2
  style/lookA_1.mp4 lookA_2.mp4 lookA_3.mp4   three clips of one look (dark, slow cuts, beeps)
  style/lookA_holdout.mp4                     a fourth clip of that look, kept out of the tokens
  style/lookB.mp4                             another look (light, fast cuts): the check must fail it

Exit 0 ok, 2 usage or tool error.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vrlib  # noqa: E402

W, H, FPS = 360, 640, 30


def shot(i, dur, bg, box, y, dx=0, card=False):
    """Filter chains for one shot; output label [v<i>]."""
    if card:
        return "testsrc2=s=%dx%d:r=%d:d=%.3f,format=yuv420p[v%d]" % (W, H, FPS, dur, i)
    return ("color=c=0x%s:s=%dx%d:r=%d:d=%.3f[bg%d];color=c=0x%s:s=90x90:r=%d:d=%.3f[bx%d];"
            "[bg%d][bx%d]overlay=x='%d+70*t':y=%d,format=yuv420p[v%d]") % (bg, W, H, FPS, dur, i, box, FPS, dur, i, i, i, 20 + dx, y, i)


def clip(path, shots, beep_every=0.5, freq=880, crf=20, codec="libx264"):
    """shots: [(dur, bg_hex, box_hex, box_y, dx, card)]."""
    total = sum(s[0] for s in shots)
    parts = [shot(i, *s) for i, s in enumerate(shots)]
    parts.append("".join("[v%d]" % i for i in range(len(shots))) + "concat=n=%d:v=1:a=0[v]" % len(shots))
    args = ["-filter_complex", ";".join(parts), "-map", "[v]"]
    if beep_every:
        parts[-1] += ";aevalsrc='0.4*sin(2*PI*%d*t)*lt(mod(t,%.3f),0.06)':s=44100:d=%.3f[a]" % (freq, beep_every, total)
        args = ["-filter_complex", ";".join(parts), "-map", "[v]", "-map", "[a]", "-c:a", "aac", "-b:a", "96k"]
    enc = ["-c:v", codec, "-pix_fmt", "yuv420p", "-r", str(FPS)]
    enc += ["-crf", str(crf), "-preset", "veryfast"] if codec == "libx264" else ["-q:v", str(max(2, crf // 6))]
    rc, _, err = vrlib.ffmpeg(args + enc + ["-t", "%.3f" % total, os.path.basename(path)], cwd=os.path.dirname(path))
    return rc, err


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", required=True, metavar="DIR", help="folder to write the samples into")
    a = ap.parse_args()

    out = os.path.abspath(a.out)
    style = os.path.join(out, "style")
    os.makedirs(style, exist_ok=True)

    navy, teal, wine = "14213d", "8ecae6", "5f0f40"
    orange, white, gold = "fca311", "ffffff", "ffb703"
    ref = [(2.0, navy, orange, 120, 0, False), (1.5, teal, white, 300, 0, False), (2.5, wine, gold, 460, 0, False)]
    close = [(2.0, "17253f", "f5a01a", 124, 4, False), (1.5, "8ac4e0", "f6f6f6", 304, 4, False), (2.5, "5c1240", "f8b20a", 464, 4, False)]
    off = [ref[0], (1.5, navy, white, 500, 150, False), ref[2]]

    def look_a(d1, d2, d3, shift):
        return [(d1, "14213d", "fca311", 120 + shift, 0, False), (d2, "1d3557", "e9c46a", 300 + shift, 0, False),
                (d3, "0b132b", "fca311", 460 - shift, 0, False)]

    brights = ["f1faee", "ffd6a5", "caffbf", "fdffb6", "ffc6ff", "bde0fe"]
    look_b = [(0.5, brights[i % 6], "ef233c", 80 + 40 * i, 0, False) for i in range(12)]

    jobs = [
        (os.path.join(out, "ref.mp4"), ref, dict()),
        (os.path.join(out, "rebuild_close.mp4"), close, dict(crf=30)),
        (os.path.join(out, "rebuild_off.mp4"), off, dict()),
        (os.path.join(style, "lookA_1.mp4"), look_a(2.0, 2.0, 2.0, 0), dict()),
        (os.path.join(style, "lookA_2.mp4"), look_a(1.5, 2.5, 2.0, 20), dict()),
        (os.path.join(style, "lookA_3.mp4"), look_a(2.5, 1.5, 2.0, 40), dict()),
        (os.path.join(style, "lookA_holdout.mp4"), look_a(2.0, 1.5, 2.5, 10), dict()),
        (os.path.join(style, "lookB.mp4"), look_b, dict(beep_every=0.25, freq=1320)),
    ]
    codec = "libx264"
    for path, shots, kw in jobs:
        rc, err = clip(path, shots, codec=codec, **kw)
        if rc and codec == "libx264":
            codec = "mpeg4"  # ffmpeg built without x264
            rc, err = clip(path, shots, codec=codec, **kw)
        if rc:
            vrlib.die("ffmpeg could not write %s: %s" % (path, err.strip()[-400:]))
        print("wrote " + path)
    vrlib.write_text(os.path.join(out, "cuts.txt"), "# hand-marked cuts of ref.mp4, seconds\n2.0\n3.5\n")
    print("wrote " + os.path.join(out, "cuts.txt"))


if __name__ == "__main__":
    main()
