#!/usr/bin/env bash
# 检查本地加密备份文件存在性和基本属性，不读取内容。
set -u
file=${1:-}
[[ -n $file && -f $file ]] || { echo '用法：bash backup-check.sh 加密备份文件' >&2; exit 2; }
size=$(stat -c %s -- "$file" 2>/dev/null || true)
[[ $size =~ ^[0-9]+$ && $size -gt 0 ]] || { echo 'FAIL 备份文件为空或无法读取大小'; exit 1; }
mode=$(stat -c %a -- "$file" 2>/dev/null || true)
case "$file" in *.age|*.gpg|*.asc) echo 'PASS 文件扩展名显示为加密格式（内容未验证）';; *) echo 'WARN 扩展名无法证明已加密，请人工核实';; esac
printf 'PASS 备份文件存在，大小 %s 字节，权限 %s\n' "$size" "$mode"
sha256sum -- "$file" | awk '{print "SHA256："$1}'
echo '提醒：哈希仅用于完整性对比；恢复能力需要在隔离环境中演练。'
