#!/usr/bin/env bash
# Pulls code updates (run every 30 minutes by cwx-update.timer). The watcher is restarted only when code it runs
# changed; site, probe and GitHub-only changes no longer interrupt a forecast run half-way through.
set -e
APP=/opt/cwx
cd $APP
# what the iPhone alerts need (server/requirements.txt); does nothing once they are there
.venv/bin/python -c 'import httpx, h2, cryptography' 2>/dev/null || .venv/bin/pip install -q -c requirements-lock.txt -r server/requirements.txt || true
# lets the alerts server answer on port 443 (server/alerts.py); does nothing once it is set
port=/etc/systemd/system/cwx-watcher.service.d/port.conf
if [ ! -f $port ]; then
  mkdir -p "$(dirname $port)" && printf '[Service]\nAmbientCapabilities=CAP_NET_BIND_SERVICE\n' > $port && systemctl daemon-reload && systemctl restart cwx-watcher || true
fi
old=$(git rev-parse HEAD)
git pull -q || exit 0
new=$(git rev-parse HEAD)
[ "$old" = "$new" ] && exit 0
ch=$(git diff --name-only "$old" "$new")
if echo "$ch" | grep -q '^requirements.txt$'; then $APP/.venv/bin/pip install -q -c requirements-lock.txt -r requirements.txt boto3 || echo 'the add-ons could not be updated'; fi
if echo "$ch" | grep -qE '^(server/(watcher|radar|alerts|alerts_key|canada|plus|plus_key|week|week_mail)\.py|server/plus\.json|server/alerts-cert\.pem|requirements\.txt|scripts/(models|pack|accum|change|grids|ens|terrain|airports)\.py)$'; then
  systemctl restart cwx-watcher
fi
