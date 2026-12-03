#!/usr/bin/env python3
"""Turn several measured reference videos into style tokens, and test a video against them.

Usage:
  python3 style_tokens.py build A/measurement.json B/measurement.json C/measurement.json --out style-tokens.json
  python3 style_tokens.py check style-tokens.json NEW/measurement.json [--allow rows]

build  reads the measurement.json files that the video-replicate skill's measure.py wrote
       for videos of ONE look, and writes ranges for what a script can measure: cuts per
       minute, shot length, brightness, saturation, contrast, loudness, silence, beats,
       cuts on a beat, plus each reference's palette. A range runs from the lowest to the
       highest reference value, widened on both sides by `style.range_pad` of that spread
       and never by less than the "match" band of the config section `compare`. The by-eye
       block (type, captions, transitions, motion, image treatment, do-not-copy list) is
       written empty for the agent to fill from the contact sheets. An existing by-eye
       block in the output file is kept.

check  says whether another measured video sits inside the ranges and within palette
       distance of at least one reference palette. Run it on a held-out video of the
       same look (must pass) and on a video of another look (must fail) before you
       trust the tokens, then on every new video you make in that style.

Fewer than 3 references gives ranges too narrow to mean much: the script warns.

Exit 0 ok or check passed, 1 check failed, 2 usage error.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SIBLING = os.path.normpath(os.path.join(HERE, "..", "..", "video-replicate", "scripts"))
if not os.path.isfile(os.path.join(SIBLING, "vrlib.py")):
    print("error: this script needs the video-replicate skill next to style-copy (looked in %s)" % SIBLING, file=sys.stderr)
    sys.exit(2)
sys.path.insert(0, SIBLING)
import vrlib  # noqa: E402
import palette  # noqa: E402

RANGES = [
    # name, section, key, band used for the minimum pad
    ("cuts_per_min", "pacing", "cuts_per_min", "relative"),
    ("median_shot_s", "pacing", "median_shot_s", "relative"),
    ("avg_shot_s", "pacing", "avg_shot_s", "relative"),
    ("brightness", "colour", "brightness", "share"),
    ("saturation", "colour", "saturation", "share"),
    ("contrast", "colour", "contrast", "share"),
    ("lufs", "audio", "lufs", "loudness_db"),
    ("silence_share", "audio", "silence_share", "share"),
    ("onsets_per_min", "audio", "onsets_per_min", "relative"),
    ("cuts_on_beat", "audio", "cuts_on_beat", "share"),
]
BY_EYE = ["typography", "captions", "text_position", "transitions", "motion", "layout", "image_treatment", "voice_and_music"]


def load(path):
    m = vrlib.read_json(path)
    if not isinstance(m, dict) or "pacing" not in m or "colour" not in m:
        vrlib.die("%s is not a measurement.json (run the video-replicate skill's measure.py first)" % path)
    return m


def build(paths, cfg, old=None):
    ms = [load(p) for p in paths]
    pad, bands = cfg["style"]["range_pad"], cfg["compare"]
    ranges = {}
    for name, sec, key, band in RANGES:
        vals = [(m.get(sec) or {}).get(key) for m in ms]
        vals = [v for v in vals if v is not None]
        if len(vals) < len(ms):
            continue  # not measured in every reference (for example a silent one): no token
        lo, hi = min(vals), max(vals)
        mean = sum(vals) / len(vals)
        floor = bands[band][0] * (abs(mean) if band == "relative" else 1.0)
        margin = max(pad * (hi - lo), floor)
        ranges[name] = {"min": round(lo - margin, 3), "max": round(hi + margin, 3), "seen": [lo, hi]}
    pals = [m["colour"]["colors"] for m in ms]
    spread = max([palette.distance(a, b) for i, a in enumerate(pals) for b in pals[i + 1:]] or [0.0])
    themes = sorted(set(m["colour"].get("theme") for m in ms))
    canvases = sorted(set("%dx%d" % (m["source"]["width"], m["source"]["height"]) for m in ms))
    keep = (old or {}).get("by_eye") or {}
    return {
        "_note": "Style tokens measured from reference videos. Ranges are evidence about a look, not a licence to reuse its footage, audio, logos, faces or script.",
        "references": [m["source"]["file"] for m in ms],
        "canvas": canvases,
        "theme": themes,
        "ranges": ranges,
        "palettes": [[{"hex": c["hex"], "rgb": c["rgb"], "share": c["share"]} for c in p] for p in pals],
        "palette_max_distance": round(max(spread * (1 + pad), bands["palette_distance"][0]), 1),
        "by_eye": {k: keep.get(k, "") for k in BY_EYE},
        "do_not_copy": (old or {}).get("do_not_copy") or ["footage", "audio and music", "logos and brand marks", "faces and voices", "script and on-screen wording"],
    }


def check(tokens, m, allow=()):
    rows = []
    for name, sec, key, _ in RANGES:
        rng = tokens.get("ranges", {}).get(name)
        if not rng:
            continue
        v = (m.get(sec) or {}).get(key)
        ok = v is not None and rng["min"] <= v <= rng["max"]
        rows.append({"row": name, "value": v, "range": [rng["min"], rng["max"]], "ok": ok, "waived": name in allow})
    pals = tokens.get("palettes") or []
    if pals:
        d = min(palette.distance(p, m["colour"]["colors"]) for p in pals)
        lim = tokens.get("palette_max_distance", 25)
        rows.append({"row": "palette", "value": d, "range": [0, lim], "ok": d <= lim, "waived": "palette" in allow})
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    b = sub.add_parser("build", help="measurement.json files -> style-tokens.json")
    b.add_argument("measurements", nargs="+", help="measurement.json files of one look")
    b.add_argument("--out", required=True, metavar="FILE", help="where to write the tokens")
    b.add_argument("--config", metavar="FILE", help="JSON config (sections style and compare are used)")
    c = sub.add_parser("check", help="test a measured video against the tokens")
    c.add_argument("tokens", help="style-tokens.json")
    c.add_argument("measurement", help="measurement.json of the video to test")
    c.add_argument("--allow", metavar="ROWS", help="rows to waive, comma separated")
    a = ap.parse_args()
    if not a.cmd:
        ap.print_help()
        sys.exit(2)

    if a.cmd == "build":
        cfg = vrlib.load_config(a.config)
        if len(a.measurements) < 3:
            print("warning: %d reference(s). Use at least 3 videos of the same look, or the ranges describe one video, not a style." % len(a.measurements), file=sys.stderr)
        old = vrlib.read_json(a.out) if os.path.isfile(a.out) else None
        tokens = build(a.measurements, cfg, old if isinstance(old, dict) else None)
        vrlib.write_json(a.out, tokens)
        for name, r in tokens["ranges"].items():
            print("  %-16s %10s .. %-10s (seen %s .. %s)" % (name, r["min"], r["max"], r["seen"][0], r["seen"][1]))
        print("  %-16s within %s of a reference palette" % ("palette", tokens["palette_max_distance"]))
        print("wrote %s. Fill the by_eye block from the contact sheets, then run `check` on a held-out video." % a.out)
        return

    tokens = vrlib.read_json(a.tokens)
    if not isinstance(tokens, dict) or "ranges" not in tokens:
        vrlib.die("%s is not a style-tokens.json" % a.tokens)
    allow = set(x.strip() for x in (a.allow or "").split(",") if x.strip())
    rows = check(tokens, load(a.measurement), allow)
    for r in rows:
        print("  %-16s %10s  in %s .. %s  %s%s" % (r["row"], r["value"], r["range"][0], r["range"][1],
                                                 "ok" if r["ok"] else "OUT", " (waived)" if r["waived"] else ""))
    out = [r["row"] for r in rows if not r["ok"] and not r["waived"]]
    print("PASS: inside the style ranges" if not out else "FAIL: outside on " + ", ".join(out))
    sys.exit(1 if out else 0)


if __name__ == "__main__":
    main()
