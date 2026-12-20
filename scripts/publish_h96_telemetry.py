#!/usr/bin/env python3
"""Publish local H96 telemetry to GitHub using a dedicated fine-grained token."""
import base64, json, os, sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

OWNER="jankoprtiska-byte"; REPO="lietavska-lucka-monitor"; BRANCH="main"
API=f"https://api.github.com/repos/{OWNER}/{REPO}/contents"
STATE=Path(os.environ.get("H96_MONITOR_STATE_DIR","/var/lib/h96-monitor"))
TOKEN_FILE=Path(os.environ.get("H96_GITHUB_TOKEN_FILE","/etc/h96-monitor/github-token"))

def api(path, method="GET", payload=None, token=None):
    data=json.dumps(payload).encode() if payload is not None else None
    req=Request(f"{API}/{path}",data=data,method=method,headers={
      "Authorization":f"Bearer {token}","Accept":"application/vnd.github+json",
      "X-GitHub-Api-Version":"2022-11-28","User-Agent":"H96-telemetry-uploader"})
    try:
      with urlopen(req,timeout=20) as r: return json.loads(r.read().decode())
    except HTTPError as e:
      body=e.read().decode(errors="replace")
      if e.code==404 and method=="GET": return None
      raise RuntimeError(f"GitHub API HTTP {e.code}: {body[:500]}")

def put(path, content, message, token):
    current=api(path,token=token)
    payload={"message":message,"branch":BRANCH,
      "content":base64.b64encode(content.encode()).decode()}
    if current and current.get("sha"): payload["sha"]=current["sha"]
    api(path,"PUT",payload,token)

def main():
    if not TOKEN_FILE.is_file(): raise RuntimeError(f"Chýba token: {TOKEN_FILE}")
    token=TOKEN_FILE.read_text().strip()
    if not token: raise RuntimeError("GitHub token je prázdny")
    latest=STATE/"latest.json"
    if not latest.is_file(): raise RuntimeError("Chýba lokálne latest.json")
    item=json.loads(latest.read_text()); stamp=item.get("timestamp_utc")
    if not stamp: raise RuntimeError("Meranie nemá timestamp_utc")
    put("data/h96/latest.json",json.dumps(item,separators=(",",":"),ensure_ascii=False)+"\n",
      "chore(h96): update latest telemetry "+stamp,token)
    dt=datetime.fromisoformat(stamp.replace("Z","+00:00"))
    bucket=dt.replace(minute=(dt.minute//15)*15,second=0,microsecond=0)
    marker=STATE/"last_published_interval"; key=bucket.strftime("%Y-%m-%dT%H:%MZ")
    old=marker.read_text().strip() if marker.exists() else ""
    if key!=old:
      path="data/h96/metrics/"+dt.strftime("%Y-%m-%d")+".jsonl"
      current=api(path,token=token)
      prior=base64.b64decode(current["content"]).decode() if current else ""
      row=dict(item);row["sample_interval_utc"]=key
      line=json.dumps(row,separators=(",",":"),ensure_ascii=False)+"\n"
      if not prior.endswith(line): put(path,prior+line,"chore(h96): archive telemetry "+key,token)
      marker.write_text(key+"\n")
    print(json.dumps({"ok":True,"timestamp_utc":stamp,"archive_interval":key}))
if __name__=="__main__":
    try: main()
    except Exception as e:
      print(json.dumps({"ok":False,"error":str(e)}),file=sys.stderr);sys.exit(1)
