#!/usr/bin/env python3
"""Build a privacy-filtered, static H96 dashboard data payload."""
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path

root=Path("data/h96/metrics")
cutoff=datetime.now(timezone.utc)-timedelta(days=30)
samples=[]
if root.exists():
    for path in sorted(root.glob("20??-??-??.jsonl")):
        for line in path.read_text(errors="replace").splitlines():
            try:
                item=json.loads(line)
                dt=datetime.fromisoformat(item["timestamp_utc"].replace("Z","+00:00"))
                if dt>=cutoff:
                    samples.append(item)
            except Exception: pass
samples.sort(key=lambda x:x.get("timestamp_utc",""))
latest=samples[-1] if samples else None
out=Path("site/h96")
out.mkdir(parents=True,exist_ok=True)
live_path=out/"live"/"h96-latest-metrics.json"
if live_path.exists():
    try:
        live=json.loads(live_path.read_text())
        if live.get("timestamp_utc"):
            samples=[x for x in samples if x.get("timestamp_utc")!=live["timestamp_utc"]]
            samples.append(live)
            samples.sort(key=lambda x:x.get("timestamp_utc",""))
            # The live collector may lag behind the archived history. Always
            # publish the newest timestamp, regardless of which source supplied it.
            latest=samples[-1] if samples else None
    except Exception:
        pass
    finally:
        import shutil
        shutil.rmtree(out/"live",ignore_errors=True)
(out/"history.json").write_text(json.dumps({"generated_at_utc":datetime.now(timezone.utc).isoformat(),
                                             "samples":samples},separators=(",",":"))+"\n")
(out/"latest-metrics.json").write_text(json.dumps(latest or {},separators=(",",":"))+"\n")
print(json.dumps({"samples":len(samples),"latest_timestamp":latest.get("timestamp_utc") if latest else None}))
