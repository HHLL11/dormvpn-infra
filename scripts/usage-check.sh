#!/usr/bin/env bash
# 只读接口计数；云侧计费须以 OCI 控制台为准。
set -u
iface=${1:-}
if [[ -z $iface ]]; then iface=$(ip -o -4 route show default 2>/dev/null | awk 'NR==1{for(i=1;i<=NF;i++)if($i=="dev"){print $(i+1);exit}}'); fi
[[ $iface =~ ^[a-zA-Z0-9_.:-]+$ && -r /sys/class/net/$iface/statistics/tx_bytes ]] || { echo 'FAIL 接口不存在；用法：bash usage-check.sh [接口名]' >&2; exit 1; }
rx=$(cat "/sys/class/net/$iface/statistics/rx_bytes")
tx=$(cat "/sys/class/net/$iface/statistics/tx_bytes")
printf '接口 %s：自开机以来入站 %s 字节，出站 %s 字节\n' "$iface" "$rx" "$tx"
printf '说明：此值含协议开销且重启后归零，不等于 Hiddify 用户统计，也不等于 OCI 月度计费量。\n'
printf '请在 Hiddify 面板逐人查看用量；在 OCI Billing/Cost Analysis 和 Monitoring 查看本月实际出站量。\n'
printf '参考阈值（按官方 10 TB/月、以 OCI 口径计算）：50%%≈5 TB，75%%≈7.5 TB，90%%≈9 TB。\n'
