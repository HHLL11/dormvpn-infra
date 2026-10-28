#!/usr/bin/env bash
# Ubuntu 24.04 ARM64 专用只读预检查；不安装、不修改系统设置。
# shellcheck disable=SC2015
# say() 始终返回成功，以下 A && say || say 分支不会误入。
set -u
pass=0; warn=0; fail=0
say() { local level=$1; shift; printf '%s %s\n' "$level" "$*"; case "$level" in PASS) pass=$((pass+1));; WARN) warn=$((warn+1));; FAIL) fail=$((fail+1));; esac; }
have() { command -v "$1" >/dev/null 2>&1; }
if [[ -r /etc/os-release ]]; then
  # shellcheck disable=SC1091
  . /etc/os-release
  [[ "${ID:-}" == ubuntu && "${VERSION_ID:-}" == 24.04 ]] && say PASS "系统：Ubuntu 24.04" || say FAIL "需要 Ubuntu 24.04；当前为 ${PRETTY_NAME:-未知}"
else say FAIL '无法读取系统版本'; fi
arch=$(uname -m); [[ $arch == aarch64 ]] && say PASS '架构：ARM64' || say FAIL "需要 ARM64；当前为 $arch"
if [[ -r /proc/meminfo ]]; then
  mem=$(awk '/^MemTotal:/{printf "%.1f", $2/1048576}' /proc/meminfo)
  awk -v x="$mem" 'BEGIN{exit !(x>=1)}' && say PASS "内存：${mem} GiB" || say FAIL "内存不足：${mem} GiB"
else say WARN '无法读取内存'; fi
if have df; then
  free_k=$(df -Pk / | awk 'NR==2 {print $4}')
  if [[ $free_k =~ ^[0-9]+$ ]]; then
    (( free_k >= 10485760 )) && say PASS "根分区可用：$((free_k/1048576)) GiB" || say WARN "根分区可用低于 10 GiB：$((free_k/1048576)) GiB"
  else say WARN '无法读取磁盘余量'; fi
fi
if have timedatectl; then
  sync=$(timedatectl show -p NTPSynchronized --value 2>/dev/null || true)
  [[ $sync == yes ]] && say PASS 'NTP 已同步' || say WARN 'NTP 未确认同步'
else say WARN '无 timedatectl'; fi
say PASS "系统时间：$(date -u '+%F %T UTC')"
if have ip; then
  iface=$(ip -o -4 route show default 2>/dev/null | awk 'NR==1 {for(i=1;i<=NF;i++)if($i=="dev"){print $(i+1);exit}}')
  [[ -n $iface ]] && say PASS "默认出口接口：$iface" || say FAIL '无 IPv4 默认路由'
  ip -br link 2>/dev/null | awk '{print "INFO 接口："$1" "$2}'
else say WARN '无 ip 命令，无法列出接口'; fi
if have curl; then
  public=$(curl -4 -fsS --max-time 6 https://api.ipify.org 2>/dev/null || true)
  [[ $public =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]] && say PASS '已获取公网 IPv4（为避免泄露不显示）' || say WARN '无法从外部确认公网 IPv4'
  curl -fsS -o /dev/null --max-time 8 https://www.oracle.com/ && say PASS '出站 HTTPS 正常' || say WARN '出站 HTTPS 未通过'
else say WARN '无 curl，无法检查出站 HTTPS 和公网 IP'; fi
if have systemctl; then
  systemctl is-active --quiet ssh && say PASS 'SSH 服务运行中' || say FAIL 'SSH 服务未运行'
else say WARN '无法检查 SSH 服务'; fi
if have ss; then
  for port in 80 443; do
    if ss -H -ltn "( sport = :$port )" 2>/dev/null | grep -q .; then say WARN "TCP $port 已被占用，请核实进程"; else say PASS "TCP $port 未被占用"; fi
  done
  ss -H -ltn 2>/dev/null | awk '{print $4}' | sed -E 's/.*:([0-9]+)$/\1/' | sort -un | awk '{print "INFO 监听 TCP 端口："$1}'
else say WARN '无 ss，无法检查端口占用'; fi
if have ufw; then say WARN "UFW 状态：$(ufw status 2>/dev/null | head -n 1)"; else say PASS '未安装 UFW 命令'; fi
if have nft; then count=$(nft list ruleset 2>/dev/null | wc -l); say WARN "nftables 规则行数：$count（需人工审核）"; fi
if have iptables; then count=$(iptables -S 2>/dev/null | wc -l); say WARN "iptables 规则行数：$count（需人工审核）"; fi
say WARN 'OCI 云侧 Security List/NSG 无法从实例内验证；需控制台核对 22/80/443 及来源范围'
if have getent; then getent ahostsv4 www.oracle.com >/dev/null && say PASS 'DNS 解析正常' || say FAIL 'DNS 解析失败'; else say WARN '无法检查 DNS'; fi
if have systemctl; then
  services=$(systemctl list-units --type=service --state=running --no-legend --no-pager 2>/dev/null | awk '{print $1}' | head -n 40)
  printf '%s\n' "$services" | sed '/^$/d;s/^/INFO 运行服务：/'
fi
[[ -d /opt/hiddify-manager ]] && say WARN '已有 Hiddify 安装目录，系统可能不是干净镜像' || say PASS '未发现 Hiddify 安装目录'
printf '汇总：PASS=%d WARN=%d FAIL=%d\n' "$pass" "$warn" "$fail"
(( fail == 0 ))
