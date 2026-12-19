#!/usr/bin/env python3
"""Export the newest local H96 sample in each UTC 15-minute interval."""
import json, os
from datetime import datetime, timezone
from pathlib import Path

state=Path(os.environ.get("H96_MONITOR_STATE_DIR","/var/lib/h96-monitor"))
out=Path("data/h96/metrics")
out.mkdir(parents=True,exist_ok=True)
buckets={}
for src in sorted(state.glob("20??-??-??.jsonl")):
    for line in src.read_text(errors="replace").splitlines():
        try:
            item=json.loads(line)
            dt=datetime.fromisoformat(item["timestamp_utc"].replace("Z","+00:00"))
        except Exception:
            continue
        minute=(dt.minute//15)*15
        key=dt.strftime("%Y-%m-%dT%H:")+f"{minute:02d}Z"
        if key not in buckets or item["timestamp_utc"]>buckets[key]["timestamp_utc"]:
            buckets[key]=item

added=0
for interval,item in sorted(buckets.items()):
    day=interval[:10]
    target=out/(day+".jsonl")
    existing=set()
    if target.exists():
        for line in target.read_text(errors="replace").splitlines():
            try:
                row=json.loads(line)
                # Retain compatibility with the earlier hourly archive format.
                existing.add(row.get("sample_interval_utc") or row.get("sample_hour_utc"))
            except Exception:
                pass
    if interval in existing:
        continue
    record=dict(item)
    record["sample_interval_utc"]=interval
    with target.open("a",encoding="utf-8") as f:
        f.write(json.dumps(record,separators=(",",":"),ensure_ascii=False)+"\n")
    added+=1

print(json.dumps({"local_15min_buckets":len(buckets),"new_15min_samples":added,"output":str(out)}))
