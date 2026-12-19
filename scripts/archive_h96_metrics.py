#!/usr/bin/env python3
"""Export one latest sample per UTC hour from local H96 history into the repository."""
import json, os
from datetime import datetime, timezone
from pathlib import Path

state=Path(os.environ.get("H96_MONITOR_STATE_DIR","/var/lib/h96-monitor"))
out=Path("data/h96/metrics")
out.mkdir(parents=True,exist_ok=True)
buckets={}
for src in sorted(state.glob("20??-??-??.jsonl")):
    for line in src.read_text(errors="replace").splitlines():
        try: item=json.loads(line); dt=datetime.fromisoformat(item["timestamp_utc"].replace("Z","+00:00"))
        except Exception: continue
        key=dt.strftime("%Y-%m-%dT%H:00Z")
        if key not in buckets or item["timestamp_utc"]>buckets[key]["timestamp_utc"]:
            buckets[key]=item
added=0
for hour,item in sorted(buckets.items()):
    day=hour[:10]; target=out/(day+".jsonl")
    existing=set()
    if target.exists():
        for line in target.read_text(errors="replace").splitlines():
            try: existing.add(json.loads(line).get("sample_hour_utc"))
            except Exception: pass
    if hour in existing: continue
    record=dict(item); record["sample_hour_utc"]=hour
    with target.open("a",encoding="utf-8") as f:
        f.write(json.dumps(record,separators=(",",":"),ensure_ascii=False)+"\n")
    added+=1
print(json.dumps({"local_hour_buckets":len(buckets),"new_hourly_samples":added,"output":str(out)}))
