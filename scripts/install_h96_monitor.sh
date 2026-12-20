#!/bin/bash
set -euo pipefail
if [ "$(id -u)" -ne 0 ]; then
  echo "Spusti tento skript ako root (SSH prihlásenie root)."
  exit 1
fi
REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
id github-runner >/dev/null 2>&1 || { echo "Používateľ github-runner neexistuje."; exit 1; }
install -d -o github-runner -g github-runner -m 0750 /opt/h96-monitor /var/lib/h96-monitor
install -o root -g root -m 0755 "$REPO_DIR/h96_monitor.py" /opt/h96-monitor/h96_monitor.py\ninstall -o root -g root -m 0755 "$REPO_DIR/scripts/publish_h96_telemetry.py" /opt/h96-monitor/publish_h96_telemetry.py
cat >/etc/systemd/system/h96-monitor.service <<'UNIT'
[Unit]
Description=H96 hardware telemetry collector
After=local-fs.target
[Service]
Type=oneshot
User=github-runner
Group=github-runner
Environment=H96_MONITOR_STATE_DIR=/var/lib/h96-monitor
ExecStart=/usr/bin/python3 /opt/h96-monitor/h96_monitor.py
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ProtectKernelTunables=true
ProtectKernelLogs=true
ProtectControlGroups=true
ReadOnlyPaths=/proc /sys
ReadWritePaths=/var/lib/h96-monitor
UNIT
cat >/etc/systemd/system/h96-monitor.timer <<'UNIT'
[Unit]
Description=Collect H96 telemetry every five minutes
[Timer]
OnBootSec=2min
OnUnitActiveSec=5min
AccuracySec=30s
Persistent=true
Unit=h96-monitor.service
[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload
systemctl enable --now h96-monitor.timer
systemctl start h96-monitor.service
systemctl --no-pager --full status h96-monitor.timer
systemctl --no-pager --full status h96-monitor.service
echo "H96 monitor installed. Data: /var/lib/h96-monitor/"
