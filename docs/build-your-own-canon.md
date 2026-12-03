# Build your own canon

The pack ships with thresholds, a routing table and example style tokens. They were set on generated test patterns so that the scripts have something to run with. They are an example. This guide turns your own videos into a filled config and your own tokens, one slot at a time. Every recipe ends with a test on samples the numbers have not seen. If the test fails, the slot is not filled yet.

Where the slots live:

| Slot | File | Recipe |
|---|---|---|
| Diff thresholds | `replicate-config.json`, section `diff` | 1 |
| Cut thresholds | `replicate-config.json`, section `cuts` | 2 |
| Engine routing | `replicate-config.json`, section `routing` | 3 |
| Style tokens | `style-tokens.json` | 4 |
| Comparison bands | `replicate-config.json`, section `compare` | 5 |

Start by copying `templates/replicate-config.example.json` to `replicate-config.json` in your project. Pass it to every script with `--config replicate-config.json`. In the commands below, `S` is the folder `skills/video-replicate/scripts`.

## What is baked in

Everything in `templates/replicate-config.example.json` is a slot. A few constants are still fixed in the scripts. Their defaults are safe for most footage; to change one, edit the named line.

| File | What it holds | Slot that overrides it |
|---|---|---|
| `skills/video-replicate/scripts/vrlib.py`, `DEFAULTS` | every threshold, band and the routing tables | `replicate-config.json` (recipes 1, 2, 3, 5) |
| `templates/style-tokens.example.json` | example tokens for an invented shop | your `style-tokens.json` (recipe 4) |
| `skills/video-replicate/scripts/measure.py`, `pacing()` | the opening window (`hook_end`, 15 s), the 3 s count of early cuts, the shot length bins (1, 2, 4, 8 s) | none, edit the function |
| `skills/video-replicate/scripts/palette.py` | theme words: dark under 0.4 brightness, light over 0.6 (`summarise()`); sample size `SIDE` | none, edit the file |
| `skills/video-replicate/scripts/frame_diff.py` | palette sampling rate (`shot_palettes(rate=4.0)`), 0.4 s spacing of worst frames (`worst_sheet()`), 0.01 tolerance on fps and aspect | none, edit the file; waive a canvas gate per job with `--allow` |
| `skills/video-replicate/scripts/detect_shots.py` | `score_truth(tol=0.1)`: how close a found cut must be to a marked one | none, edit the default |
| `skills/video-replicate/scripts/audio_beats.py` | analysis rate `RATE` and `HOP`, the baseline window of the onset detector | none, edit the file |
| `skills/video-replicate/scripts/compare.py`, `ROWS` | which rows are compared and which band kind each uses | none, edit the list |
| `skills/style-copy/scripts/style_tokens.py` | `RANGES` (measured rows in the tokens), `BY_EYE` keys, the starting `do_not_copy` list, the warning under 3 references | `palette_max_distance`, `ranges` and `do_not_copy` can be edited in `style-tokens.json`; the rest in the file |

## Recipe 1: diff thresholds from pairs you already judged

You need rebuilds you have an opinion about: at least five pairs of reference and rebuild that you accepted, and five that you rejected. More is better. If you have none yet, run three jobs with the example thresholds, judge each result by eye, and come back.

1. Set two accepted pairs and two rejected pairs aside. They are the holdout. Do not look at their scores yet.
2. Score the rest:

   ```bash
   python3 $S/frame_diff.py ref.mp4 rebuild.mp4 --json scores/pair_01.json
   ```

   From each file note three numbers: the mean SSIM, the lowest per-shot SSIM, and the highest per-shot palette distance.
3. Put the accepted and rejected numbers in two columns. For each of the three numbers, look for a gap between the columns.
   - `pass_mean`: halfway between the lowest accepted mean and the highest rejected mean.
   - `pass_shot_min`: halfway between the lowest accepted worst shot and the highest rejected worst shot.
   - `shot_palette_max`: halfway between the highest accepted distance and the lowest rejected distance.
4. If the columns overlap on a number, that number does not separate your judgments. Leave it at a loose value and let the others carry the gate. If all three overlap, your rejections are about something the diff does not see (text, timing of one element, taste). Write that down; no threshold will fix it.
5. For shots you mark as noise, repeat step 3 on those shots alone to set `noise_shot_min`.
6. Set `max_passes` to the pass count after which your past jobs stopped improving. Read your own logs: if pass four never beat pass three, the cap is three.

**Test.** Run `python3 $S/frame_diff.py ref.mp4 rebuild.mp4 --config replicate-config.json` on the four holdout pairs. Both accepted pairs must exit 0 and both rejected pairs must exit 1. One wrong answer out of four means you need more pairs before you trust the numbers.

What to expect: flat graphics and type score high even when they are wrong, so their thresholds end up high (0.9 and over is common). Footage, gradients and grain score lower when they are right. If you make both kinds, keep two config files.

## Recipe 2: cut thresholds from cuts you marked by hand

1. Pick six videos of the kind you rebuild. For each, write a text file with one cut time in seconds per line. Step through the video frame by frame to mark them; guessing from playback is not accurate enough.
2. Keep two videos as the holdout.
3. Run the detector on the other four:

   ```bash
   python3 $S/detect_shots.py clip.mp4 --truth clip.cuts.txt
   ```

   It prints precision (how many found cuts are real) and recall (how many real cuts were found).
4. Tune, one key at a time, in this order:
   - Recall low on hard cuts: lower `hard`.
   - Recall low on jump cuts and punch-ins: lower `soft_floor`, then `peak_ratio`.
   - Precision low in fast motion: raise `peak_ratio`, then `soft_floor`.
   - Flashes counted as two cuts: raise `min_shot_s`.
5. Stop when all four videos are at or over the level you need. 0.9 for both is a reasonable bar; a missed cut costs more than an extra one, because it merges two shots into one plan row.

**Test.** Run the two holdout videos with `--truth` and `--require 0.9` (or your bar). Both must exit 0. If they do not, the thresholds fit the four videos and not your footage: add the failures to the tuning set, mark two new holdouts, repeat.

Crossfades stay a known miss. If your videos use them often, note the transition times by hand in the plan.

## Recipe 3: your engine routing

1. List the engines you can run today. For each, the command that proves it is installed.
2. Take the last ten videos you rebuilt or want to rebuild. Go through their shots and name the kinds you see, in your own words. Merge names until you have five to twelve types. A type is useful when all its shots are built the same way.
3. For each type choose the engine you would pick without thinking. Add a one-line `hint` that tells an agent how to recognise the type on a contact sheet.
4. Mark a type `"noise": true` when two correct renders of it would not match per pixel.
5. Write both tables into the `routing` section. They replace the shipped tables whole. Every engine named by a type must exist in `engines`, with `check` (the command to look for on PATH, or empty) and `fallback`.

**Test.** Take two videos you did not use in step 2. Measure them, give the plan to an agent or a colleague with only the output of `python3 $S/route.py --types --config replicate-config.json` as a guide, and have them type every shot. Then:

```bash
python3 $S/route.py work/plan.json --config replicate-config.json
```

It must exit 0, and you must agree with the engine on at least nine shots out of ten. Shots where the typist hesitated between two types point at hints to rewrite or types to merge.

## Recipe 4: style tokens from your references

1. Collect at least five videos of one look. Three build the tokens, one or two are the holdout. Add one video of a clearly different look.
2. Measure all of them, each into its own folder: `python3 $S/measure.py a.mp4 --out work/a`.
3. Build:

   ```bash
   python3 skills/style-copy/scripts/style_tokens.py build work/a/measurement.json work/b/measurement.json work/c/measurement.json --out style-tokens.json
   ```

4. Fill the `by_eye` block from the contact sheets, as described in `skills/style-copy/references/style-tokens.md`. Only traits present in all references.
5. Edit `do_not_copy` if your case needs more entries. Do not remove the shipped ones.

**Test.** Two checks, both required:

```bash
python3 skills/style-copy/scripts/style_tokens.py check style-tokens.json work/holdout/measurement.json   # must exit 0
python3 skills/style-copy/scripts/style_tokens.py check style-tokens.json work/other/measurement.json     # must exit 1
```

Holdout fails: the look varies more than three references showed. Add the holdout to the build set, find a new holdout, repeat. Other look passes: the ranges are too wide. Lower `style.range_pad`, or remove the reference that stretches a range.

A third, by-hand test for the by-eye block: give the block alone to someone who has not seen the references and ask them to sketch one frame. Compare the sketch with a real frame. What they got wrong is what the block does not say.

## Recipe 5: comparison bands

`compare.py` labels each row `match`, `close` or `off` using `[match, close]` limits per kind of row.

1. Take the accepted and rejected pairs from recipe 1, minus the holdout.
2. Run `python3 $S/compare.py ref.mp4 rebuild.mp4 --json rows/pair_01.json` on each and collect the `delta` of every row from the files.
3. For each band kind (`relative`, `share`, `count`, `loudness_db`, `palette_distance`): set the first limit just over the largest delta among accepted pairs, and the second just under the smallest delta at which you rejected a pair for that reason.
4. Rows you never rejected anything for keep the example limits.

**Test.** Run `python3 $S/compare.py ref.mp4 rebuild.mp4 --config replicate-config.json` on the holdout pairs. Accepted pairs must have no `off` row. A rejected pair may still pass here if it was rejected for its pictures; that is the frame diff's job.

The same bands set the minimum width of style token ranges, so rebuild your tokens after changing them.

## When to recalibrate

- You change the kind of video you make (flat graphics to footage, short clips to long ones).
- You add or drop an engine.
- You upgrade ffmpeg across a major version: scene scores and SSIM can shift slightly. Rerun the holdout tests; recalibrate only if one fails.
- You overrule the gate three times in a row in the same direction. The gate is wrong for you, not you for the gate.

Keep the holdout files and their expected results in your project. Rerunning the five tests is the whole regression suite for your canon.

The method behind these recipes, shared by all packs: https://github.com/mavrin-xv/agent-skill-packs/blob/main/docs/build-your-own-canon.md
