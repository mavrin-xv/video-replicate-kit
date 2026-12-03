# Contributing

Useful contributions, roughly in order:

1. **Calibration reports.** You followed a recipe in [docs/build-your-own-canon.md](docs/build-your-own-canon.md) on real footage and landed on other thresholds. Send the numbers, the kind of footage and the held-out result. No media.
2. **Cut-detector misses.** A kind of cut the detector misses or invents. Send the scene scores around it (`detect_shots.py --json`) and the hand-marked time, or an ffmpeg command that draws a clip with the same behaviour.
3. **Engine recipes.** A tested command or setup for one engine that renders a shot to an exact size, rate and frame count, with the diff output it reached.
4. **False passes and false fails.** A pair the gate judged wrong. An ffmpeg command that draws both clips is the ideal report, because it becomes a test.
5. **Platform reports.** macOS and Linux runs of the checks in [AGENTS.md](AGENTS.md).

Before a pull request, run the checks in [AGENTS.md](AGENTS.md). Keep examples on Harbor Tea and other invented names. Never commit video, audio or images, and never name a real channel or creator as a style source.

No tracking, no paid services, no downloader, no watermark removal.
