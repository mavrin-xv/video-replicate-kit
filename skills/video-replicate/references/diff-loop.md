# The diff loop

> Shipped example. Replace with your own: see docs/build-your-own-canon.md in the pack repo.

## What is scored

`scripts/frame_diff.py` brings both videos to the reference frame rate and a small common width (`diff.width`, default 320), then ffmpeg computes SSIM on luma for every frame pair. 1.0 is identical. The frames are grouped by the reference's shots.

Gates, in order:

1. **canvas**: same size, fps and aspect; duration within `duration_tolerance_s`.
2. **mean**: mean SSIM over all frames at least `pass_mean`.
3. **shots**: every shot's mean SSIM at least `pass_shot_min`. Shots marked noise use `noise_shot_min`.
4. **colour**: every shot's palette within `shot_palette_max` of the reference shot's palette.

Exit 0 when all pass, 1 when any fails, 2 on a usage or tool error.

## Why two picture gates

SSIM on luma compares structure and brightness. On flat graphics it is forgiving: in this kit's tests a gradient background scored 0.87 against a flat one with a box on it, well over the example shot threshold. The colour gate caught that pair (palette distance 60.8, limit 50). The reverse also happens: the right palette in the wrong layout passes colour and fails SSIM. Keep both.

Neither gate reads text. A caption with a typo scores almost the same as the right one. Compare on-screen text against the "By eye" block yourself.

## One pass

```bash
python3 scripts/frame_diff.py reference.mp4 work/out.mp4 --shots work/plan.json --sheet work/worst.png --log work/diff-log.json
```

- `--shots` takes `plan.json` (carries the noise marks), `measurement.json` or a `shots.json`.
- `--sheet` writes the worst frames side by side, reference left, rebuild right.
- `--log` appends the pass to a JSON file and counts failed passes.

Use the same command for every pass. Changing `--shots`, `--config` or the thresholds between passes makes the log meaningless.

## Reading a failure

| FAIL line says | Look at | Usual cause |
|---|---|---|
| `size`, `fps`, `aspect` | the canvas table in the sheet | the project was set up with other settings |
| `duration` | per-shot frame counts | a shot is long or short, or audio runs past the picture |
| `mean` only | the per-shot list | many shots a little off: global colour, scale or offset |
| `shot N` | cells of shot N in the worst sheet | layout, motion timing, missing element |
| `shot N colour` | the shot's top colours in the sheet | background or main element in the wrong colour |
| every shot from N on | shot N's frame count | one frame off shifts all later frames |

Fix the earliest failing shot first. A timing error there may be the only real error.

## The cap

After `max_passes` failed passes (default 3) the script prints a STOP line. The cap exists because the fourth and fifth passes of an agent loop tend to trade one error for another while the score moves sideways. At the cap, hand over: the last scores, the worst sheet, and one sentence on what blocks the match.

The owner's choices at the cap:

- accept the result as is;
- route the blocking shot to another engine;
- mark a shot as noise (`"noise": true` in `plan.json`) when its content cannot match pixel for pixel;
- waive a gate for this job: `--allow size,fps,aspect,duration,colour`;
- start a new log file for a new approach.

You do not choose for them, and you do not edit thresholds to get a pass.

## Noise shots

Particles, smoke, film grain, generated footage: two renders of the same idea never match per pixel. These shots are held to `noise_shot_min` instead of `pass_shot_min`. The mark comes from the routing table (a type with `"noise": true`), from `plan.json`, or from `--noise 2,5` on the command line. Every noise mark is named in the final report.

## After a pass

Run `scripts/compare.py` on the measurement and the rebuild. The frame diff says the pictures match; the comparison says the rhythm, tone and loudness match too.
