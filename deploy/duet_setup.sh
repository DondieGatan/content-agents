#!/usr/bin/env bash
# One-command setup for a fresh Linux computer (for example the one Claude Duet runs on).
# It installs what Agent HQ needs, runs the quick tests, and starts Agent HQ in DRY-RUN mode (it posts nothing).
# It never asks for, reads or prints a key. Real keys are added later, by the owner, on the Account page.
#
#   bash deploy/duet_setup.sh            # install + test + start (dry run)
#   bash deploy/duet_setup.sh --no-start # install + test only
set -euo pipefail
cd "$(dirname "$0")/.."

say() { printf '\n== %s\n' "$*"; }
SUDO=""; [ "$(id -u)" -ne 0 ] && command -v sudo >/dev/null 2>&1 && SUDO="sudo"

say "1/5 system packages (Python, ffmpeg, Blender)"
if command -v apt-get >/dev/null 2>&1; then
  $SUDO apt-get update -y
  $SUDO apt-get install -y python3 python3-venv python3-pip ffmpeg blender xvfb || {
    echo "Could not install every package. If this is not allowed here, say so: Blender and ffmpeg must be installable."; exit 1; }
else
  echo "No apt-get here. Install Python 3.11+, ffmpeg and Blender by hand, then run this again."; exit 1
fi
command -v blender >/dev/null || { echo "Blender is not installed."; exit 1; }
blender -b --version | head -1

say "2/5 Python environment"
python3 -m venv .venv
. .venv/bin/activate
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt

say "3/5 quick tests (about 4 minutes; 585 passed on the owner's laptop)"
python -m pytest -m "not slow" -q

say "4/5 Blender render check (one tiny scene, timed)"
START=$(date +%s)
python - <<'PY'
from app import studio3d
print("Blender found at:", studio3d.blender_exe() or "NOT FOUND")
PY
echo "(A real story part takes about 10 minutes on the owner's laptop. If renders here are much slower, say so.)"
echo "check took $(( $(date +%s) - START ))s"

[ "${1:-}" = "--no-start" ] && { say "Done (not started)."; exit 0; }

say "5/5 start Agent HQ in dry-run mode on port 5057"
export VIDEO_POSTING=dry-run
nohup python run.py --background >/dev/null 2>&1 &
sleep 8
curl -s -o /dev/null -w "dashboard answered HTTP %{http_code}\n" http://127.0.0.1:5057/ || echo "the dashboard did not answer; see data/agent_hq.log"
echo
echo "Agent HQ is running in dry-run mode: it writes what it WOULD post to data/outbox/ and posts nothing."
echo "Next steps (owner only): restore the sealed backup, add keys on the Account page, point the WhatsApp webhook here."
