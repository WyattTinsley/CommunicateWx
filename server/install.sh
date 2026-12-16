#!/usr/bin/env bash
# CommunicateWx watcher installer (Ubuntu 22.04/24.04, x86 or Arm). Run as root, once:
#   curl -fsSL https://raw.githubusercontent.com/WyattTinsley/CommunicateWx/main/server/install.sh | sudo bash
# The R2 keys are read from R2_ACCESS_KEY_ID / R2_SECRET_ACCESS_KEY if set, otherwise asked for on the terminal.
# They are stored in /etc/cwx.env (readable by root only) and never leave this machine.
set -euo pipefail
REPO=https://github.com/WyattTinsley/CommunicateWx
APP=/opt/cwx
export DEBIAN_FRONTEND=noninteractive

echo "== packages"
apt-get update -y -q
apt-get install -y -q python3-venv python3-dev git curl build-essential

echo "== service user and folders"
id cwx >/dev/null 2>&1 || useradd --system --create-home --home-dir /var/lib/cwx --shell /usr/sbin/nologin cwx
mkdir -p /var/lib/cwx && chown cwx:cwx /var/lib/cwx

echo "== code"
if [ -d "$APP/.git" ]; then git -C "$APP" pull -q; else git clone -q --depth 1 "$REPO" "$APP"; fi
python3 -m venv "$APP/.venv"
"$APP/.venv/bin/pip" install -q --upgrade pip
"$APP/.venv/bin/pip" install -q -r "$APP/requirements.txt" boto3

echo "== R2 keys"
if [ ! -s /etc/cwx.env ]; then
  KEY="${R2_ACCESS_KEY_ID:-}"; SECRET="${R2_SECRET_ACCESS_KEY:-}"
  if [ -z "$KEY" ] || [ -z "$SECRET" ]; then
    read -rp  "Cloudflare R2 Access Key ID: " KEY < /dev/tty
    read -rsp "Cloudflare R2 Secret Access Key (hidden): " SECRET < /dev/tty; echo
  fi
  umask 077
  cat > /etc/cwx.env <<EOF
R2_ACCESS_KEY_ID=$KEY
R2_SECRET_ACCESS_KEY=$SECRET
R2_ENDPOINT=https://eb8933f14accfc11030e2935f23405ee.r2.cloudflarestorage.com
R2_BUCKET=wyattsweather
R2_PUBLIC_URL=https://maps.communicatewx.com
CWX_STATE=/var/lib/cwx
CWX_PROCS=$(nproc)
MPLBACKEND=Agg
EOF
  chmod 600 /etc/cwx.env
fi

echo "== services"
cat > /etc/systemd/system/cwx-watcher.service <<EOF
[Unit]
Description=CommunicateWx model watcher
After=network-online.target
Wants=network-online.target

[Service]
User=cwx
EnvironmentFile=/etc/cwx.env
WorkingDirectory=$APP
ExecStart=$APP/.venv/bin/python -u $APP/server/watcher.py
Restart=always
RestartSec=20
Nice=5

[Install]
WantedBy=multi-user.target
EOF

# Pull code updates every 30 minutes; restart the watcher only when something changed.
cat > /usr/local/bin/cwx-update <<EOF
#!/usr/bin/env bash
set -e
cd $APP
old=\$(git rev-parse HEAD)
git pull -q || exit 0
new=\$(git rev-parse HEAD)
if [ "\$old" != "\$new" ]; then
  $APP/.venv/bin/pip install -q -r requirements.txt boto3
  systemctl restart cwx-watcher
fi
EOF
chmod 755 /usr/local/bin/cwx-update
cat > /etc/systemd/system/cwx-update.service <<EOF
[Unit]
Description=Update CommunicateWx code
[Service]
Type=oneshot
ExecStart=/usr/local/bin/cwx-update
EOF
cat > /etc/systemd/system/cwx-update.timer <<EOF
[Unit]
Description=Update CommunicateWx code every 30 minutes
[Timer]
OnBootSec=5min
OnUnitActiveSec=30min
[Install]
WantedBy=timers.target
EOF

systemctl daemon-reload
systemctl enable --now cwx-watcher cwx-update.timer
echo
echo "Done. The watcher is running. Follow it with:  journalctl -u cwx-watcher -f"
