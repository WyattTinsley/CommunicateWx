#!/usr/bin/env bash
# Pulls code updates (run every 30 minutes by cwx-update.timer). The watcher is restarted only when code it runs
# changed; site, probe and GitHub-only changes no longer interrupt a forecast run half-way through.
set -e
APP=/opt/cwx
cd $APP
old=$(git rev-parse HEAD)
git pull -q || exit 0
new=$(git rev-parse HEAD)
[ "$old" = "$new" ] && exit 0
ch=$(git diff --name-only "$old" "$new")
if echo "$ch" | grep -q '^requirements.txt$'; then $APP/.venv/bin/pip install -q -r requirements.txt boto3; fi
if echo "$ch" | grep -q '^server/requirements.txt$'; then $APP/.venv/bin/pip install -q -r server/requirements.txt; fi
if echo "$ch" | grep -qE '^(server/(watcher|radar|alerts)\.py|(server/)?requirements\.txt|scripts/(models|pack|accum|change|grids|ens|airports)\.py)$'; then
  systemctl restart cwx-watcher
fi
