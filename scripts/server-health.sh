#!/usr/bin/env bash
# 只读健康报告，不自动重启服务。
# shellcheck disable=SC2015
# say() 始终返回成功，以下 A && say || say 分支不会误入。
set -u
pass=0; warn=0; fail=0
say() { local level=$1; shift; printf '%s %s\n' "$level" "$*"; case "$level" in PASS) pass=$((pass+1));; WARN) warn=$((warn+1));; FAIL) fail=$((fail+1));; esac; }
have() { command -v "$1" >/dev/null 2>&1; }
if have hiddify; then
  say PASS '发现 hiddify 管理命令'
  say WARN '服务名称因版本而异；请对照 hiddify status 和官方面板检查，不在报告中输出管理链接'
else say FAIL '未发现 hiddify 命令'; fi
if have systemctl; then
  units=$(systemctl list-units --all --type=service --no-legend --no-pager 2>/dev/null | awk 'tolower($1) ~ /hiddify|xray|sing-box|nginx/ {print $1" "$3" "$4}')
  [[ -n $units ]] && { while IFS= read -r line; do say WARN "相关服务：$line"; done <<< "$units"; } || say WARN '未找到常见 Hiddify 相关 systemd 服务'
fi
if have ss; then
  for port in 80 443; do
    ss -H -ltn "( sport = :$port )" 2>/dev/null | grep -q . && say PASS "TCP $port 正在监听" || say FAIL "TCP $port 未监听"
  done
else say WARN '无法检查监听端口'; fi
if have pgrep; then
  pgrep -f 'hiddify|xray|sing-box' >/dev/null && say PASS '发现相关进程' || say WARN '未发现常见相关进程，需按当前版本检查'
fi
if [[ -r /proc/meminfo ]]; then
  avail=$(awk '/^MemAvailable:/{print $2}' /proc/meminfo)
  [[ $avail =~ ^[0-9]+$ ]] && { (( avail >= 262144 )) && say PASS "可用内存：$((avail/1024)) MiB" || say FAIL "可用内存低于 256 MiB：$((avail/1024)) MiB"; }
fi
free_k=$(df -Pk / 2>/dev/null | awk 'NR==2{print $4}')
[[ $free_k =~ ^[0-9]+$ ]] && { (( free_k >= 2097152 )) && say PASS "根分区可用：$((free_k/1048576)) GiB" || say FAIL '根分区可用低于 2 GiB'; }
if [[ -r /proc/loadavg ]]; then
  read -r load _ < /proc/loadavg
  cores=$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 1)
  awk -v l="$load" -v c="$cores" 'BEGIN{exit !(l < c*2)}' && say PASS "1 分钟负载：$load / $cores 核" || say WARN "CPU 负载偏高：$load / $cores 核"
fi
if have timedatectl; then [[ $(timedatectl show -p NTPSynchronized --value 2>/dev/null) == yes ]] && say PASS '系统时钟已同步' || say WARN '系统时钟未同步'; fi
if have getent; then getent ahostsv4 www.oracle.com >/dev/null && say PASS 'DNS 正常' || say FAIL 'DNS 失败'; fi
if have curl; then curl -fsS -o /dev/null --max-time 8 https://www.oracle.com/ && say PASS '出站 HTTPS 正常' || say WARN '出站 HTTPS 失败'; fi
if have journalctl; then
  errors=$(journalctl -p err --since '30 min ago' --no-pager -q 2>/dev/null | wc -l)
  say WARN "最近 30 分钟系统错误日志行数：$errors；原始日志可能含敏感信息，此处不输出"
fi
printf '汇总：PASS=%d WARN=%d FAIL=%d\n' "$pass" "$warn" "$fail"
(( fail == 0 ))
