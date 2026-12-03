#!/usr/bin/env python3
"""Compare the measured numbers of a rebuild with its reference: pacing, colour, audio.

Usage:
  python3 compare.py REF OURS [--allow rows] [--json FILE] [--config FILE]

REF and OURS are each a measurement.json (from measure.py) or a video file, which is
then measured on the spot. frame_diff.py asks "do the pictures match"; this asks "does
it have the same rhythm, tone and loudness", which also works when the content differs
on purpose (same style, new topic).

Each row gets a band from the config section `compare`, as [match, close] limits:

  relative          |ours - ref| / ref         duration, cuts per minute, shot lengths, onsets
  count             |ours - ref|               shots, cuts in the first 3 s
  share             |ours - ref|               brightness, saturation, contrast, silence, cuts on a beat
  loudness_db       |ours - ref| in dB         integrated loudness
  palette_distance  weighted RGB distance      palette

A value inside the first limit is `match`, inside the second `close`, beyond it `off`.
--allow waives rows you differ on deliberately, by name: --allow palette,lufs

Exit 0 no row is off, 1 at least one row is off, 2 usage or tool error.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vrlib  # noqa: E402
import detect_shots  # noqa: E402
import palette  # noqa: E402
import audio_beats  # noqa: E402
import measure  # noqa: E402

ROWS = [
    # name, section, key, band
    ("duration", "source", "duration", "relative"),
    ("shots", "pacing", "shots", "count"),
    ("cuts_per_min", "pacing", "cuts_per_min", "relative"),
    ("avg_shot_s", "pacing", "avg_shot_s", "relative"),
    ("median_shot_s", "pacing", "median_shot_s", "relative"),
    ("cuts_first_3s", "pacing", "cuts_first_3s", "count"),
    ("brightness", "colour", "brightness", "share"),
    ("saturation", "colour", "saturation", "share"),
    ("contrast", "colour", "contrast", "share"),
    ("palette", "colour", "colors", "palette_distance"),
    ("lufs", "audio", "lufs", "loudness_db"),
    ("silence_share", "audio", "silence_share", "share"),
    ("onsets_per_min", "audio", "onsets_per_min", "relative"),
    ("cuts_on_beat", "audio", "cuts_on_beat", "share"),
]


def load(path, cfg):
    """A measurement dict from a measurement.json or straight from a video."""
    if path.lower().endswith(".json"):
        m = vrlib.read_json(path)
        if not isinstance(m, dict) or "pacing" not in m:
            vrlib.die("%s is not a measurement.json (run measure.py first)" % path)
        return m
    info, cuts, shots = detect_shots.detect(path, cfg)
    pal = palette.extract(path, cfg, None, info["duration"])
    return {"source": info, "pacing": measure.pacing(shots, cuts, info["duration"]), "colour": pal,
            "audio": audio_beats.analyse(path, cfg, cuts, info["has_audio"])}


def delta(band, r, o):
    if band == "palette_distance":
        return palette.distance(r, o)
    if band == "relative":
        if r == 0:
            return 0.0 if o == 0 else 9.99
        return abs(o - r) / abs(r)
    return abs(o - r)


def compare(ref, ours, cfg, allow=()):
    rows = []
    for name, sec, key, band in ROWS:
        r, o = (ref.get(sec) or {}).get(key), (ours.get(sec) or {}).get(key)
        lim = cfg["compare"][band]
        if r is None and o is None:
            continue
        if r is None or o is None:
            rows.append({"row": name, "ref": r, "ours": o, "delta": None, "band": band, "verdict": "off", "waived": name in allow})
            continue
        d = delta(band, r, o)
        verdict = "match" if d <= lim[0] else ("close" if d <= lim[1] else "off")
        show = (lambda v: "%d colours" % len(v)) if band == "palette_distance" else (lambda v: v)
        rows.append({"row": name, "ref": show(r), "ours": show(o), "delta": round(d, 3), "band": band,
                     "limits": lim, "verdict": verdict, "waived": name in allow})
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ref", help="reference: measurement.json or a video")
    ap.add_argument("ours", help="rebuild: measurement.json or a video")
    ap.add_argument("--allow", metavar="ROWS", help="rows to waive, comma separated")
    ap.add_argument("--json", metavar="FILE", help="write the table here")
    ap.add_argument("--config", metavar="FILE", help="JSON config (see templates/replicate-config.example.json)")
    a = ap.parse_args()

    cfg = vrlib.load_config(a.config)
    allow = set(x.strip() for x in (a.allow or "").split(",") if x.strip())
    known = set(r[0] for r in ROWS)
    if allow - known:
        vrlib.die("--allow knows only: %s" % ", ".join(r[0] for r in ROWS))
    rows = compare(load(a.ref, cfg), load(a.ours, cfg), cfg, allow)

    print("%-16s %14s %14s %9s  %s" % ("row", "reference", "ours", "delta", "verdict"))
    for r in rows:
        print("%-16s %14s %14s %9s  %s%s" % (r["row"], r["ref"], r["ours"], "n/a" if r["delta"] is None else r["delta"],
                                            r["verdict"], " (waived)" if r["waived"] else ""))
    off = [r["row"] for r in rows if r["verdict"] == "off" and not r["waived"]]
    if a.json:
        vrlib.write_json(a.json, {"rows": rows, "off": off})
    print("PASS" if not off else "FAIL: off on " + ", ".join(off))
    sys.exit(1 if off else 0)


if __name__ == "__main__":
    main()
