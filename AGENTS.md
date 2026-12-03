# AGENTS.md

Notes for coding agents (Claude Code, Codex, Cursor, others) working on this repository.

If you were asked to install this pack or use it on someone's video, this file is not your entry point: follow `## For agents: start here` in [README.md](README.md).

## What this is

Two Agent Skills for rebuilding a reference video and for making a new video in a measured style. The product is the `SKILL.md` text, the reference files and ten Python scripts. No server, no network, no dependencies beyond the Python standard library and an `ffmpeg` with `ffprobe` on PATH.

## Layout

- `skills/<name>/SKILL.md`: what the agent does and when. Frontmatter has `name` (same as the folder) and `description` only. Under 500 lines; long material goes in `references/`.
- `skills/video-replicate/scripts/vrlib.py`: shared helpers and `DEFAULTS`, the built-in config. Not a command.
- `skills/video-replicate/scripts/`: `measure.py`, `detect_shots.py`, `sample_frames.py`, `palette.py`, `audio_beats.py`, `route.py`, `frame_diff.py`, `compare.py`, `make_sample.py`. Exit 0 ok or pass, 1 gate failed, 2 usage or tool error.
- `skills/style-copy/scripts/style_tokens.py`: imports `vrlib` and `palette` from the sibling skill and exits 2 when that skill is missing.
- `templates/replicate-config.example.json`: `DEFAULTS` written out as a file for `--config`. Keep it equal to `DEFAULTS`; a test checks this.
- `templates/style-tokens.example.json`: a filled token file with invented values.
- `docs/build-your-own-canon.md`: how a user replaces the shipped thresholds, routing and tokens with their own.
- `examples/harbor-tea/`: an invented shop. Text only, no media.
- `tests/test_kit.py`: draws sample clips into a temp folder and runs every script.

## Rules

- No media in the repository. Samples are drawn by `make_sample.py` at run time.
- No real companies, people, channels, handles or video ids in examples, tests or docs.
- Thresholds are an example. If you change one in `DEFAULTS`, regenerate the template, and change the script help, the gate table in `skills/video-replicate/SKILL.md` and the README Configure table.
- A new gate or script gets a test that shows it pass on one generated clip and fail on another.
- Third-party engines are optional. Link to them in README Credits; do not copy their code or documentation, and do not make one a requirement.
- The skills never tell an agent to download a video, lift audio, or rebuild material the owner has no right to.
- Do not commit `__pycache__`. Run with `PYTHONDONTWRITEBYTECODE=1`.

## Checks before you finish

```bash
export PYTHONDONTWRITEBYTECODE=1
python3 tests/test_kit.py                                                # Ran 12 tests ... OK
for f in skills/*/scripts/*.py; do [ "$(basename $f)" = vrlib.py ] || python3 "$f" --help >/dev/null || echo "FAIL $f"; done   # no output
bash -n install.sh                                                       # no output
S=skills/video-replicate/scripts; T=$(mktemp -d)
python3 $S/make_sample.py --out "$T" >/dev/null
python3 $S/detect_shots.py "$T/ref.mp4" --truth "$T/cuts.txt" --require 1.0 | tail -1   # precision 1.00, recall 1.00
python3 $S/measure.py "$T/ref.mp4" --out "$T/work" >/dev/null
python3 $S/frame_diff.py "$T/ref.mp4" "$T/rebuild_close.mp4" --shots "$T/work/plan.json" | tail -1; echo ${PIPESTATUS[0]}   # PASS, 0
python3 $S/frame_diff.py "$T/ref.mp4" "$T/rebuild_off.mp4" --shots "$T/work/plan.json" | tail -1; echo ${PIPESTATUS[0]}     # FAIL: ..., 1
```
