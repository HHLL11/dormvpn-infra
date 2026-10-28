# Oracle Cloud Always Free 准备

**状态：OCI 账户尚未证实注册成功；本仓库没有在 OCI 部署。**先处理既有注册事件，使用真实居住、账单和付款信息，不重复试建账户或升级 PAYG。

当前[Oracle 官方 Always Free 文档](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm)列出：A1.Flex 每月合计 1,500 OCPU 小时及 9,000 GB 内存小时，对纯 Always Free 租户相当于 2 OCPU/12 GB；启动卷与块卷合计 200 GB，默认启动卷 50 GB；每月互联网出站 10 TB。Always Free 计算资源须在账户 Home Region 创建，形状、镜像、卷均需在控制台显示免费资格；容量不足可能阻止创建。规则可能更新，实施当天重新核对。

候选为一台 VM.Standard.A1.Flex、2 OCPU、12 GB RAM、官方 Ubuntu ARM64、默认 50 GB 启动卷及一枚符合免费规则的公网 IPv4。仅在控制台确认所有部件均为 Always Free Eligible、该区域可用、无付费选项时才提交创建审批。不能以 PAYG 或付费形状替代。

网络：仅管理员 `/32` 可 SSH；先不开放管理 API，443 只用于已批准的代理配置。通过只读预检查、Hiddify 兼容性、成本与回退门禁后，再进入[跨云迁移](cloud-migration.md)。官方[免费套餐 FAQ](https://www.oracle.com/cn/cloud/free/faq/)说明真实资料与付款验证要求；实体借记卡能否通过仍取决于 Oracle 实际审核。
