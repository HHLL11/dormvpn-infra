# DormVPN infrastructure archive

> Open-source toolkit automating secure VPN deployment for dormitory and campus networks: ARM64 Linux single-host proxy infrastructure with per-user quotas, a private read-only monitoring dashboard, backup/restore and cost-control runbooks. Built for small trusted groups sharing restricted campus connections. Architecture and deployment guides below (Chinese).

供小型、可信任用户组复用的 ARM64 Linux 单机代理与私人只读监控工程。此仓库保存**代码和操作文档**，不保存生产用户、订阅、密钥或服务器备份。

## 架构

客户端（Windows Clash Verge Rev、iOS Shadowrocket）→ 云主机上的 Hiddify Manager → 互联网。独立的只读 Dashboard 在主机回环地址运行，通过私人 Tailscale HTTPS 访问。每个用户在 Hiddify 中有独立身份和配额；云平台负责实例、磁盘、公网地址和费用。

| 层 | 内容 | 起点 |
| --- | --- | --- |
| 云平台与系统 | AWS/OCI ARM64、Ubuntu、磁盘、网络与 SSH | [架构](docs/architecture.md)、[AWS](docs/aws-deployment.md)、[Oracle](docs/oracle-always-free.md) |
| 代理与用户 | Hiddify、独立用户、订阅和客户端 | [客户端](docs/client-setup.md)、[安全](docs/security.md) |
| 监控与恢复 | 私人 Dashboard、备份、成本、灾难恢复 | [监控](dashboard/README.md)、[备份](docs/backup-restore.md)、[费用](docs/cost-control.md)、[恢复](docs/disaster-recovery.md) |

## 使用顺序

1. 阅读[安全边界](docs/security.md)并复制 `config/*.example.*` 到**不受 Git 管理**的本地 `private/`，填写真实值。不要把秘密写入示例。
2. 按所选云平台核对免费资格、实际价格及银行风险。AWS 可参考[部署清单](docs/aws-deployment.md)；OCI 必须先有合法可用账户，再参考[Always Free 清单](docs/oracle-always-free.md)。
3. 在新 ARM64 Ubuntu 主机运行 `scripts/preflight.sh`，然后按 Hiddify 官方稳定版说明安装。此仓库不执行自动安装、不更改生产认证。
4. 先建立一个测试用户并验证 HTTPS 出口，再建各自独立的正式用户。客户端与更新方式见[客户端指南](docs/client-setup.md)。
5. 配置私有 Dashboard、备份、预算和人工撤收流程；跨云切换见[迁移手册](docs/cloud-migration.md)。

## 已验证与待验证

源项目中，AWS Oregon 的一台 ARM64 机器、Hiddify 14.0.5、四名独立用户、Windows Clash、iOS Shadowrocket 和 iPhone 私有监控曾通过各自带时间戳的验收。本仓库的脱敏副本通过本地测试与秘密扫描；它本身**没有在新云主机上做端到端部署验证**。OCI 账户和迁移尚未完成，跨云恢复必须重新验证安全补丁及四人连接。没有“一键永久免费”或绝对零扣款承诺。

## 许可和第三方

自有文本与脚本见 [LICENSE](LICENSE)；Hiddify、Clash Verge Rev、Shadowrocket、Tailscale 与 AWS/OCI 均为独立产品，见 [THIRD_PARTY.md](THIRD_PARTY.md)。仓库不包含它们的二进制或第三方源码。
