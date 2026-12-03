# Example: Harbor Tea

An invented shop and an invented request, so you can see what each step of the video-replicate skill writes. No media is stored here. The numbers are real output of this kit's scripts, run on the sample clips that `make_sample.py` draws with ffmpeg (flat colours, a moving square, clicks). File names were changed to fit the story.

| File | Step | What it shows |
|---|---|---|
| `request.md` | 0 | the request and the questions asked before work |
| `measurement.md` | 1 | the measurement sheet as written, "By eye" block still empty |
| `plan.json` | 3 | every shot typed and routed |
| `diff-pass-1.txt` | 6 | a failed pass: shot 2 built on the wrong background, exit 1 |
| `diff-pass-2.txt` | 6 | the fixed rebuild, exit 0 |
| `compare.txt` | 7 | pacing, tone and loudness rows, all `match` |
| `style-tokens.json` | style-copy | tokens from three clips of one look, by-eye block filled |

Reproduce the numbers on your machine:

```bash
S=skills/video-replicate/scripts
python3 $S/make_sample.py --out /tmp/vr-sample
python3 $S/measure.py /tmp/vr-sample/ref.mp4 --out /tmp/vr-sample/work
python3 $S/frame_diff.py /tmp/vr-sample/ref.mp4 /tmp/vr-sample/rebuild_off.mp4 --shots /tmp/vr-sample/work/plan.json; echo $?     # FAIL: shot 2, shot 2 colour, 1
python3 $S/frame_diff.py /tmp/vr-sample/ref.mp4 /tmp/vr-sample/rebuild_close.mp4 --shots /tmp/vr-sample/work/plan.json; echo $?   # PASS, 0
```

Scores can differ in the third decimal between ffmpeg builds.
