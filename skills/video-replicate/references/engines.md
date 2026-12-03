# Engines

> Shipped example. Replace with your own: see docs/build-your-own-canon.md in the pack repo.

The routing table maps a shot type to an engine. It lives in the config section `routing` and prints with:

```bash
python3 scripts/route.py --types
```

The shipped table is an example. Replace it with the engines you have and the shot types your videos use (`docs/build-your-own-canon.md` in the pack, recipe 3).

## The shipped example table

| Shot type | Engine | What it covers |
|---|---|---|
| `kinetic-type` | hyperframes | animated words and titles on a flat or simple background |
| `ui-card` | hyperframes | app screens, cards, chat bubbles, browser frames |
| `chart` | hyperframes | bars, lines, counters that grow |
| `caption-reel` | remotion | word-timed captions over stills or clips, driven by a voice track |
| `2d-motion` | remotion | shapes, icons and flat characters moving in 2D |
| `3d-scene` | blender | a 3D room, diorama, cutaway or camera move |
| `3d-product` | blender | one object turning, exploding or assembling |
| `still-slideshow` | ffmpeg | full-screen stills with zoom, pan or crossfade |
| `generated-footage` | manual, noise | a clip made by an image or video model |
| `live-action` | manual | real people or camera footage |

## Rules for every engine

- Render each shot at the reference size and frame rate, to exactly the shot's `frames`.
- Render to a lossless or near-lossless intermediate when you can, and encode once at assembly.
- Keep the source of every shot (composition, scene script, command) next to its render.
- `manual` means the kit does not build it: the owner supplies or approves the clip. Trim it to the frame count and treat it like any other shot.

## ffmpeg (tested with this kit)

A still with a slow push in, 75 frames at 30 fps on a 360x640 canvas:

```bash
ffmpeg -loop 1 -i still.png -vf "zoompan=z='min(zoom+0.0015,1.2)':d=75:s=360x640:fps=30" -frames:v 75 -pix_fmt yuv420p shot_03.mp4
```

`d` and `-frames:v` are both the shot's frame count; `s` and `fps` are the reference canvas.

Assembly: list the shots in a text file,

```text
file 'shot_01.mp4'
file 'shot_02.mp4'
file 'shot_03.mp4'
```

then join them and lay the owner's audio under the picture:

```bash
ffmpeg -f concat -safe 0 -i shots.txt -i voice.wav -map 0:v -map 1:a -c:v libx264 -pix_fmt yuv420p -r 30 -c:a aac -shortest out.mp4
```

Check the result: `ffprobe -v error -count_frames -show_entries stream=nb_read_frames -select_streams v:0 out.mp4` must print the sum of the shots' frames.

## Optional external engines

None of these is required and none ships with this kit. Install the ones you want, follow their own documentation and licences, and route shots to them in your config. Links are in the README credits.

- **HyperFrames**: HTML, CSS and JavaScript compositions rendered to video. Fits type, cards and charts.
- **Remotion**: React compositions rendered to video. Fits caption-driven and 2D motion shots. Check its licence terms for company use.
- **Blender**: run headless with a Python scene script (`blender -b -P scene.py`). Fits 3D shots. Set the scene's resolution, frame rate and frame range from the plan before rendering.

Not tested here: this kit's scripts were run end to end with the ffmpeg engine only. The others receive the same contract (size, rate, frames in; one file per shot out) and are scored by the same diff.

## When an engine is missing

`scripts/route.py` prints the fallback from `routing.engines`. Set that engine on the shot in `plan.json` by hand and route again: a typed engine is kept.
