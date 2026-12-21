#!/bin/bash
# Root cron wrapper: Kodi favourites backup with a machine-readable status.
set -u
STATUS="/var/lib/h96-monitor/cron-status.json"
DEST="/root/kody"
mkdir -p "$DEST" /var/lib/h96-monitor
START="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
TMP="$(mktemp)"
scp -q root@192.168.18.70:/storage/.kodi/userdata/favourites.xml "$DEST/favourites-$(date +%F).xml" 2>"$TMP"
RC=$?
FINISH="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
MSG="$(cat "$TMP")"
rm -f "$TMP"
python3 - "$STATUS" "$START" "$FINISH" "$RC" "$MSG" <<'PY'
import json,sys
path,start,finish,rc,msg=sys.argv[1:]
data={"schedule":"0 20 * * *","description":"Denná záloha Kodi favourites.xml z 192.168.18.70","last_run_utc":start,"finished_utc":finish,"exit_code":int(rc),"status":"success" if int(rc)==0 else "error","message":msg.strip()[:500]}
with open(path,"w",encoding="utf-8") as f: json.dump(data,f,ensure_ascii=False)
PY
chmod 644 "$STATUS"
exit "$RC"
