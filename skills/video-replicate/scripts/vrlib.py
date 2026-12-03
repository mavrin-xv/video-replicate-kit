#!/usr/bin/env python3
"""Shared helpers for the video-replicate scripts: defaults, config loading, ffmpeg calls.

Not a command. Every script in this folder imports it.

Config precedence everywhere: command-line flag > --config FILE > built-in DEFAULTS.
The DEFAULTS below are a shipped example, not a standard. templates/replicate-config.example.json
holds the same values as a file you can copy and edit.

Tools: ffmpeg and ffprobe must be on PATH, or set VR_FFMPEG / VR_FFPROBE to their full paths.
"""
import copy
import json
import os
import re
import shutil
import subprocess
import sys

DEFAULTS = {
    "cuts": {
        "hard": 0.3,
        "soft_floor": 0.04,
        "window_s": 0.4,
        "peak_ratio": 5.0,
        "median_floor": 0.004,
        "min_shot_s": 0.25,
        "proxy_width": 256,
    },
    "sampling": {
        "min_fps": 0.5,
        "max_fps": 4.0,
        "frame_budget": 900,
        "width_vertical": 406,
        "width_horizontal": 640,
        "sheet_cols": 6,
        "sheet_rows": 4,
        "sheet_cell_width": 160,
    },
    "palette": {"colors": 6, "merge_distance": 48, "max_fps": 2.0},
    "audio": {
        "onset_ratio": 2.0,
        "onset_floor_db": -45.0,
        "onset_min_gap_s": 0.12,
        "silence_db": -45.0,
        "beat_tolerance_s": 0.08,
    },
    "diff": {
        "width": 320,
        "fps": 0,
        "pass_mean": 0.80,
        "pass_shot_min": 0.65,
        "noise_shot_min": 0.45,
        "shot_palette_max": 50,
        "duration_tolerance_s": 0.10,
        "worst_frames": 6,
        "max_passes": 3,
    },
    "compare": {
        "relative": [0.20, 0.40],
        "share": [0.08, 0.18],
        "count": [1, 2],
        "loudness_db": [1.5, 3.0],
        "palette_distance": [25, 50],
    },
    "routing": {
        "types": {
            "kinetic-type": {"engine": "hyperframes", "hint": "animated words and titles on a flat or simple background"},
            "ui-card": {"engine": "hyperframes", "hint": "app screens, cards, chat bubbles, browser frames"},
            "chart": {"engine": "hyperframes", "hint": "bars, lines, counters that grow"},
            "caption-reel": {"engine": "remotion", "hint": "word-timed captions over stills or clips, driven by a voice track"},
            "2d-motion": {"engine": "remotion", "hint": "shapes, icons and flat characters moving in 2D"},
            "3d-scene": {"engine": "blender", "hint": "a 3D room, diorama, cutaway or camera move through space"},
            "3d-product": {"engine": "blender", "hint": "one object turning, exploding or assembling in 3D"},
            "still-slideshow": {"engine": "ffmpeg", "hint": "full-screen stills with zoom, pan or crossfade"},
            "generated-footage": {"engine": "manual", "noise": True, "hint": "a clip made by an image or video model: regenerate it, score it as noise"},
            "live-action": {"engine": "manual", "hint": "real people or camera footage: re-shoot or license it"},
        },
        "engines": {
            "hyperframes": {"tool": "HyperFrames (HTML, CSS and JS rendered to video)", "check": "npx", "fallback": "remotion"},
            "remotion": {"tool": "Remotion (React rendered to video)", "check": "npx", "fallback": "hyperframes"},
            "blender": {"tool": "Blender, run headless with a Python scene script", "check": "blender", "fallback": "manual"},
            "ffmpeg": {"tool": "ffmpeg filters (zoompan, xfade, overlay)", "check": "ffmpeg", "fallback": "remotion"},
            "manual": {"tool": "outside this kit: the owner supplies or approves the clip", "check": "", "fallback": ""},
        },
    },
    "style": {"range_pad": 0.25},
}

# These two tables are replaced whole by a config file, not merged key by key:
# a user's routing must not inherit shot types they deleted.
REPLACE_WHOLE = {("routing", "types"), ("routing", "engines")}


def die(msg, code=2):
    print("error: " + msg, file=sys.stderr)
    sys.exit(code)


def _merge(base, over, path=()):
    for k, v in over.items():
        if k.startswith("_"):
            continue
        if isinstance(base.get(k), dict) and not isinstance(v, dict):
            die("config key %s must be a JSON object" % ".".join(path + (k,)))
        if isinstance(v, dict) and isinstance(base.get(k), dict) and path + (k,) not in REPLACE_WHOLE:
            _merge(base[k], v, path + (k,))
        else:
            base[k] = v
    return base


def load_config(path=None):
    """DEFAULTS, overlaid with the JSON file at `path` if given."""
    cfg = copy.deepcopy(DEFAULTS)
    if path:
        try:
            with open(path, encoding="utf-8") as f:
                user = json.load(f)
        except OSError as e:
            die("cannot read config %s: %s" % (path, e))
        except ValueError as e:
            die("config %s is not valid JSON: %s" % (path, e))
        if not isinstance(user, dict):
            die("config %s must be a JSON object" % path)
        _merge(cfg, user)
    return cfg


def override(cfg, section, **flags):
    """Apply command-line flags (None = not given) on top of the config."""
    for k, v in flags.items():
        if v is not None:
            cfg[section][k] = v
    return cfg


def tool(name):
    env = os.environ.get("VR_" + name.upper())
    path = env or shutil.which(name)
    if not path:
        die("%s not found. Install ffmpeg (it ships ffprobe) and put it on PATH, or set VR_%s." % (name, name.upper()))
    return path


def run(cmd, cwd=None, binary=False):
    """Run a tool, return (returncode, stdout, stderr). stderr is always text."""
    try:
        p = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError as e:
        die("cannot run %s: %s. Check that ffmpeg and ffprobe are installed, and that VR_FFMPEG and VR_FFPROBE, if set, point to the programs." % (cmd[0], e))
    err =p.stderr.decode("utf-8", "replace")
    out = p.stdout if binary else p.stdout.decode("utf-8", "replace")
    return p.returncode, out, err


def ffmpeg(args, cwd=None, binary=False):
    return run([tool("ffmpeg"), "-hide_banner", "-nostdin", "-nostats", "-y"] + args, cwd=cwd, binary=binary)


def need_file(path):
    if not os.path.isfile(path):
        die("no such file: %s" % path)
    return os.path.abspath(path)


def _rate(s):
    try:
        a, b = s.split("/")
        return float(a) / float(b) if float(b) else 0.0
    except (ValueError, AttributeError):
        return 0.0


def probe(src):
    """Size, fps, duration and audio presence of a video file."""
    src = need_file(src)
    rc, out, err = run([tool("ffprobe"), "-v", "error", "-print_format", "json", "-show_format", "-show_streams", src])
    if rc:
        die("ffprobe failed on %s: %s" % (src, err.strip()[-300:]))
    data = json.loads(out)
    v = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    if not v:
        die("no video stream in %s" % src)
    a = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    dur = float(data.get("format", {}).get("duration") or v.get("duration") or 0)
    if dur <= 0:
        die("cannot read the duration of %s" % src)
    fps = _rate(v.get("avg_frame_rate")) or _rate(v.get("r_frame_rate")) or 30.0
    w, h = int(v["width"]), int(v["height"])
    rot = str((v.get("tags") or {}).get("rotate", "0"))
    for sd in v.get("side_data_list") or []:
        if "rotation" in sd:
            rot = str(sd["rotation"])
    if rot.lstrip("-") in ("90", "270"):
        w, h = h, w
    return {
        "file": os.path.basename(src),
        "width": w,
        "height": h,
        "fps": round(fps, 3),
        "duration": round(dur, 3),
        "frames": int(round(dur * fps)),
        "orientation": "vertical" if h > w else ("square" if h == w else "horizontal"),
        "has_audio": bool(a),
    }


_SCENE = re.compile(r"pts_time:([0-9.]+)[^\n]*\n[^\n]*lavfi\.scene_score=([0-9.]+)")


def scene_scores(src, proxy_width=256):
    """[(time_s, score)] for every frame: ffmpeg's scene-change score on a small proxy."""
    vf = "scale=%d:-2,select='gte(scene,0)',metadata=print:key=lavfi.scene_score" % proxy_width
    rc, _, err = ffmpeg(["-i", need_file(src), "-an", "-sn", "-vf", vf, "-f", "null", "-"])
    if rc:
        die("ffmpeg scene scoring failed: %s" % err.strip()[-300:])
    return [(float(t), float(s)) for t, s in _SCENE.findall(err)]


def even(n):
    n = int(round(n))
    return max(2, n - (n % 2))


def read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except OSError as e:
        die("cannot read %s: %s" % (path, e))
    except ValueError as e:
        die("%s is not valid JSON: %s" % (path, e))


def write_json(path, obj):
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=2)
        f.write("\n")


def write_text(path, text):
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def median(xs):
    xs = sorted(xs)
    if not xs:
        return 0.0
    m = len(xs) // 2
    return xs[m] if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2.0
