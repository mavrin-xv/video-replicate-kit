#!/usr/bin/env bash
# video-replicate-kit installer: copies the two skills into Claude Code.
#
#   ./install.sh             into ~/.claude/skills (all projects)
#   ./install.sh --project   into ./.claude/skills (this project only)
#
# Existing skills with the same name are backed up to <name>.bak.<timestamp> first.
# No keys, no network. The scripts need Python 3.8+ and ffmpeg with ffprobe on PATH.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/.claude"
while [ $# -gt 0 ]; do
  case "$1" in
    --project) DEST="$(pwd)/.claude" ;;
    -h|--help) sed -n 2,8p "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 1 ;;
  esac
  shift
done

say()  { printf '\033[1m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[33m!!\033[0m %s\n' "$*" >&2; }

PY=""
for c in python3 python py; do   # first one that really runs (Windows ships a python3 stub)
  if command -v "$c" >/dev/null && "$c" -c "import sys; sys.exit(sys.version_info < (3, 8))" 2>/dev/null; then PY="$c"; break; fi
done
[ -n "$PY" ] || warn "No Python 3.8+ found. The scripts need it."
command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null || warn "ffmpeg or ffprobe not on PATH. Install ffmpeg, or set VR_FFMPEG and VR_FFPROBE."

mkdir -p "$DEST/skills"
for s in "$HERE"/skills/*/; do
  name="$(basename "$s")"
  if [ -d "$DEST/skills/$name" ]; then
    mv "$DEST/skills/$name" "$DEST/skills/$name.bak.$(date +%s)"
    warn "backed up existing $name"
  fi
  cp -R "$s" "$DEST/skills/$name"
  cp -R "$HERE/templates" "$DEST/skills/$name/"   # example config and example tokens travel with each skill
  say "installed skill $name"
done

if [ -n "$PY" ]; then
  PYTHONDONTWRITEBYTECODE=1 "$PY" "$DEST/skills/video-replicate/scripts/route.py" --types >/dev/null && \
  PYTHONDONTWRITEBYTECODE=1 "$PY" "$DEST/skills/style-copy/scripts/style_tokens.py" --help >/dev/null && say "scripts run with $PY"
fi
say "done. Try: \"rebuild this video so I can edit it\" or \"same style, new topic\"."
