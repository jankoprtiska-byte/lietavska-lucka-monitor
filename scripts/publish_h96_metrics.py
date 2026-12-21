#!/usr/bin/env python3
"""Publish the latest H96 telemetry sample to the h96-data branch."""
import json
import os
import subprocess
import tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path

REPO = "https://github.com/jankoprtiska-byte/lietavska-lucka-monitor.git"
BRANCH = "h96-data"
SOURCE = Path("/var/lib/h96-monitor/latest.json")
KEEP_DAYS = 90

def run(args, cwd=None):
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    result = subprocess.run(args, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or f"Príkaz zlyhal: {' '.join(args)}")
    return result

def parse_time(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)

def main():
    if not SOURCE.is_file() or SOURCE.stat().st_size == 0:
        raise SystemExit("Lokálne meranie latest.json chýba.")
    sample = json.loads(SOURCE.read_text(encoding="utf-8"))
    stamp = sample.get("timestamp_utc")
    if not stamp:
        raise SystemExit("Meranie neobsahuje timestamp_utc.")
    now = datetime.now(timezone.utc)
    age = (now - parse_time(stamp)).total_seconds()
    if age < -60 or age > 15 * 60:
        raise SystemExit(f"Meranie je neaktuálne ({age / 60:.1f} min); publikovanie preskočené.")

    with tempfile.TemporaryDirectory(prefix="h96-publish-") as tmp:
        run(["git", "clone", "--quiet", "--depth", "1", "--branch", BRANCH, REPO, tmp])
        path = Path(tmp) / "measurements.json"
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        samples = data.get("samples", [])
        by_stamp = {x.get("timestamp_utc"): x for x in samples if x.get("timestamp_utc")}
        if stamp in by_stamp:
            print(f"Meranie {stamp} už je publikované.")
            return
        by_stamp[stamp] = sample
        cutoff = now - timedelta(days=KEEP_DAYS)
        kept = []
        for item in by_stamp.values():
            try:
                if parse_time(item["timestamp_utc"]) >= cutoff:
                    kept.append(item)
            except Exception:
                continue
        kept.sort(key=lambda x: x["timestamp_utc"])
        if not kept:
            raise SystemExit("Po aktualizácii nezostali platné vzorky.")
        output = {
            "device": "H96 Max X3",
            "retention_days": KEEP_DAYS,
            "updated_at_utc": now.isoformat(timespec="seconds").replace("+00:00", "Z"),
            "latest": kept[-1],
            "samples": kept,
        }
        path.write_text(json.dumps(output, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        run(["git", "add", "measurements.json"], cwd=tmp)
        run(["git", "-c", "user.name=H96 telemetry", "-c", "user.email=h96-telemetry@users.noreply.github.com",
             "commit", "-m", f"H96 telemetry {stamp}"], cwd=tmp)
        run(["git", "push", "--quiet", "origin", "HEAD:" + BRANCH], cwd=tmp)
        print(json.dumps({"published": stamp, "samples": len(kept), "age_minutes": round(age / 60, 1)}))

if __name__ == "__main__":
    main()
