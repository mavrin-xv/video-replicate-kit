#!/usr/bin/env python3
"""Find the cuts in a video and list its shots.

Usage:
  python3 detect_shots.py SRC.mp4 [--json shots.json] [--config FILE]
  python3 detect_shots.py SRC.mp4 --truth cuts.txt [--require 0.9]

A frame is a cut when its scene score is at least `hard`, or when it is a clear local
peak: at least `soft_floor`, the highest score within `window_s` on each side, and at
least `peak_ratio` times the median of those neighbours (the median is floored at
`median_floor`). Cuts closer than `min_shot_s` to the start, the end or the previous
cut are dropped. The second rule finds jump cuts and punch-ins that one threshold misses.

--truth takes a text file with one hand-marked cut time in seconds per line and prints
precision and recall (a cut counts as found within 0.1 s). With --require N the script
exits 1 when either number is below N. Use it to tune the thresholds on your own videos.

Exit 0 ok, 1 below --require, 2 usage or tool error.
"""
import argparse
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vrlib  # noqa: E402


def find_cuts(scores, fps, duration, c):
    """scores: [(t, score)]. Returns the kept cut times."""
    win = max(4, int(round(fps * c["window_s"])))
    vals = [s for _, s in scores]
    cand = []
    for i, (t, s) in enumerate(scores):
        if s >= c["hard"]:
            cand.append((t, s))
            continue
        if s < c["soft_floor"]:
            continue
        lo, hi = max(0, i - win), min(len(vals), i + win + 1)
        neigh = vals[lo:i] + vals[i + 1:hi]
        if not neigh or s < max(neigh):
            continue
        if s >= c["peak_ratio"] * max(vrlib.median(neigh), c["median_floor"]):
            cand.append((t, s))
    cuts = []
    for t, s in cand:
        if t < c["min_shot_s"] or t > duration - c["min_shot_s"]:
            continue
        if cuts and t - cuts[-1] < c["min_shot_s"]:
            continue
        cuts.append(t)
    return cuts


def build_shots(cuts, scores, duration):
    bounds = [0.0] + list(cuts) + [duration]
    shots = []
    for i in range(len(bounds) - 1):
        a, b = bounds[i], bounds[i + 1]
        inside = [s for t, s in scores if a < t < b - 1e-6 and t not in cuts]
        motion = sum(inside) / len(inside) if inside else 0.0
        shots.append({
            "i": i + 1,
            "start": round(a, 3),
            "end": round(b, 3),
            "duration": round(b - a, 3),
            "motion": round(motion, 4),
        })
    return shots


def detect(src, cfg):
    info = vrlib.probe(src)
    scores = vrlib.scene_scores(src, cfg["cuts"]["proxy_width"])
    if not scores:
        vrlib.die("ffmpeg returned no scene scores for %s" % src)
    cuts = find_cuts(scores, info["fps"], info["duration"], cfg["cuts"])
    return info, [round(t, 3) for t in cuts], build_shots(cuts, scores, info["duration"])


def score_truth(cuts, truth, tol=0.1):
    left = list(cuts)
    hit = 0
    for t in truth:
        m = [c for c in left if abs(c - t) <= tol]
        if m:
            hit += 1
            left.remove(min(m, key=lambda c: abs(c - t)))
    precision = hit / len(cuts) if cuts else (1.0 if not truth else 0.0)
    recall = hit / len(truth) if truth else 1.0
    return precision, recall, hit


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", help="video file")
    ap.add_argument("--json", metavar="FILE", help="write the shot list here")
    ap.add_argument("--config", metavar="FILE", help="JSON config (see templates/replicate-config.example.json)")
    ap.add_argument("--hard", type=float, help="hard-cut score, default 0.3")
    ap.add_argument("--soft-floor", type=float, dest="soft_floor", help="lowest score a jump cut may have, default 0.04")
    ap.add_argument("--peak-ratio", type=float, dest="peak_ratio", help="jump cut = this many times the neighbour median, default 5")
    ap.add_argument("--min-shot", type=float, dest="min_shot_s", help="shortest shot in seconds, default 0.25")
    ap.add_argument("--truth", metavar="FILE", help="hand-marked cut times, one per line, to score the detector")
    ap.add_argument("--require", type=float, help="with --truth: exit 1 if precision or recall is below this")
    a = ap.parse_args()

    cfg = vrlib.load_config(a.config)
    vrlib.override(cfg, "cuts", hard=a.hard, soft_floor=a.soft_floor, peak_ratio=a.peak_ratio, min_shot_s=a.min_shot_s)
    info, cuts, shots = detect(a.src, cfg)

    print("%s  %dx%d  %.3f fps  %.2f s" % (info["file"], info["width"], info["height"], info["fps"], info["duration"]))
    print("%d cuts, %d shots" % (len(cuts), len(shots)))
    for s in shots:
        print("  shot %2d  %7.2f - %7.2f  %6.2f s  motion %.4f" % (s["i"], s["start"], s["end"], s["duration"], s["motion"]))
    if a.json:
        vrlib.write_json(a.json, {"source": info, "cuts": cuts, "shots": shots, "thresholds": cfg["cuts"]})
        print("wrote " + a.json)

    if a.truth:
        try:
            with open(a.truth, encoding="utf-8") as f:
                truth = [float(x.split("#")[0]) for x in f if x.split("#")[0].strip()]
        except (OSError, ValueError) as e:
            vrlib.die("cannot read --truth %s: %s" % (a.truth, e))
        p, r, hit = score_truth(cuts, truth)
        print("truth: %d marked, %d found, precision %.2f, recall %.2f" % (len(truth), hit, p, r))
        if a.require is not None and (p < a.require or r < a.require):
            print("FAIL: below --require %.2f" % a.require)
            sys.exit(1)


if __name__ == "__main__":
    main()
