# The style token file

> Shipped example. Replace with your own: see docs/build-your-own-canon.md in the pack repo.

`scripts/style_tokens.py build` writes it; `check` reads it. A filled example with invented values is in `templates/style-tokens.example.json`.

## Keys

| Key | Written by | Meaning |
|---|---|---|
| `references` | script | file names of the measured references |
| `canvas` | script | sizes seen, for example `1080x1920` |
| `theme` | script | dark, mid or light, as seen |
| `ranges` | script | one `min`, `max` and `seen` pair per measured row |
| `palettes` | script | each reference's palette: hex, RGB, share |
| `palette_max_distance` | script | how far a new video's palette may sit from the nearest reference palette |
| `by_eye` | you | what a script cannot measure |
| `do_not_copy` | script, kept if edited | what never transfers from a reference |

## How a range is made

For each row, `seen` is the lowest and highest value among the references. The range is `seen` widened on both sides by the larger of:

- `style.range_pad` (default 0.25) times the spread between lowest and highest;
- the "match" band of the config section `compare` for that kind of row (relative rows use the band times the mean).

The second rule keeps a range from collapsing to a point when three references happen to agree.

Rows: `cuts_per_min`, `median_shot_s`, `avg_shot_s`, `brightness`, `saturation`, `contrast`, `lufs`, `silence_share`, `onsets_per_min`, `cuts_on_beat`. A row that is missing in any reference is left out.

## The by-eye block

Fill each key with what holds across all references. Use numbers and shares of the frame.

| Key | Write |
|---|---|
| `typography` | font class (serif, grotesque, mono, hand), weight, case, size as a share of frame height |
| `captions` | present or not, words per caption, highlight rule, background or outline |
| `text_position` | zone and centre y as a share of frame height; safe margins |
| `transitions` | kinds used and their length in frames |
| `motion` | what moves, easing, direction, typical duration |
| `layout` | grid, margins, recurring element positions |
| `image_treatment` | photo, flat vector, 3D render, grain, glow, outline |
| `voice_and_music` | voice present, pace in words per minute if you counted, music mood; never a track or a named voice |

Name a font class, not a font file you do not have a licence for. If the owner has a licensed font, they name it.

Running `build` again keeps a filled `by_eye` and an edited `do_not_copy`.

## The check

A measured video passes when every row present in `ranges` is inside its range and its palette is within `palette_max_distance` of at least one reference palette. `--allow` waives rows by name.

## Limits

- Three references give narrow evidence. The holdout test is what tells you whether the ranges generalise.
- The ranges say nothing about content quality, hook or script.
- Two looks that differ only in type or layout measure the same. The by-eye block carries that difference, and no script checks it.
