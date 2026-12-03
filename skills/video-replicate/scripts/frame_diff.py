#!/usr/bin/env python3
"""Score a rebuilt video against its reference, frame by frame, and say pass or fail.

Usage:
  python3 frame_diff.py REF.mp4 OUT.mp4 [--shots FILE] [--sheet worst.png] [--log diff-log.json]
                        [--pass-mean 0.80] [--shot-min 0.65] [--noise 2,5] [--allow duration]
                        [--config FILE] [--json FILE]

Both videos are brought to the reference frame rate and a small common size, then ffmpeg
computes SSIM on luma for every frame pair (1.0 = identical). The script groups the
frames by the reference's shots and checks, in this order:

  canvas    same size, same fps, same aspect, duration within `duration_tolerance_s`
  mean      mean SSIM over all frames >= `pass_mean`
  shots     every shot's mean SSIM >= `pass_shot_min`
            (shots marked as noise, e.g. particles or generated footage, use `noise_shot_min`)
  colour    every shot's palette within `shot_palette_max` of the reference shot's palette
            (weighted RGB distance; SSIM alone is forgiving on flat graphics, this is not)

--shots takes shots.json, measurement.json or plan.json (plan.json carries the noise
marks). --noise marks shots by number on the command line. --allow waives canvas checks
you differ on deliberately: any of size, fps, aspect, duration, colour.
--sheet writes the worst frames side by side, reference left, rebuild right: read it and
fix only what it shows. --log appends this pass to a JSON file and counts passes; after
`max_passes` failed passes the script says to stop and hand the result to the owner.

Exit 0 pass, 1 fail, 2 usage or tool error.
"""
import argparse
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vrlib  # noqa: E402
import palette  # noqa: E402

LINE = re.compile(r"n:(\d+)\s+Y:([0-9.]+).*?All:([0-9.]+)")
CANVAS = ("size", "fps", "aspect", "duration")
WAIVABLE = CANVAS + ("colour",)


def chain(tag_in, tag_out, fps, w, h):
    return "[%s]fps=%.6f,scale=%d:%d:flags=bicubic,setsar=1,format=yuv420p[%s]" % (tag_in, fps, w, h, tag_out)


def ssim_frames(ref, out, fps, w, h):
    """[(time_s, ssim_luma)] for each compared frame pair."""
    graph = ";".join([chain("0:v", "a", fps, w, h), chain("1:v", "b", fps, w, h),
                      "[a][b]ssim=stats_file=ssim.log:shortest=1"])
    with tempfile.TemporaryDirectory(prefix="vrdiff_") as tmp:
        rc, _, err = vrlib.ffmpeg(["-i", ref, "-i", out, "-an", "-sn", "-lavfi", graph, "-f", "null", "-"], cwd=tmp)
        if rc:
            vrlib.die("ffmpeg ssim failed: %s" % err.strip()[-400:])
        try:
            with open(os.path.join(tmp, "ssim.log"), encoding="utf-8") as f:
                rows = LINE.findall(f.read())
        except OSError:
            rows = []
    if not rows:
        vrlib.die("ffmpeg wrote no SSIM rows: are both files videos with frames?")
    return [((int(n) - 1) / fps, float(y)) for n, y, _ in rows]


def worst_sheet(ref, out, fps, w, h, frames, k, path):
    picks = []
    for t, y in sorted(frames, key=lambda r: r[1]):
        if all(abs(t - p[0]) >= 0.4 for p in picks):
            picks.append((t, y))
        if len(picks) >= k:
            break
    picks.sort()
    if not picks:
        return []
    sel = "+".join("eq(n,%d)" % int(round(t * fps)) for t, _ in picks)
    graph = ";".join([chain("0:v", "a", fps, w, h), chain("1:v", "b", fps, w, h),
                      "[a][b]hstack=inputs=2:shortest=1,select='%s',tile=1x%d:padding=6:margin=6[o]" % (sel, len(picks))])
    path = os.path.abspath(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    rc, _, err = vrlib.ffmpeg(["-i", ref, "-i", out, "-an", "-sn", "-lavfi", graph, "-map", "[o]", "-frames:v", "1", "-update", "1", path])
    if rc:
        print("warning: could not write the worst-frame sheet: %s" % err.strip()[-200:], file=sys.stderr)
        return []
    return picks


def shot_palettes(src, shots, cfg, rate=4.0):
    """One palette (list of colours) per shot, None where no frame fell inside the shot."""
    accs = [palette.new_acc() for _ in shots]
    for k, raw in enumerate(palette.read_frames(src, rate)):
        t = (k + 0.5) / rate
        for acc, s in zip(accs, shots):
            if s["start"] <= t < s["end"]:
                palette.add_frame(acc, raw)
                break
    p = cfg["palette"]
    out = []
    for acc in accs:
        summ = palette.summarise(acc, int(p["colors"]), p["merge_distance"])
        out.append(summ["colors"] if summ else None)
    return out


def load_shots(path, duration):
    if not path:
        return [{"i": 1, "start": 0.0, "end": duration, "noise": False}]
    data = vrlib.read_json(path)
    shots = data.get("shots") if isinstance(data, dict) else None
    if not shots:
        vrlib.die("%s has no \"shots\" list" % path)
    return [{"i": s["i"], "start": float(s["start"]), "end": float(s["end"]), "noise": bool(s.get("noise"))} for s in shots]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ref", help="reference video")
    ap.add_argument("out", help="your render")
    ap.add_argument("--shots", metavar="FILE", help="shots.json, measurement.json or plan.json of the reference")
    ap.add_argument("--pass-mean", type=float, dest="pass_mean", help="mean SSIM needed, default 0.80")
    ap.add_argument("--shot-min", type=float, dest="pass_shot_min", help="lowest mean SSIM a shot may have, default 0.65")
    ap.add_argument("--noise-min", type=float, dest="noise_shot_min", help="the same for noise shots, default 0.45")
    ap.add_argument("--noise", metavar="N,N", help="shot numbers to score as noise")
    ap.add_argument("--allow", metavar="LIST", help="checks to waive: size,fps,aspect,duration,colour")
    ap.add_argument("--palette-max", type=float, dest="shot_palette_max", help="largest palette distance a shot may have, default 50")
    ap.add_argument("--width", type=int, help="compare at this width, default 320")
    ap.add_argument("--fps", type=float, help="compare at this frame rate, default the reference's")
    ap.add_argument("--sheet", metavar="PNG", help="write the worst frames side by side")
    ap.add_argument("--log", metavar="FILE", help="append this pass to a JSON log and count passes")
    ap.add_argument("--json", metavar="FILE", help="write this pass's full result here")
    ap.add_argument("--config", metavar="FILE", help="JSON config (see templates/replicate-config.example.json)")
    a = ap.parse_args()

    cfg = vrlib.load_config(a.config)
    vrlib.override(cfg, "diff", pass_mean=a.pass_mean, pass_shot_min=a.pass_shot_min, noise_shot_min=a.noise_shot_min,
                   width=a.width, fps=a.fps, shot_palette_max=a.shot_palette_max)
    d = cfg["diff"]
    allow = set(x.strip() for x in (a.allow or "").split(",") if x.strip())
    bad = allow - set(WAIVABLE)
    if bad:
        vrlib.die("--allow knows only: %s (got %s)" % (", ".join(WAIVABLE), ", ".join(sorted(bad))))
    try:
        noise = set(int(x) for x in (a.noise or "").split(",") if x.strip())
    except ValueError:
        vrlib.die("--noise wants shot numbers: 2,5")

    ref, out = vrlib.need_file(a.ref), vrlib.need_file(a.out)
    ri, oi = vrlib.probe(ref), vrlib.probe(out)
    fps = d["fps"] or ri["fps"]
    w = vrlib.even(d["width"])
    h = vrlib.even(w * ri["height"] / float(ri["width"]))

    ar_ref, ar_out = ri["width"] / float(ri["height"]), oi["width"] / float(oi["height"])
    canvas = [
        ("size", (ri["width"], ri["height"]) == (oi["width"], oi["height"]), "%dx%d vs %dx%d" % (ri["width"], ri["height"], oi["width"], oi["height"])),
        ("fps", abs(ri["fps"] - oi["fps"]) < 0.01, "%s vs %s" % (ri["fps"], oi["fps"])),
        ("aspect", abs(ar_ref - ar_out) / ar_ref < 0.01, "%.3f vs %.3f" % (ar_ref, ar_out)),
        ("duration", abs(ri["duration"] - oi["duration"]) <= d["duration_tolerance_s"], "%.3f s vs %.3f s" % (ri["duration"], oi["duration"])),
    ]

    frames = ssim_frames(ref, out, fps, w, h)
    mean = sum(y for _, y in frames) / len(frames)
    shots = load_shots(a.shots, ri["duration"])
    pal_ref, pal_out = shot_palettes(ref, shots, cfg), shot_palettes(out, shots, cfg)
    rows = []
    for k, s in enumerate(shots):
        ys = [y for t, y in frames if s["start"] - 1e-6 <= t < s["end"] - 1e-6]
        is_noise = s["noise"] or s["i"] in noise
        need = d["noise_shot_min"] if is_noise else d["pass_shot_min"]
        val = sum(ys) / len(ys) if ys else None
        dist = palette.distance(pal_ref[k], pal_out[k]) if pal_ref[k] and pal_out[k] else None
        colour_ok = "colour" in allow or (dist is not None and dist <= d["shot_palette_max"])
        rows.append({"i": s["i"], "start": s["start"], "end": s["end"], "frames": len(ys), "noise": is_noise,
                     "ssim": round(val, 4) if val is not None else None, "need": need,
                     "ok": val is not None and val >= need, "palette_distance": dist, "colour_ok": colour_ok})

    fails = [name for name, ok, _ in canvas if not ok and name not in allow]
    if mean < d["pass_mean"]:
        fails.append("mean")
    fails += ["shot %d" % r["i"] for r in rows if not r["ok"]]
    fails += ["shot %d colour" % r["i"] for r in rows if not r["colour_ok"]]
    verdict = "PASS" if not fails else "FAIL"

    print("reference %s  vs  %s" % (ri["file"], oi["file"]))
    for name, ok, detail in canvas:
        print("  %-8s %s  %s" % (name, "ok  " if ok else ("skip" if name in allow else "FAIL"), detail))
    print("  mean SSIM %.4f over %d frames (need %.2f)  %s" % (mean, len(frames), d["pass_mean"], "ok" if mean >= d["pass_mean"] else "FAIL"))
    for r in rows:
        print("  shot %2d  %6.2f - %6.2f  SSIM %s  need %.2f%s  %s   palette distance %s (max %s)  %s" % (
            r["i"], r["start"], r["end"], "%.4f" % r["ssim"] if r["ssim"] is not None else "no frames", r["need"],
            " (noise)" if r["noise"] else "", "ok" if r["ok"] else "FAIL",
            "n/a" if r["palette_distance"] is None else r["palette_distance"], d["shot_palette_max"],
            "ok" if r["colour_ok"] and "colour" not in allow else ("skip" if "colour" in allow else "FAIL")))

    picks = []
    if a.sheet:
        picks = worst_sheet(ref, out, fps, w, h, frames, int(d["worst_frames"]), a.sheet)
        if picks:
            print("worst frames, top to bottom in %s (reference left, rebuild right):" % a.sheet)
            for t, y in picks:
                print("  %.2f s  SSIM %.3f" % (t, y))

    result = {"reference": ri, "render": oi, "verdict": verdict, "fails": fails, "mean_ssim": round(mean, 4),
              "canvas": [{"check": n, "ok": ok, "detail": det, "waived": n in allow} for n, ok, det in canvas],
              "shots": rows, "worst": [{"t": round(t, 3), "ssim": round(y, 4)} for t, y in picks], "thresholds": d}
    if a.json:
        vrlib.write_json(a.json, result)

    stop = False
    if a.log:
        log = vrlib.read_json(a.log) if os.path.exists(a.log) else []
        if not isinstance(log, list):
            vrlib.die("%s is not a pass log (expected a JSON list)" % a.log)
        log.append({"pass": len(log) + 1, "render": oi["file"], "verdict": verdict, "mean_ssim": round(mean, 4),
                    "lowest_shot": min((r["ssim"] for r in rows if r["ssim"] is not None), default=None), "fails": fails})
        vrlib.write_json(a.log, log)
        trail = "  ".join("%d: %.3f" % (e["pass"], e["mean_ssim"]) for e in log)
        print("pass %d of %d  (mean SSIM by pass  %s)" % (len(log), int(d["max_passes"]), trail))
        stop = verdict == "FAIL" and len(log) >= int(d["max_passes"])

    print("%s%s" % (verdict, "" if not fails else ": " + ", ".join(fails)))
    if stop:
        print("STOP: pass cap reached. Report the scores and the worst-frame sheet to the owner; do not start another pass on your own.")
    sys.exit(0 if verdict == "PASS" else 1)


if __name__ == "__main__":
    main()
