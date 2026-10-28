"""Collect a sanitized, read-only DormVPN snapshot.

Run locally with the existing SSH key. Future server deployment may run the
same collector under a restricted service account; it never needs AWS keys.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
PRIVATE = ROOT / "private"
SNAPSHOT = PRIVATE / "dashboard-live.json"
HISTORY = PRIVATE / "dashboard-net-history.json"
AWS_CACHE = PRIVATE / "dashboard-aws-cache.json"
SERVER = os.environ.get("DORMVPN_SERVER_IP", "")
GIB = 1024**3
APPROVED_AUTH_SHA256 = os.environ.get("DORMVPN_AUTH_SHA256", "EXAMPLE_NOT_A_REAL_HASH")

REMOTE = r'''import datetime, hashlib, json, os, shutil, subprocess, time
from hiddifypanel import create_app
def cpu():
 def read():
  n=[int(x) for x in open('/proc/stat').readline().split()[1:]]
  return sum(n), n[3]+n[4]
 total1,idle1=read(); time.sleep(0.3); total2,idle2=read()
 return round(100*(1-(idle2-idle1)/(total2-total1)),1) if total2>total1 else None
def mem():
 d={}
 for line in open('/proc/meminfo'):
  k,v=line.split(':',1); d[k]=int(v.strip().split()[0])
 return round(100*(1-d['MemAvailable']/d['MemTotal']),1)
def iface():
 for line in open('/proc/net/route').readlines()[1:]:
  parts=line.split()
  if len(parts)>1 and parts[1]=='00000000': return parts[0]
 raise RuntimeError('No default network interface')
def net(name):
 for line in open('/proc/net/dev').readlines()[2:]:
  if line.split(':',1)[0].strip()==name:
   n=[int(x) for x in line.split(':',1)[1].split()]
   return {'rx_bytes':n[0],'tx_bytes':n[8]}
 raise RuntimeError('Interface missing')
def service(name):
 p=subprocess.run(['systemctl','is-active',name],capture_output=True,text=True,timeout=3)
 return p.stdout.strip()=='active'
app=create_app(app_mode='cli')
with app.app_context():
 from hiddifypanel.models import User
 now=datetime.datetime.now(datetime.timezone.utc)
 rows=[]
 for name in ('Dorm-01','Dorm-02','Dorm-03','Dorm-04'):
  matches=[u for u in User.query.all() if u.name==name and not u.deleted]
  if len(matches)!=1: raise RuntimeError('Expected one '+name)
  u=matches[0]
  reset=(u.start_date+datetime.timedelta(days=30)).isoformat() if u.start_date and str(u.mode)=='monthly' else None
  expires=(u.start_date+datetime.timedelta(days=u.package_days)).isoformat() if u.start_date and u.package_days else None
  rows.append({'name':name,'enabled':bool(u.enable),'active':bool(u.is_active),
    'used_bytes':int(u.current_usage or 0),'limit_bytes':int(u.usage_limit or 0),
    'reset_at':reset,'expires_at':expires})
 disk=shutil.disk_usage('/')
 data={'sampled_at':now.isoformat(),'cpu_pct':cpu(),'memory_pct':mem(),
  'disk_pct':round(100*disk.used/disk.total,1),'disk_free_gib':round(disk.free/1024**3,2),
  'hiddify_active':service('hiddify-panel') and service('hiddify-core') and service('hiddify-haproxy'),
  'interface':iface(),'users':rows}
 auth='/opt/hiddify-manager/.venv313/lib/python3.13/site-packages/hiddifypanel/auth.py'
 try:
  data['admin_auth_sha256']=hashlib.sha256(open(auth,'rb').read()).hexdigest()
 except OSError:
  data['admin_auth_sha256']=None
 try:
  data['admin_auth_probe']=json.load(open('/opt/dormvpn/private/security-verification.json'))
 except (OSError,ValueError):
  data['admin_auth_probe']=None
 try:
  import importlib.metadata as metadata
  data['hiddify_version']=metadata.version('hiddifypanel')
 except Exception:
  data['hiddify_version']=None
 data.update(net(data['interface']))
 print('DORMVPN_SNAPSHOT_JSON='+json.dumps(data,separators=(',',':')))
'''


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def atomic_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, separators=(",", ":"))
    os.replace(temp, path)


def read_json(path: Path, fallback: object):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return fallback


def parse_source_at(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return result.replace(tzinfo=timezone.utc) if result.tzinfo is None else result
    except ValueError:
        return None


def select_newest_aws(cache: object, previous: object) -> dict:
    """Never let an older or lower-issued snapshot replace verified AWS data."""
    cache = cache if isinstance(cache, dict) else {}
    previous = previous if isinstance(previous, dict) else {}
    new_at = parse_source_at(cache.get("source_at"))
    old_at = parse_source_at(previous.get("source_at"))
    if old_at and (not new_at or new_at < old_at):
        return previous
    old_issued = previous.get("issued_usd")
    new_issued = cache.get("issued_usd")
    if (isinstance(old_issued, (int, float)) and isinstance(new_issued, (int, float))
            and new_issued < old_issued):
        return previous
    if new_at == old_at and cache.get("auth_state") == "expired":
        return cache
    return cache if new_at else previous


def classify_admin_auth(live: dict, checked: datetime) -> dict:
    """Classify file integrity separately from a recent live authentication probe."""
    digest = live.get("admin_auth_sha256")
    probe = live.get("admin_auth_probe")
    if not digest:
        return {"status": "check-failed", "verified_at": None}
    if digest != APPROVED_AUTH_SHA256:
        return {"status": "file-changed", "verified_at": None}
    if not isinstance(probe, dict) or probe.get("auth_sha256") != digest:
        return {"status": "unverified", "verified_at": None}
    required = ("anonymous_blocked", "wrong_password_blocked", "empty_password_blocked",
                "uuid_empty_basic_blocked", "bare_admin_api_key_blocked",
                "correct_password_works", "session_api_key_works")
    if not all(probe.get(key) is True for key in required):
        return {"status": "check-failed", "verified_at": probe.get("verified_at")}
    verified_at = parse_source_at(probe.get("verified_at"))
    if not verified_at or verified_at > checked + timedelta(minutes=5):
        return {"status": "check-failed", "verified_at": probe.get("verified_at")}
    if checked - verified_at > timedelta(days=7):
        return {"status": "stale", "verified_at": probe.get("verified_at")}
    return {"status": "verified", "verified_at": probe.get("verified_at")}


def remote_sample() -> dict:
    key = Path(os.environ.get("DORMVPN_SSH_KEY_PATH", str(PRIVATE / "ssh-key")))
    known = Path(os.environ.get("DORMVPN_KNOWN_HOSTS_PATH", str(PRIVATE / "known_hosts")))
    command = ["ssh", "-i", str(key), "-o", "BatchMode=yes", "-o", "ConnectTimeout=7",
               "-o", "StrictHostKeyChecking=yes", "-o", f"UserKnownHostsFile={known}",
               os.environ.get("DORMVPN_SSH_USER", "ubuntu") + f"@{SERVER}",
               "cd /opt/hiddify-manager && sudo -n /opt/hiddify-manager/.venv313/bin/python -"]
    run = subprocess.run(command, input=REMOTE.encode(), capture_output=True, timeout=15)
    if run.returncode:
        raise RuntimeError(f"SSH collector exited {run.returncode}")
    lines = [line for line in run.stdout.decode(errors="replace").splitlines()
             if line.startswith("DORMVPN_SNAPSHOT_JSON=")]
    if len(lines) != 1:
        raise RuntimeError("Collector returned no unique sanitized snapshot")
    return json.loads(lines[0].split("=", 1)[1])


def local_sample() -> dict:
    """For an approved server-side installation; requires local panel DB access."""
    command = ["/opt/hiddify-manager/.venv313/bin/python", "-"]
    run = subprocess.run(command, input=REMOTE.encode(), capture_output=True,
                         cwd="/opt/hiddify-manager", timeout=15)
    if run.returncode:
        raise RuntimeError(f"Local collector exited {run.returncode}")
    lines = [line for line in run.stdout.decode(errors="replace").splitlines()
             if line.startswith("DORMVPN_SNAPSHOT_JSON=")]
    if len(lines) != 1:
        raise RuntimeError("Local collector returned no unique sanitized snapshot")
    return json.loads(lines[0].split("=", 1)[1])


def window_rate(samples: list[dict], seconds: int) -> dict | None:
    if len(samples) < 2:
        return None
    newest = samples[-1]
    eligible = [s for s in samples[:-1]
                if seconds * 0.75 <= newest["epoch"] - s["epoch"] <= seconds * 1.5]
    if not eligible:
        return None
    old = min(eligible, key=lambda s: abs(newest["epoch"] - s["epoch"] - seconds))
    elapsed = newest["epoch"] - old["epoch"]
    if elapsed <= 0 or newest["rx"] < old["rx"] or newest["tx"] < old["tx"]:
        return None
    return {"down_mbps": round((newest["rx"] - old["rx"]) * 8 / elapsed / 1e6, 3),
            "up_mbps": round((newest["tx"] - old["tx"]) * 8 / elapsed / 1e6, 3),
            "sample_seconds": round(elapsed)}


def counter_delta(previous: int | None, current: int) -> int:
    """Estimate newly observed bytes, allowing an EC2 or Hiddify counter reset."""
    if previous is None:
        return 0
    return current - previous if current >= previous else current


def usage_rollup(history: dict, users: list[dict], rx: int, tx: int,
                 checked: datetime) -> tuple[dict, list[dict], dict]:
    """Accumulate only bytes seen between samples; never claim full AWS billing usage."""
    day = checked.astimezone(timezone(timedelta(hours=8))).date().isoformat()
    month = day[:7]
    old = history.get("usage_v2", {}) if isinstance(history, dict) else {}
    if not isinstance(old, dict):
        old = {}
    last_users = old.get("last_users", {}) if isinstance(old.get("last_users"), dict) else {}
    day_bytes = old.get("day_bytes", {}) if old.get("day") == day else {}
    month_bytes = old.get("month_bytes", {}) if old.get("month") == month else {}
    day_bytes = day_bytes if isinstance(day_bytes, dict) else {}
    month_bytes = month_bytes if isinstance(month_bytes, dict) else {}
    rendered = []
    new_last = {}
    for source in users:
        user = dict(source)
        name = user["name"]
        used = max(0, int(user.pop("used_bytes")))
        limit = max(0, int(user.pop("limit_bytes")))
        previous = last_users.get(name)
        delta = counter_delta(int(previous) if previous is not None else None, used)
        day_bytes[name] = int(day_bytes.get(name, 0)) + delta
        month_bytes[name] = int(month_bytes.get(name, 0)) + delta
        new_last[name] = used
        user.update({"used_gib": round(used / GIB, 3), "limit_gib": round(limit / GIB, 3),
                     "remaining_gib": round(max(0, limit - used) / GIB, 3),
                     "today_gib": round(day_bytes[name] / GIB, 3),
                     "month_gib": round(month_bytes[name] / GIB, 3),
                     "usage_basis": "observed-between-samples"})
        rendered.append(user)

    net_old = old.get("network", {}) if isinstance(old.get("network"), dict) else {}
    net_day = net_old.get("day_bytes", {}) if net_old.get("day") == day else {}
    net_month = net_old.get("month_bytes", {}) if net_old.get("month") == month else {}
    net_day = net_day if isinstance(net_day, dict) else {}
    net_month = net_month if isinstance(net_month, dict) else {}
    for direction, current in (("rx", rx), ("tx", tx)):
        previous = net_old.get("last_" + direction)
        delta = counter_delta(int(previous) if previous is not None else None, int(current))
        net_day[direction] = int(net_day.get(direction, 0)) + delta
        net_month[direction] = int(net_month.get(direction, 0)) + delta
    network = {"today_out_gib": round(net_day["tx"] / GIB, 3),
               "month_out_gib": round(net_month["tx"] / GIB, 3),
               "month_in_gib": round(net_month["rx"] / GIB, 3),
               "user_today_gib": round(sum(day_bytes.values()) / GIB, 3),
               "user_month_gib": round(sum(month_bytes.values()) / GIB, 3),
               "basis": "since-first-sample-in-period"}
    state = {"day": day, "month": month, "last_users": new_last,
             "day_bytes": day_bytes, "month_bytes": month_bytes,
             "network": {"day": day, "month": month, "last_rx": int(rx), "last_tx": int(tx),
                         "day_bytes": net_day, "month_bytes": net_month}}
    return state, rendered, network


def collect_once(source=remote_sample) -> dict:
    checked = utc_now()
    previous = read_json(SNAPSHOT, {})
    try:
        live = source()
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        if not isinstance(previous, dict):
            previous = {}
        previous["checked_at"] = checked.isoformat()
        previous["collector_status"] = "unreachable"
        previous["collector_error"] = type(exc).__name__
        previous["aws"] = select_newest_aws(
            read_json(AWS_CACHE, {}), previous.get("aws"))
        atomic_json(SNAPSHOT, previous)
        return previous

    history = read_json(HISTORY, {"samples": []})
    samples = history.get("samples", []) if isinstance(history, dict) else []
    samples = [s for s in samples if isinstance(s, dict) and checked.timestamp() - s.get("epoch", 0) < 3600]
    samples.append({"epoch": checked.timestamp(), "rx": live["rx_bytes"], "tx": live["tx_bytes"]})
    usage_state, users, network = usage_rollup(history, live["users"],
                                                live["rx_bytes"], live["tx_bytes"], checked)
    atomic_json(HISTORY, {"samples": samples, "usage_v2": usage_state})
    aws = select_newest_aws(read_json(AWS_CACHE, {}), previous.get("aws"))
    auth_check = classify_admin_auth(live, checked)
    alerts = []
    if not live["hiddify_active"]:
        alerts.append({"level": "critical", "text": "Hiddify 服务异常"})
    if auth_check["status"] == "verified":
        alerts.append({"level": "ok", "category": "resolved", "text": "管理员认证绕过检查通过；公网管理入口仍需隔离"})
    elif auth_check["status"] in ("file-changed", "check-failed"):
        alerts.append({"level": "critical", "category": "check-failed", "text": "管理员认证检查失败或文件变化；保护状态未确认"})
    else:
        alerts.append({"level": "warning", "category": "data-stale", "text": "管理员认证验证记录缺失或过期；需要复核"})
    alerts.append({"level": "warning", "category": "pending", "text": "管理员 API-Key 认证绕过已单独检查；公网管理路由私有隔离尚未完成"})
    if live["disk_pct"] >= 85:
        alerts.append({"level": "warning", "text": "磁盘使用超过 85%"})
    for user in users:
        if user["limit_gib"] > 0:
            pct = user["used_gib"] / user["limit_gib"] * 100
            for threshold in (90, 75, 50):
                if pct >= threshold:
                    alerts.append({"level": "warning" if threshold < 90 else "critical",
                                   "text": f"{user['name']} 已使用配额 {pct:.0f}%"})
                    break
    for threshold in (80, 60, 40):
        if network["month_out_gib"] >= threshold:
            alerts.append({"level": "critical" if threshold >= 80 else "warning",
                           "text": f"本月监控以来服务器上行已达 {threshold} GiB；并非 AWS 计费出站"})
            break
    if isinstance(aws.get("remaining_usd"), (int, float)):
        for threshold in (20, 40, 60):
            if aws["remaining_usd"] <= threshold:
                alerts.append({"level": "critical" if threshold <= 20 else "warning",
                               "text": f"上次核实的 Credits 余额已降至 ${threshold} 或以下；核对账单与撤收"})
                break
    try:
        source_time = parse_source_at(aws["source_at"])
        if source_time is None:
            raise ValueError("no valid AWS verification time")
        if checked - source_time > timedelta(days=1):
            alerts.append({"level": "warning", "category": "data-stale", "text": "AWS Credits 快照超过 24 小时，不能当作当前余额"})
    except (KeyError, TypeError, ValueError):
        alerts.append({"level": "warning", "category": "data-stale", "text": "AWS Credits 尚未完成本次核实"})
    try:
        expires = datetime.fromisoformat(aws["expires_at"].replace("Z", "+00:00"))
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if expires - checked <= timedelta(days=30):
            alerts.append({"level": "critical", "text": "Credits 到期不足 30 天或已到期；执行人工撤收检查"})
    except (KeyError, TypeError, ValueError):
        pass
    five_minute = window_rate(samples, 300)
    # 2 GiB/hour sustained equals about 4.77 Mbit/s. This is aggregate
    # interface traffic, an early warning only, not an AWS billing figure.
    if five_minute and (five_minute["down_mbps"] + five_minute["up_mbps"]) > (2 * GIB * 8 / 3600 / 1e6):
        alerts.append({"level": "warning", "text": "近五分钟网卡吞吐偏高（约超过 2 GiB/小时）"})
    result = {"schema": 1, "checked_at": checked.isoformat(), "collector_status": "ok",
              "server": {"sampled_at": live["sampled_at"], "status": "online" if live["hiddify_active"] else "degraded",
                         "eip": SERVER, "cpu_pct": live["cpu_pct"], "memory_pct": live["memory_pct"],
                         "disk_pct": live["disk_pct"], "disk_free_gib": live["disk_free_gib"],
                         "hiddify_active": live["hiddify_active"]},
              "traffic": {"sampled_at": live["sampled_at"], "aggregate": network,
                          "1m": window_rate(samples, 60), "5m": window_rate(samples, 300),
                          "30m": window_rate(samples, 1800)},
              "users": users, "aws": aws, "alerts": alerts,
              "security": {"hiddify_version": live.get("hiddify_version"),
                           "admin_auth_check": auth_check["status"],
                           "admin_auth_verified_at": auth_check.get("verified_at"),
                           "admin_api_key_bypass_blocked": auth_check["status"] == "verified",
                           "admin_api_key_isolated": False}}
    atomic_json(SNAPSHOT, result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--loop", type=int, metavar="SECONDS", help="repeat at 30 seconds or slower")
    parser.add_argument("--local", action="store_true", help="collect on the EC2 host after approved deployment")
    args = parser.parse_args()
    if args.loop is not None and args.loop < 30:
        parser.error("sampling interval must be at least 30 seconds")
    while True:
        result = collect_once(local_sample if args.local else remote_sample)
        print(f"collector={result.get('collector_status')} checked_at={result.get('checked_at')}", flush=True)
        if args.loop is None:
            break
        time.sleep(args.loop)
    return 0


if __name__ == "__main__":
    sys.exit(main())
