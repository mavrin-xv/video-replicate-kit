#!/usr/bin/env python3
"""Measure the audio of a video: level, silence, onsets (beats) and how many cuts land on one.

Usage:
  python3 audio_beats.py SRC.mp4 [--shots shots.json] [--json audio.json] [--config FILE]

Decodes mono 8 kHz audio through ffmpeg and builds a 20 ms loudness envelope. An onset
is a window at least `onset_ratio` times louder than the mean of the 10 windows before
it, above `onset_floor_db`, and at least `onset_min_gap_s` after the previous onset.
Silence share is the part of the windows under `silence_db`. With --shots it reports the
share of cuts within `beat_tolerance_s` of an onset.

Integrated loudness (LUFS) and true peak come from ffmpeg's loudnorm analysis when it
is available; mean RMS and peak in dBFS are always computed here.

A file with no audio stream is not an error: the result says has_audio false.

Exit 0 ok, 2 usage or tool error.
"""
import argparse
import array
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vrlib  # noqa: E402

RATE = 8000
HOP = 160  # 20 ms


def db(x):
    return 20.0 * math.log10(x) if x > 0 else -120.0


def loudnorm(src):
    rc, _, err = vrlib.ffmpeg(["-i", src, "-vn", "-sn", "-af", "loudnorm=print_format=json", "-f", "null", "-"])
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", err)
    if rc or not m:
        return None, None, None
    try:
        d = json.loads(m.group(0))
        vals = [float(d[k]) for k in ("input_i", "input_tp", "input_lra")]
    except (ValueError, KeyError):
        return None, None, None
    return tuple(None if math.isinf(v) or math.isnan(v) else round(v, 1) for v in vals)


def analyse(src, cfg, cuts=None, has_audio=None):
    a = cfg["audio"]
    src = vrlib.need_file(src)
    if has_audio is None:
        has_audio = vrlib.probe(src)["has_audio"]
    if not has_audio:
        return {"has_audio": False}
    rc, out, err = vrlib.ffmpeg(["-i", src, "-vn", "-sn", "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"], binary=True)
    if rc:
        vrlib.die("ffmpeg audio decode failed: %s" % err.strip()[-300:])
    pcm = array.array("h")
    pcm.frombytes(out[: len(out) - (len(out) % 2)])
    if sys.byteorder == "big":
        pcm.byteswap()
    if not len(pcm):
        return {"has_audio": False}
    env, peak, total = [], 0, 0.0
    for i in range(0, len(pcm) - HOP + 1, HOP):
        win = pcm[i:i + HOP]
        sq = sum(x * x for x in win)
        total += sq
        mx = max(max(win), -min(win))
        if mx > peak:
            peak = mx
        env.append(math.sqrt(sq / HOP) / 32768.0)
    if not env:
        return {"has_audio": False}
    floor = 10 ** (a["onset_floor_db"] / 20.0)
    sil = 10 ** (a["silence_db"] / 20.0)
    hop_s = HOP / float(RATE)
    onsets, last = [], -9.0
    for i in range(1, len(env)):
        prev = env[max(0, i - 10):i]
        base = sum(prev) / len(prev)
        t = i * hop_s
        if env[i] >= floor and env[i] >= a["onset_ratio"] * max(base, floor / 4.0) and t - last >= a["onset_min_gap_s"]:
            onsets.append(round(t, 3))
            last = t
    dur = len(env) * hop_s
    gaps = [b - c for b, c in zip(onsets[1:], onsets[:-1])]
    lufs, tp, lra = loudnorm(src)
    res = {
        "has_audio": True,
        "rms_dbfs": round(db(math.sqrt(total / (len(env) * HOP)) / 32768.0), 1),
        "peak_dbfs": round(db(peak / 32768.0), 1),
        "lufs": lufs,
        "true_peak_db": tp,
        "loudness_range": lra,
        "silence_share": round(sum(1 for e in env if e < sil) / len(env), 3),
        "onsets": onsets,
        "onsets_per_min": round(len(onsets) / dur * 60.0, 1) if dur else 0.0,
        "median_onset_gap_s": round(vrlib.median(gaps), 3) if gaps else None,
        "first_sound_s": next((round(i * hop_s, 2) for i, e in enumerate(env) if e >= sil), None),
    }
    if cuts is not None:
        tol = a["beat_tolerance_s"]
        on = sum(1 for c in cuts if any(abs(c - o) <= tol for o in onsets))
        res["cuts_on_beat"] = round(on / len(cuts), 3) if cuts else None
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src", help="video or audio file")
    ap.add_argument("--shots", metavar="FILE", help="shots.json from detect_shots.py, to count cuts on a beat")
    ap.add_argument("--onset-ratio", type=float, dest="onset_ratio", help="onset = this many times the recent mean level, default 2.0")
    ap.add_argument("--silence-db", type=float, dest="silence_db", help="windows under this level count as silence, default -45")
    ap.add_argument("--json", metavar="FILE", help="write the result here")
    ap.add_argument("--config", metavar="FILE", help="JSON config")
    a = ap.parse_args()

    cfg = vrlib.load_config(a.config)
    vrlib.override(cfg, "audio", onset_ratio=a.onset_ratio, silence_db=a.silence_db)
    cuts = vrlib.read_json(a.shots).get("cuts") if a.shots else None
    res = analyse(a.src, cfg, cuts)
    if not res["has_audio"]:
        print("no audio stream")
    else:
        print("rms %.1f dBFS  peak %.1f dBFS  lufs %s  silence %.0f%%" % (res["rms_dbfs"], res["peak_dbfs"], res["lufs"], res["silence_share"] * 100))
        print("%d onsets, %.1f per minute, median gap %s s" % (len(res["onsets"]), res["onsets_per_min"], res["median_onset_gap_s"]))
        if "cuts_on_beat" in res and res["cuts_on_beat"] is not None:
            print("cuts on a beat: %.0f%%" % (res["cuts_on_beat"] * 100))
    if a.json:
        vrlib.write_json(a.json, res)
        print("wrote " + a.json)


if __name__ == "__main__":
    main()
