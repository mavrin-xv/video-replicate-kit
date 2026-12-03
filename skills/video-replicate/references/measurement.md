# The measurement sheet, row by row

`scripts/measure.py` runs the four measuring scripts in one pass and writes the results. Each script also runs alone; `--help` on any of them prints its rules.

## Files

| File | Written by | Read by |
|---|---|---|
| `measurement.json` | `scripts/measure.py` | `scripts/compare.py`, the style-copy skill's token builder |
| `measurement.md` | `scripts/measure.py` | you and the owner |
| `plan.json` | `scripts/measure.py`, kept on a second run | `scripts/route.py`, `scripts/frame_diff.py` |
| `frames/`, `sheets/`, `frames.json` | `scripts/sample_frames.py` | you |

## Canvas

Size, frame rate, duration, frame count, orientation, audio present or not. Rotation metadata is applied, so a phone clip stored sideways reports its displayed size. The rebuild uses this size and rate exactly.

## Cuts and shots (`scripts/detect_shots.py`)

ffmpeg gives every frame a scene score from 0 to 1. A frame is a cut when one of two rules holds:

1. Hard cut: the score is at least `hard`.
2. Local peak: the score is at least `soft_floor`, it is the highest within `window_s` on both sides, and it is at least `peak_ratio` times the median of those neighbours. The median is floored at `median_floor` so a still shot does not turn compression noise into cuts.

Cuts closer than `min_shot_s` to the start, the end or the previous cut are dropped. Rule 2 is what finds jump cuts and punch-ins on a talking shot, where rule 1 sees nothing.

Crossfades and wipes have no single cut frame. The detector may place the cut anywhere inside one, or miss it. Note them in the "By eye" block and correct `plan.json` by hand.

To test the detector on your footage, mark the cuts of a few videos by hand, one time in seconds per line, and run:

```bash
python3 scripts/detect_shots.py clip.mp4 --truth cuts.txt --require 0.9
```

## Pacing

| Row | Meaning |
|---|---|
| Cuts per minute | cuts divided by duration in minutes |
| Shot length | average, median, shortest, longest |
| Shot mix | share of shots under 1 s, 1 to 2, 2 to 4, 4 to 8, over 8 |
| Cuts in the first 3 s | how hard the opening is cut |
| First 15 s, after | cuts per minute in each part; shows a fast open over a calm body |

## Motion

The mean scene score inside a shot. Near 0 is a still or a slow drift. It ranks shots by how much changes per frame; it does not say what moves.

## Colour (`scripts/palette.py`)

Small frames are decoded, each pixel is bucketed to 4 bits per channel, and buckets with close mean colours are merged. The sheet lists the top colours with their share of the picture, per video and per shot, plus brightness (mean luma, 0 to 1), saturation (mean HSV saturation), contrast (luma standard deviation) and a theme word.

Palette distance, used by `scripts/compare.py`, `scripts/frame_diff.py` and the style check, is a share-weighted RGB distance between two palettes: 0 is identical, around 25 is a visible shift in tone, over 50 is another palette.

Compression moves colours a little. A hex value read from a re-encoded clip is within a few steps of the designer's value, not equal to it.

## Audio (`scripts/audio_beats.py`)

Mono 8 kHz audio, 20 ms loudness windows. An onset is a window at least `onset_ratio` times louder than the mean of the ten windows before it, above `onset_floor_db`, at least `onset_min_gap_s` after the last onset. The sheet lists integrated loudness (LUFS, from ffmpeg's loudnorm analysis), true peak, RMS, silence share, first sound, onsets per minute, the median gap between onsets and the share of cuts within `beat_tolerance_s` of an onset.

Onsets are loud starts. In speech they are syllables as well as beats. Read "cuts on a beat" as "cuts on a sound".

## Frames (`scripts/sample_frames.py`)

The sampling rate is `max(min_fps, min(max_fps, frame_budget / duration))`. Frames are tiled into contact sheets; `frames.json` maps every cell to its time. The zoom mode (`--range A,B --fps N --full`) gives dense full-size frames around one moment.

## By eye

What no script here measures: the words on screen, the type, where text sits, transition kinds, what moves and how, layout, image treatment, the character of voice and music. Fill every row. Write what you see with numbers where you can ("caption centre at 0.78 of frame height, about 0.045 high"), not adjectives.
