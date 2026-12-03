# video-replicate-kit

**Two agent skills that rebuild a short reference video as an editable project and prove the match with numbers: measure the reference, pick an engine per shot, build, render, score the render against the reference frame by frame, and repeat until the thresholds pass or a pass cap stops the loop.**

Asked to "make this exact video", an agent looks at a few frames, builds something close, and reports it as done. Nobody measured the cuts, the shot lengths or the colours, so every review round is a new guess.

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%7C%20Codex%20%7C%20any%20SKILL.md%20agent-black)
![Python](https://img.shields.io/badge/scripts-Python%203.8%2B%2C%20stdlib%20only-green)
![Needs](https://img.shields.io/badge/needs-ffmpeg-orange)
![Network](https://img.shields.io/badge/network-none-lightgrey)

```bash
git clone https://github.com/mavrin-xv/video-replicate-kit && cd video-replicate-kit
./install.sh                 # or: ./install.sh --project
```

Other ways in: for Codex or another agent that reads `SKILL.md`, copy each folder under `skills/` into its skills directory (Codex CLI: `~/.codex/skills/`) and copy `templates/` into each copied skill folder, which is what `install.sh` does. Keep the two skill folders side by side: `style-copy` calls the scripts of `video-replicate`. An agent with no skills directory can read `skills/<name>/SKILL.md` straight from the clone. On Windows, run `install.sh` from Git Bash or WSL and type `py -3` where these docs say `python3`.

Then tell your agent: `rebuild this video so I can edit it` or `make a new video on this topic in the style of these three`

## For agents: start here

Needs Python 3.8+ and `ffmpeg` with `ffprobe` on PATH (or the variables `VR_FFMPEG` and `VR_FFPROBE`). No accounts, keys or network.

1. Install (above), and keep the clone: `docs/`, `examples/` and `tests/` are not copied into the skills folder. Paths inside a `SKILL.md` are relative to that skill's folder, so work in the owner's project folder and call scripts by their full path, for example `python3 ~/.claude/skills/video-replicate/scripts/measure.py ref.mp4 --out work`. If the skills were copied somewhere else (Codex: `~/.codex/skills/`, a project: `./.claude/skills/`, or no install: `skills/` in the clone), use that folder in place of `~/.claude/skills/`.
2. Prove it works: `python3 tests/test_kit.py` from the clone must end with `OK`. It draws its own sample clips with ffmpeg.
3. Read `skills/video-replicate/SKILL.md` for "rebuild this video". Read `skills/style-copy/SKILL.md` for "same style, new topic".
4. Ask the owner: where the reference file is, whether they own it or have the right to rebuild it, which engines they can run (`python3 ~/.claude/skills/video-replicate/scripts/route.py --types` prints the shipped table of shot types and engines; it does not test what is installed, so ask. With ffmpeg alone a rebuild still works: set `"engine": "ffmpeg"` on the shots in `plan.json` by hand), and for a style job three or more videos of one look plus one to hold out.
5. Fill the slots for their project, not the shipped example: copy `templates/replicate-config.example.json` to `replicate-config.json` in their project and pass it to every script with `--config`; build `style-tokens.json` from their references. The shipped thresholds, routing table and tokens are an example. [docs/build-your-own-canon.md](docs/build-your-own-canon.md) has a recipe with a held-out test for each slot.

---

## What it solves

| Pain | What the pack does |
|---|---|
| "Close enough" is decided by eye | `frame_diff.py` scores every frame pair with SSIM, checks each shot's palette, and exits 1 until the gates pass |
| The agent guesses where the cuts are | `detect_shots.py` finds hard cuts and jump cuts with two rules, and tests itself against hand-marked cuts with `--truth` |
| One frame off in shot 2 ruins shots 3 to 9 | The plan lists the exact frame count of every shot; the diff reports per shot, so the first bad shot is visible |
| Colours picked from memory | `palette.py` extracts the palette per video and per shot, with shares |
| Cuts that miss the beat | `audio_beats.py` finds onsets and reports the share of cuts that land on one |
| One tool for every kind of shot | `route.py` maps shot types to engines from a table you edit, and names a fallback when an engine is not installed |
| A fix loop that never ends | The diff log counts passes; after the cap the script prints STOP and the owner decides |
| "Same style, new topic" turns into a copy | `style_tokens.py` keeps measured ranges and a by-eye block, carries a do-not-copy list, and is tested on a held-out video before use |

## What's inside

| Skill | What it does | What to say |
|---|---|---|
| `video-replicate` | Measurement sheet, shot plan, engine routing, per-shot build rules, assembly, frame diff with a worst-frame sheet and a pass cap, pacing and tone comparison | "rebuild this video", "recreate this clip as an editable project", "replicate this reel" |
| `style-copy` | Style tokens from three or more references, a holdout test and an other-look test, a check for every new video | "same style, new topic", "make one like these", "take the look of these videos" |

| Script | Job |
|---|---|
| `measure.py` | one pass over the reference: writes `measurement.json`, `measurement.md`, `plan.json`, frames and contact sheets |
| `detect_shots.py` | cuts and shots; `--truth` gives precision and recall |
| `sample_frames.py` | sampled frames, contact sheets, a zoom mode for one moment |
| `palette.py` | palette, brightness, saturation, contrast, per video and per shot |
| `audio_beats.py` | loudness, silence, onsets, cuts on a beat |
| `route.py` | shot type to engine, with PATH checks |
| `frame_diff.py` | the gate: canvas, mean SSIM, per-shot SSIM, per-shot colour |
| `compare.py` | rhythm, tone and loudness rows: match, close, off |
| `style_tokens.py` | `build` and `check` for style tokens |
| `make_sample.py` | draws sample clips with ffmpeg so everything can be tried with no media |

Every script prints its rules with `--help`.

## Quick start

No media needed: the sample clips are flat colours, a moving square and clicks, drawn on your machine.

```bash
S=skills/video-replicate/scripts
python3 $S/make_sample.py --out /tmp/vr
python3 $S/measure.py /tmp/vr/ref.mp4 --out /tmp/vr/work
python3 $S/frame_diff.py /tmp/vr/ref.mp4 /tmp/vr/rebuild_off.mp4 --shots /tmp/vr/work/plan.json --sheet /tmp/vr/worst.png
```

```
reference ref.mp4  vs  rebuild_off.mp4
  size     ok    360x640 vs 360x640
  fps      ok    30.0 vs 30.0
  aspect   ok    0.562 vs 0.562
  duration ok    6.000 s vs 6.000 s
  mean SSIM 0.8667 over 180 frames (need 0.80)  ok
  shot  1    0.00 -   2.00  SSIM 1.0000  need 0.65  ok   palette distance 0.0 (max 50)  ok
  shot  2    2.00 -   3.50  SSIM 0.4669  need 0.65  FAIL   palette distance 156.4 (max 50)  FAIL
  shot  3    3.50 -   6.00  SSIM 1.0000  need 0.65  ok   palette distance 0.0 (max 50)  ok
FAIL: shot 2, shot 2 colour
```

Exit 1, and `/tmp/vr/worst.png` shows the worst frames side by side. The mean passed; the per-shot gates are what caught the wrong shot. The near copy passes:

```bash
python3 $S/frame_diff.py /tmp/vr/ref.mp4 /tmp/vr/rebuild_close.mp4 --shots /tmp/vr/work/plan.json
```

```
  mean SSIM 0.9824 over 180 frames (need 0.80)  ok
  ...
PASS
```

A full worked case on an invented tea shop is in [examples/harbor-tea/](examples/harbor-tea/).

## How it works

```
 reference.mp4
      |
   measure.py ----> measurement.md + contact sheets ----> agent fills "By eye"
      |                                                         |
   plan.json  <---- agent types every shot <--------------------+
      |
   route.py ------> engine per shot (ffmpeg | HyperFrames | Remotion | Blender | manual)
      |
   build each shot to exact size, fps, frames ----> assemble ----> out.mp4
      |
   frame_diff.py   exit 0 ----> compare.py ----> report
      |  exit 1
   read worst.png, fix only what it shows, render again   (cap: 3 failed passes, then STOP)
```

```
 3+ references of one look ----> measure.py each ----> style_tokens.py build ----> style-tokens.json
 held-out video of that look --> check must pass          video of another look --> check must fail
 new topic ----> build inside the ranges ----> measure.py ----> style_tokens.py check
```

The scripts measure and gate. The agent reads the sheets, describes what no script sees, and builds. The owner decides whenever the loop stops without a pass.

## Make it yours

The thresholds, the routing table and the example tokens are a shipped example, measured on test patterns. Your footage will want other numbers. Set the diff thresholds from rebuilds you accepted and rejected, tune the cut detector on cuts you marked by hand, replace the routing table with the engines you have, and build tokens from your own references. Each recipe ends with a test on held-out samples: [docs/build-your-own-canon.md](docs/build-your-own-canon.md).

## Configure

Copy `templates/replicate-config.example.json`, edit it, pass it with `--config`. A flag on the command line wins over the file; the file wins over the built-in defaults. Keys starting with `_` are ignored.

| Section | Keys | Used by |
|---|---|---|
| `cuts` | `hard`, `soft_floor`, `window_s`, `peak_ratio`, `median_floor`, `min_shot_s`, `proxy_width` | `detect_shots.py` |
| `sampling` | `min_fps`, `max_fps`, `frame_budget`, widths, sheet grid | `sample_frames.py` |
| `palette` | `colors`, `merge_distance`, `max_fps` | `palette.py` |
| `audio` | `onset_ratio`, `onset_floor_db`, `onset_min_gap_s`, `silence_db`, `beat_tolerance_s` | `audio_beats.py` |
| `diff` | `pass_mean` 0.80, `pass_shot_min` 0.65, `noise_shot_min` 0.45, `shot_palette_max` 50, `duration_tolerance_s` 0.10, `max_passes` 3, `width`, `fps`, `worst_frames` | `frame_diff.py` |
| `compare` | `[match, close]` limits for `relative`, `share`, `count`, `loudness_db`, `palette_distance` | `compare.py`, `style_tokens.py` |
| `routing` | `types` (shot type to engine, optional `noise`), `engines` (tool, PATH check, fallback) | `route.py` |
| `style` | `range_pad` 0.25 | `style_tokens.py` |

The two `routing` tables are replaced whole by your file, not merged, so a shot type you deleted stays deleted.

## Honest limits

- A passing score is not a promise that two videos look the same to a person. SSIM on luma is forgiving on flat graphics: in this kit's own test, a gradient background scored 0.87 against a flat one with a box on it. The per-shot colour gate caught that pair, and it is why the gate exists.
- Nothing here reads text. A caption with a typo scores like the right one. The agent compares on-screen text by eye.
- The default thresholds were set on generated test patterns, not on real footage. Calibrate before you rely on them.
- Crossfades and wipes have no single cut frame. The detector can miss them or place the cut inside them.
- Onsets are loud starts. In speech they are syllables too, so "cuts on a beat" means "cuts on a sound".
- The scripts were run end to end with the ffmpeg engine only. HyperFrames, Remotion and Blender builds get the same contract and the same diff, and were not tested by this kit.
- Tested on Windows with Python 3.12 and ffmpeg 8. macOS and Linux were not run by hand; the CI workflow runs the test file on Ubuntu.
- Live action, generated footage and anything you do not own are outside what the kit builds. They are routed to `manual`.
- The kit downloads nothing, removes no watermarks and clones no voices.

## Credits

- [FFmpeg](https://ffmpeg.org): every measurement here is an ffmpeg or ffprobe call (scene scores, SSIM, loudnorm, frame decoding). Installed by you, under its own licence (LGPL or GPL depending on the build).
- [claude-eyes](https://github.com/moritzkremb/claude-eyes) (MIT): the ideas of a two-rule cut detector (a hard threshold plus a local peak over the neighbour median), a duration-based frame sampling rate, and match / close / off bands for comparing two measured videos come from there. They are restated and reimplemented here; no code or text was copied.
- [PySceneDetect](https://github.com/Breakthrough/PySceneDetect) (BSD-3-Clause): prior art for content-based cut detection with a minimum scene length. Not a dependency.
- Optional external engines, none required, none bundled, each under its own licence: [HyperFrames](https://github.com/heygen-com/hyperframes) (Apache-2.0), [Remotion](https://github.com/remotion-dev/remotion) (Remotion License, source-available; check the terms for company use), [Blender](https://www.blender.org) (GPL).
- SSIM: Wang, Bovik, Sheikh and Simoncelli, "Image quality assessment: from error visibility to structural similarity", IEEE Transactions on Image Processing, 2004.

## Contributing

Calibration reports from real footage, cut-detector misses with a hand-marked truth file, and tested engine recipes are the most useful. See [CONTRIBUTING.md](CONTRIBUTING.md) and the checks in [AGENTS.md](AGENTS.md).

<!-- author:start -->
## Author

Built and maintained by [Artem Mavrin](https://github.com/mavrin-xv). This repo is one of a set of agent skill packs for marketing and operations work. Each one installs on its own; the full list is in [agent-skill-packs](https://github.com/mavrin-xv/agent-skill-packs). If a pack saved you an afternoon, a star helps other people find it.
<!-- author:end -->

## License

[MIT](LICENSE)
