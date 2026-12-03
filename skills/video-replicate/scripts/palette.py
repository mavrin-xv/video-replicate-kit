#!/usr/bin/env python3
"""Extract the colour palette and tone of a video.

Usage:
  python3 palette.py SRC.mp4 [--colors 6] [--json palette.json] [--shots shots.json] [--config FILE]

Decodes small frames through ffmpeg, buckets every pixel to 4 bits per channel, merges
buckets whose mean colours are closer than `merge_distance` (RGB distance), and reports
the top colours with their share of the picture. Also reports brightness (mean luma,
0 to 1), saturation (mean HSV saturation), contrast (luma standard deviation) and a
theme word: dark under 0.4 brightness, light over 0.6, mid between.

With --shots (the file detect_shots.py writes) it adds the top three colours per shot.

Exit 0 ok, 2 usage or tool error.
"""
import argparse
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vrlib  # noqa: E402

SIDE = 48


def read_frames(src, rate):
    """Yield raw RGB bytes for each sampled SIDE x SIDE frame."""
    vf = "fps=%.6f,scale=%d:%d" % (rate, SIDE, SIDE)
    rc, out, err = vrlib.ffmpeg(["-i", vrlib.need_file(src), "-an", "-sn", "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], binary=True)
    if rc:
        vrlib.die("ffmpeg palette decode failed: %s" % err.strip()[-300:])
    n = SIDE * SIDE * 3
    for i in range(0, len(out) - n + 1, n):
        yield out[i:i + n]


def new_acc():
    return {"b": {}, "n": 0, "luma": 0.0, "luma2": 0.0, "sat": 0.0}


def add_frame(acc, raw):
    b = acc["b"]
    luma = luma2 = sat = 0.0
    for i in range(0, len(raw), 3):
        r, g, bl = raw[i], raw[i + 1], raw[i + 2]
        key = (r >> 4, g >> 4, bl >> 4)
        e = b.get(key)
        if e is None:
            b[key] = [1, r, g, bl]
        else:
            e[0] += 1
            e[1] += r
            e[2] += g
            e[3] += bl
        y = 0.2126 * r + 0.7152 * g + 0.0722 * bl
        luma += y
        luma2 += y * y
        mx = max(r, g, bl)
        if mx:
            sat += (mx - min(r, g, bl)) / mx
    px = len(raw) // 3
    acc["n"] += px
    acc["luma"] += luma
    acc["luma2"] += luma2
    acc["sat"] += sat


def summarise(acc, colors, merge_distance):
    n = acc["n"]
    if not n:
        return None
    items = sorted(acc["b"].values(), key=lambda e: -e[0])
    clusters = []  # [count, sum_r, sum_g, sum_b]
    for c, r, g, b in items:
        mr, mg, mb = r / c, g / c, b / c
        for k in clusters:
            kr, kg, kb = k[1] / k[0], k[2] / k[0], k[3] / k[0]
            if math.sqrt((mr - kr) ** 2 + (mg - kg) ** 2 + (mb - kb) ** 2) < merge_distance:
                k[0] += c
                k[1] += r
                k[2] += g
                k[3] += b
                break
        else:
            clusters.append([c, r, g, b])
    clusters.sort(key=lambda k: -k[0])
    pal = []
    for k in clusters[:colors]:
        rgb = [int(round(k[i] / k[0])) for i in (1, 2, 3)]
        pal.append({"hex": "#%02x%02x%02x" % tuple(rgb), "rgb": rgb, "share": round(k[0] / n, 3)})
    mean = acc["luma"] / n
    var = max(0.0, acc["luma2"] / n - mean * mean)
    bright = mean / 255.0
    return {
        "colors": pal,
        "brightness": round(bright, 3),
        "saturation": round(acc["sat"] / n, 3),
        "contrast": round(math.sqrt(var) / 255.0, 3),
        "theme": "dark" if bright < 0.4 else ("light" if bright > 0.6 else "mid"),
    }


def extract(src, cfg, shots=None, duration=None):
    p = cfg["palette"]
    if duration is None:
        duration = vrlib.probe(src)["duration"]
    s = cfg["sampling"]
    rate = min(p["max_fps"], max(s["min_fps"], min(s["max_fps"], s["frame_budget"] / max(duration, 0.001))))
    whole = new_acc()
    per = [new_acc() for _ in (shots or [])]
    count = 0
    for k, raw in enumerate(read_frames(src, rate)):
        count += 1
        add_frame(whole, raw)
        t = k / rate
        for i, sh in enumerate(shots or []):
            if sh["start"] <= t < sh["end"]:
                add_frame(per[i], raw)
                break
    res = summarise(whole, int(p["colors"]), p["merge_distance"])
    if res is None:
        vrlib.die("no frames decoded from %s" % src)
    res["frames_read"] = count
    if shots:
        res["shots"] = []
        for sh, acc in zip(shots, per):
            ssum = summarise(acc, 3, p["merge_distance"])
            res["shots"].append({"i": sh["i"], "colors": [c["hex"] for c in ssum["colors"]] if ssum else []})
    return res


def distance(pa, pb):
    """Share-weighted nearest-colour RGB distance between two palettes (0 = same)."""
    def one_way(x, y):
        tot = sum(c["share"] for c in x) or 1.0
        d = 0.0
        for c in x:
            d += c["share"] / tot * min(math.sqrt(sum((c["rgb"][i] - o["rgb"][i]) ** 2 for i in range(3))) for o in y)
        return d
    if not pa or not pb:
        return 441.7
    return round((one_way(pa, pb) + one_way(pb, pa)) / 2.0, 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", help="video file")
    ap.add_argument("--colors", type=int, help="how many colours to report, default 6")
    ap.add_argument("--merge-distance", type=float, dest="merge_distance", help="merge colours closer than this in RGB, default 48")
    ap.add_argument("--shots", metavar="FILE", help="shots.json from detect_shots.py, for per-shot colours")
    ap.add_argument("--json", metavar="FILE", help="write the result here")
    ap.add_argument("--config", metavar="FILE", help="JSON config")
    a = ap.parse_args()

    cfg = vrlib.load_config(a.config)
    vrlib.override(cfg, "palette", colors=a.colors, merge_distance=a.merge_distance)
    shots = vrlib.read_json(a.shots)["shots"] if a.shots else None
    res = extract(a.src, cfg, shots)
    print("theme %s  brightness %.3f  saturation %.3f  contrast %.3f  (%d frames)" % (res["theme"], res["brightness"], res["saturation"], res["contrast"], res["frames_read"]))
    for c in res["colors"]:
        print("  %s  %5.1f%%" % (c["hex"], c["share"] * 100))
    for sh in res.get("shots", []):
        print("  shot %2d  %s" % (sh["i"], " ".join(sh["colors"])))
    if a.json:
        vrlib.write_json(a.json, res)
        print("wrote " + a.json)


if __name__ == "__main__":
    main()
