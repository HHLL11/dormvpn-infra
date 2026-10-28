#!/usr/bin/env bash
# 从服务器发起的只读网络测试。持续测试需 --duration 1800。
set -u
interval=60; duration=0
if [[ ${1:-} == --duration && ${2:-} =~ ^[0-9]+$ ]]; then duration=$2; elif (( $# > 0 )); then echo '用法：bash network-check.sh [--duration 秒数]' >&2; exit 2; fi
command -v curl >/dev/null || { echo 'FAIL 缺少 curl' >&2; exit 1; }
command -v getent >/dev/null || { echo 'FAIL 缺少 getent' >&2; exit 1; }
getent ahostsv4 www.oracle.com >/dev/null && echo 'PASS DNS IPv4 解析' || echo 'FAIL DNS IPv4 解析'
curl -4 -fsS -o /dev/null --max-time 10 https://www.oracle.com/ && echo 'PASS 出站 IPv4 HTTPS' || echo 'FAIL 出站 IPv4 HTTPS'
for family in 4 6; do
  result=$(curl "-$family" -fsS --max-time 8 https://api.ipify.org 2>/dev/null || true)
  [[ -n $result ]] && echo "PASS 服务器出口 IPv$family 可用（地址不显示）" || echo "WARN 服务器出口 IPv$family 不可用"
done
if (( duration > 0 )); then
  end=$((SECONDS+duration)); ok=0; bad=0
  while (( SECONDS < end )); do
    if curl -4 -fsS -o /dev/null --max-time 10 https://www.oracle.com/; then ok=$((ok+1)); else bad=$((bad+1)); fi
    remaining=$((end-SECONDS)); (( remaining > 0 )) && sleep "$((remaining < interval ? remaining : interval))"
  done
  printf '30 分钟/指定时长探测：成功=%d 失败=%d；只代表服务器出站，不代表客户端 VPN 稳定\n' "$ok" "$bad"
fi
