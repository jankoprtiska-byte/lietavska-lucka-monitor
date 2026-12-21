#!/usr/bin/env bash
set -Eeuo pipefail
REPO_DIR="${REPO_DIR:-/opt/actions-runner/_work/lietavska-lucka-monitor/lietavska-lucka-monitor}"
INSTALL_DIR="/opt/h96-monitor-jobs"
SERVICE_USER="github-runner"

if [ "$(id -u)" -ne 0 ]; then echo "Run this installer as root."; exit 1; fi
id "$SERVICE_USER" >/dev/null 2>&1 || { echo "Missing user: $SERVICE_USER"; exit 1; }
[ -f "$REPO_DIR/scripts/h96-dispatch-monitor.sh" ] || { echo "Missing script in $REPO_DIR; run git pull first."; exit 1; }
command -v systemctl >/dev/null
install -d -o root -g root -m 0755 "$INSTALL_DIR"
install -o root -g root -m 0755 "$REPO_DIR/scripts/h96-dispatch-monitor.sh" "$INSTALL_DIR/dispatch-monitor.sh"
install -o root -g root -m 0644 "$REPO_DIR/systemd/official-site-monitor.service" /etc/systemd/system/
install -o root -g root -m 0644 "$REPO_DIR/systemd/official-site-monitor.timer" /etc/systemd/system/
install -o root -g root -m 0644 "$REPO_DIR/systemd/zsk-rss-monitor.service" /etc/systemd/system/
install -o root -g root -m 0644 "$REPO_DIR/systemd/zsk-rss-monitor.timer" /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now official-site-monitor.timer zsk-rss-monitor.timer
echo "Installed. Verify GitHub CLI authentication as github-runner before the first timer run:"
echo "  sudo -u github-runner -H gh auth status"
echo "  systemctl list-timers official-site-monitor.timer zsk-rss-monitor.timer"
