#!/usr/bin/env python3
"""Read-only capability probe for the H96 host. Uses only Python stdlib."""
import json, os, platform, shutil, socket, subprocess, time
from pathlib import Path

def read_text(path):
    try:
        return Path(path).read_text(errors="replace").strip()
    except Exception:
        return None

def command(args):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=5)
        return {"returncode": p.returncode, "stdout": p.stdout.strip()[:4000], "stderr": p.stderr.strip()[:1000]}
    except Exception as e:
        return {"error": str(e)}

def bytes_from_netdev():
    out = {}
    raw = read_text("/proc/net/dev") or ""
    for line in raw.splitlines()[2:]:
        if ":" not in line: continue
        name, values = line.split(":", 1)
        fields = values.split()
        if len(fields) >= 9:
            out[name.strip()] = {"rx_bytes": int(fields[0]), "tx_bytes": int(fields[8])}
    return out

temps = []
for p in sorted(Path("/sys/class/thermal").glob("thermal_zone*/temp")):
    val = read_text(p)
    typ = read_text(p.parent / "type")
    try:
        n = float(val)
        if n > 1000: n /= 1000
        temps.append({"zone": p.parent.name, "type": typ, "celsius": round(n, 2)})
    except (TypeError, ValueError):
        pass

mem = {}
for line in (read_text("/proc/meminfo") or "").splitlines():
    parts = line.split()
    if len(parts) >= 2 and parts[0].rstrip(":") in ("MemTotal","MemAvailable","SwapTotal","SwapFree"):
        mem[parts[0].rstrip(":")] = int(parts[1]) * 1024

disks = {}
for name in ("/", "/opt", "/var"):
    try:
        u = shutil.disk_usage(name)
        disks[name] = {"total_bytes": u.total, "used_bytes": u.used, "free_bytes": u.free}
    except Exception as e:
        disks[name] = {"error": str(e)}

interfaces = {}
for p in sorted(Path("/sys/class/net").glob("*")):
    n=p.name
    interfaces[n]={"operstate":read_text(p/"operstate"),"carrier":read_text(p/"carrier"),
                   "speed_mbps":read_text(p/"speed")}
model = read_text("/proc/device-tree/model")
if model:
    model = model.replace("\x00","").strip()

result = {
    "captured_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "hostname": socket.gethostname(),
    "model": model,
    "os": platform.platform(),
    "kernel": platform.release(),
    "architecture": platform.machine(),
    "uptime_seconds": float((read_text("/proc/uptime") or "0").split()[0]),
    "loadavg": os.getloadavg() if hasattr(os, "getloadavg") else None,
    "memory_bytes": mem,
    "temperatures": temps,
    "disks": disks,
    "network_interfaces": interfaces,
    "network_counters": bytes_from_netdev(),
    "runner_service": command(["systemctl","show","actions.runner.jankoprtiska-byte-lietavska-lucka-monitor.h96-max-x3.service",
                               "--property=ActiveState,SubState,MainPID,ActiveEnterTimestamp","--no-pager"]),
    "monitor_timer": command(["systemctl","is-active","h96-monitor.timer"]),
    "monitor_service": command(["systemctl","is-active","h96-monitor.service"]),\n    "publisher_timer": command(["systemctl","is-active","h96-publish.timer"]),\n    "publisher_token_readable": Path("/etc/h96-monitor/github-token").is_file() and os.access("/etc/h96-monitor/github-token", os.R_OK),
    "sudo_noninteractive": command(["sudo","-n","true"]),
    "systemd_user_linger": command(["loginctl","show-user","github-runner","--property=Linger","--no-pager"]),
    "thermal_zones_raw": command(["sh","-c","for f in /sys/class/thermal/thermal_zone*/type; do echo \"$f: $(cat \"$f\")\"; done"]),
}
print(json.dumps(result, indent=2, ensure_ascii=False))
