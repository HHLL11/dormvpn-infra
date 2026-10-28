# AWS 部署清单

此文档用于**新环境复用**，不会创建资源。原系统的实例 ID、地址与密钥不在仓库中。

1. 在官方控制台核实账户计划、Credits 适用范围、剩余有效期、当前待付和现有资源。Paid Plan 的预算不阻止银行卡扣款。
2. 为 Oregon 或实际选定区域核对 ARM64 官方 Ubuntu AMI 的软件附加费，计算 t4g.small 按需价、CPU Credit 模式、gp3 根卷、公网 IPv4 与互联网出站；把月度固定成本和超出免费额度成本交由所有者批准。
3. 只部署批准的一台实例、一块根卷、一枚公网地址；初始 SSH 22 仅限当前管理员 `/32`。不要为测试额外创建实例、NAT 或负载均衡器。
4. 用全新 SSH 密钥与主机指纹连接，运行 `scripts/preflight.sh`，记录 PASS/WARN/FAIL。安装软件及开放代理端口另经批准。
5. 按 Hiddify 官方稳定版说明安装，先验证一个客户端，再建立独立用户。管理认证补丁必须依当前版本重新审查，不能盲套旧散列。
6. 验证 HTTPS 出口、DNS、IPv6、WebRTC、四人配额；独立核对 Bills/Payments、预算通知和云资源。账单有延迟，应保留撤收计划。

原账户在 2026-10-28 的试用与账单结果记录在**私有本地报告**中，不能替代未来账户或区域的实时资格。官方参考：[EC2 价格](https://aws.amazon.com/ec2/pricing/on-demand/)、[T4g 试用](https://aws.amazon.com/ec2/faqs/)、[VPC 公网地址](https://aws.amazon.com/vpc/pricing/)。
