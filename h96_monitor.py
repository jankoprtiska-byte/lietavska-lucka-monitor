#!/usr/bin/env python3
"""Low-overhead H96 telemetry collector. No network calls; standard library only."""
import json, os, platform, shutil, socket, subprocess, time
from datetime import datetime, timezone, timedelta\nfrom zoneinfo import ZoneInfo
from pathlib import Path

STATE = Path(os.environ.get("H96_MONITOR_STATE_DIR", "/var/lib/h96-monitor"))
KEEP_DAYS = int(os.environ.get("H96_MONITOR_KEEP_DAYS", "30"))

def read(path):
    try: return Path(path).read_text(errors="replace").strip()
    except Exception: return None

def run(args):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=3)
        return p.stdout.strip() if p.returncode == 0 else None
    except Exception: return None

def temperatures():
    values=[]
    for p in sorted(Path("/sys/class/thermal").glob("thermal_zone*/temp")):
        try:
            n=float(read(p))
            if n>1000: n/=1000
            values.append({"zone":p.parent.name,"type":read(p.parent/"type"),"celsius":round(n,1)})
        except (TypeError,ValueError): pass
    return values

def memory():
    out={}
    for line in (read("/proc/meminfo") or "").splitlines():
        bits=line.split()
        if len(bits)>=2 and bits[0].rstrip(":") in ("MemTotal","MemAvailable","SwapTotal","SwapFree"):
            out[bits[0].rstrip(":")]=int(bits[1])*1024
    return out

def network():
    out={}
    for line in (read("/proc/net/dev") or "").splitlines()[2:]:
        if ":" not in line: continue
        name, raw=line.split(":",1); f=raw.split()
        if len(f)>=9 and name.strip()!="lo":
            out[name.strip()]={"rx_bytes":int(f[0]),"tx_bytes":int(f[8])}
    return out

def cpu_counters():
    parts=(read("/proc/stat") or "").splitlines()[0].split()
    vals=[int(x) for x in parts[1:]]
    return {"total":sum(vals),"idle":vals[3]+(vals[4] if len(vals)>4 else 0)}

def disk():
    try:
        u=shutil.disk_usage("/")
        return {"total_bytes":u.total,"used_bytes":u.used,"free_bytes":u.free,
                "used_percent":round(100*u.used/u.total,1) if u.total else None}
    except Exception: return {}

def main():
    STATE.mkdir(parents=True,exist_ok=True)
    now=datetime.now(timezone.utc)
    stamp=now.isoformat(timespec="seconds").replace("+00:00","Z")
    prev={}
    try: prev=json.loads((STATE/"previous.json").read_text())
    except Exception: pass
    cpu=cpu_counters()
    cpu_pct=None
    if prev.get("cpu"):
        dt=cpu["total"]-prev["cpu"].get("total",cpu["total"])
        di=cpu["idle"]-prev["cpu"].get("idle",cpu["idle"])
        if dt>0: cpu_pct=round(max(0,min(100,100*(dt-di)/dt)),1)
    net=network()
    rates={}
    elapsed=max(1,now.timestamp()-prev.get("epoch",now.timestamp()))
    for name,c in net.items():
        old=prev.get("network",{}).get(name,{})
        rates[name]={
            "rx_bytes_per_sec":round(max(0,c["rx_bytes"]-old.get("rx_bytes",c["rx_bytes"]))/elapsed,1),
            "tx_bytes_per_sec":round(max(0,c["tx_bytes"]-old.get("tx_bytes",c["tx_bytes"]))/elapsed,1)}
    model=read("/proc/device-tree/model")
    if model: model=model.replace("\x00","").strip()
    freq=read("/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq")
    try: freq=int(freq)*1000 if freq else None
    except ValueError: freq=None
    cron_service=run(["systemctl","is-active","cron"]) or "unknown"
    system_timers=[]
    try:
        listed=subprocess.run(["systemctl","list-units","--type=timer","--all","--no-legend","--plain","--no-pager"],
                              capture_output=True,text=True,timeout=4)
        if listed.returncode==0:
            for line in listed.stdout.splitlines():
                bits=line.split()
                if not bits or not bits[0].endswith(".timer"): continue
                unit=bits[0]
                props=subprocess.run(["systemctl","show",unit,
                    "--property=ActiveState,Unit,NextElapseUSecRealtime,NextElapseUSecMonotonic,LastTriggerUSec"],
                    capture_output=True,text=True,timeout=2)
                if props.returncode!=0: continue
                values={}
                for item in props.stdout.splitlines():
                    if "=" in item:
                        k,v=item.split("=",1); values[k]=v
                next_value=values.get("NextElapseUSecRealtime","")
                if next_value:
                    try:
                        parsed=datetime.strptime(next_value[:23],"%a %Y-%m-%d %H:%M:%S").replace(tzinfo=ZoneInfo("Europe/Bratislava"))
                        next_value=parsed.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
                    except Exception: pass
                if not next_value:
                    # Monotonic timers expose a remaining duration, not a wall-clock date.
                    raw=values.get("NextElapseUSecMonotonic","")
                    if raw:
                        import re
                        matches=re.findall(r"(\d+(?:\.\d+)?)\s*(d|h|min|s)",raw)
                        factors={"d":86400,"h":3600,"min":60,"s":1}
                        seconds=sum(float(n)*factors[u] for n,u in matches)
                        if matches:
                            next_value=(datetime.now(timezone.utc)+timedelta(seconds=seconds)).isoformat(timespec="seconds").replace("+00:00","Z")
                last_value=values.get("LastTriggerUSec","")
                if last_value:
                    try:
                        parsed=datetime.strptime(last_value[:23],"%a %Y-%m-%d %H:%M:%S").replace(tzinfo=ZoneInfo("Europe/Bratislava"))
                        last_value=parsed.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
                    except Exception: pass
                system_timers.append({
                    "name":unit,
                    "state":values.get("ActiveState","unknown"),
                    "service":values.get("Unit",""),
                    "next":next_value,
                    "last":last_value
                })
    except Exception: pass
    cron_info={"journal_access":"unavailable","last_kodi_backup_start_utc":None,"last_kodi_backup_command":None}
    try:
        jp=subprocess.run(["journalctl","-t","CRON","-n","300","--no-pager","-o","json"],
                          capture_output=True,text=True,timeout=4)
        if jp.returncode==0:
            cron_info["journal_access"]="available"
            for line in jp.stdout.splitlines():
                try: entry=json.loads(line)
                except Exception: continue
                message=entry.get("MESSAGE","")
                if "favourites.xml" in message or ("scp" in message and "192.168.18.70" in message):
                    raw=entry.get("__REALTIME_TIMESTAMP")
                    if raw:
                        cron_info["last_kodi_backup_start_utc"]=datetime.fromtimestamp(
                            int(raw)/1000000,timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
                    cron_info["last_kodi_backup_command"]=message
    except Exception: pass
    runner=run(["systemctl","show","actions.runner.jankoprtiska-byte-lietavska-lucka-monitor.h96-max-x3.service",
                "--property=ActiveState,SubState,MainPID","--no-pager"]) or ""
    result={
      "timestamp_utc":stamp,"hostname":socket.gethostname(),"model":model,
      "kernel":platform.release(),"architecture":platform.machine(),
      "uptime_seconds":round(float((read("/proc/uptime") or "0").split()[0])),
      "loadavg":[round(x,2) for x in os.getloadavg()],
      "cpu_usage_percent":cpu_pct,"cpu_frequency_hz":freq,
      "temperatures":temperatures(),"memory_bytes":memory(),"disk_root":disk(),
      "network_counters":net,"network_rates":rates,
      "runner_service":runner,
      "cron_service":cron_service,\n      "system_timers":system_timers,
      "cron_info":cron_info,
      "monitor_timer":run(["systemctl","is-active","h96-monitor.timer"]) or "not-installed",
      "monitor_service":(run(["systemctl","show","h96-monitor.service","--property=LoadState,ActiveState,SubState","--no-pager"]) or "not-installed")
    }
    day=now.strftime("%Y-%m-%d")
    with (STATE/(day+".jsonl")).open("a",encoding="utf-8") as f:
        f.write(json.dumps(result,separators=(",",":"),ensure_ascii=False)+"\n")
    (STATE/"latest.json").write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
    (STATE/"previous.json").write_text(json.dumps({"epoch":now.timestamp(),"cpu":cpu,"network":net}))
    cutoff=now-timedelta(days=KEEP_DAYS)
    for p in STATE.glob("20??-??-??.jsonl"):
        try:
            if datetime.strptime(p.stem,"%Y-%m-%d").replace(tzinfo=timezone.utc)<cutoff: p.unlink()
        except ValueError: pass
    print(json.dumps({"timestamp_utc":stamp,"temperature_zones":len(result["temperatures"]),
                      "network_interfaces":list(net),"cpu_usage_percent":cpu_pct}))
if __name__=="__main__": main()
