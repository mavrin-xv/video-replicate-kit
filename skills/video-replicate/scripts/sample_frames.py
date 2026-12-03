#!/usr/bin/env python3
"""Sample frames from a video and tile them into contact sheets an agent can read.

Usage:
  python3 sample_frames.py SRC.mp4 --out DIR [--config FILE]
  python3 sample_frames.py SRC.mp4 --out DIR --range 3.0,4.5 --fps 8 --full

Default rate: max(min_fps, min(max_fps, frame_budget / duration)), so a 30 s clip is
sampled at 4 fps and a 30 minute video at 0.5 fps. Width: width_vertical for vertical
sources, width_horizontal otherwise. Frame k (from 1) sits at (k - 1) / rate seconds.

Writes DIR/frames/f_00001.jpg ..., DIR/sheets/sheet_01.png ... and DIR/frames.json
(rate, per-frame times, which sheet cell holds which time).

--range A,B samples only that stretch; with --fps and --full it is the zoom tool: dense,
full-size frames around a cut or a fast move. Range output goes to DIR/zoom_A_B/.
Samples are samples: zoom before you claim a small detail.

Exit 0 ok, 2 usage or tool error.
"""
import argparse
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vrlib  # noqa: E402


def pick_rate(duration, s):
    return max(s["min_fps"], min(s["max_fps"], s["frame_budget"] / max(duration, 0.001)))


def sample(src, out, cfg, rng=None, fps=None, full=False, sheets=True):
    info = vrlib.probe(src)
    s = cfg["sampling"]
    rate = fps or pick_rate(info["duration"], s)
    width = s["width_vertical"] if info["orientation"] == "vertical" else s["width_horizontal"]
    src = os.path.abspath(src)
    pre, start = [], 0.0
    if rng:
        start = rng[0]
        pre = ["-ss", "%.3f" % rng[0], "-t", "%.3f" % (rng[1] - rng[0])]
        out = os.path.join(out, "zoom_%s_%s" % (("%.2f" % rng[0]).replace(".", "p"), ("%.2f" % rng[1]).replace(".", "p")))
    fdir = os.path.join(out, "frames")
    os.makedirs(fdir, exist_ok=True)
    for old in glob.glob(os.path.join(fdir, "f_*.jpg")):
        os.remove(old)
    vf = "fps=%.6f" % rate + ("" if full else ",scale=%d:-2" % width)
    rc, _, err = vrlib.ffmpeg(pre + ["-i", src, "-an", "-sn", "-vf", vf, "-q:v", "4", "f_%05d.jpg"], cwd=fdir)
    if rc:
        vrlib.die("ffmpeg frame sampling failed: %s" % err.strip()[-300:])
    frames = sorted(os.path.basename(p) for p in glob.glob(os.path.join(fdir, "f_*.jpg")))
    index = {
        "source": info,
        "rate_fps": round(rate, 4),
        "width": info["width"] if full else width,
        "start": round(start, 3),
        "frames": [{"file": "frames/" + f, "t": round(start + k / rate, 3)} for k, f in enumerate(frames)],
        "sheets": [],
    }
    if sheets and frames:
        sdir = os.path.join(out, "sheets")
        os.makedirs(sdir, exist_ok=True)
        for old in glob.glob(os.path.join(sdir, "sheet_*.png")):
            os.remove(old)
        cols, rows = int(s["sheet_cols"]), int(s["sheet_rows"])
        vf = "fps=%.6f,scale=%d:-2,tile=%dx%d:padding=4:margin=4" % (rate, s["sheet_cell_width"], cols, rows)
        rc, _, err = vrlib.ffmpeg(pre + ["-i", src, "-an", "-sn", "-vf", vf, "sheet_%02d.png"], cwd=sdir)
        if rc:
            vrlib.die("ffmpeg contact sheet failed: %s" % err.strip()[-300:])
        per = cols * rows
        for n, f in enumerate(sorted(os.path.basename(p) for p in glob.glob(os.path.join(sdir, "sheet_*.png")))):
            first = n * per
            last = min(len(frames), first + per) - 1
            index["sheets"].append({
                "file": "sheets/" + f, "cols": cols, "rows": rows,
                "t_first": round(start + first / rate, 3), "t_last": round(start + max(last, first) / rate, 3),
                "t_step": round(1.0 / rate, 3),
            })
    vrlib.write_json(os.path.join(out, "frames.json"), index)
    return index, out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", help="video file")
    ap.add_argument("--out", required=True, metavar="DIR", help="output folder")
    ap.add_argument("--config", metavar="FILE", help="JSON config")
    ap.add_argument("--fps", type=float, help="sampling rate; default from the formula above")
    ap.add_argument("--range", metavar="A,B", help="only this stretch, in seconds")
    ap.add_argument("--full", action="store_true", help="keep the source size instead of scaling down")
    ap.add_argument("--no-sheets", action="store_true", help="frames only")
    a = ap.parse_args()

    rng = None
    if a.range:
        try:
            x, y = (float(v) for v in a.range.split(","))
        except ValueError:
            vrlib.die("--range wants two numbers: A,B")
        if y <= x:
            vrlib.die("--range end must be after its start")
        rng = (x, y)
    if a.fps is not None and a.fps <= 0:
        vrlib.die("--fps must be positive")
    cfg = vrlib.load_config(a.config)
    index, out = sample(a.src, a.out, cfg, rng=rng, fps=a.fps, full=a.full, sheets=not a.no_sheets)
    print("%d frames at %.3f fps, %d px wide, in %s" % (len(index["frames"]), index["rate_fps"], index["width"], os.path.join(out, "frames")))
    for sh in index["sheets"]:
        print("  %s  %dx%d cells, row by row, %.2f s to %.2f s, step %.3f s" % (sh["file"], sh["cols"], sh["rows"], sh["t_first"], sh["t_last"], sh["t_step"]))
    print("wrote " + os.path.join(out, "frames.json"))


if __name__ == "__main__":
    main()
