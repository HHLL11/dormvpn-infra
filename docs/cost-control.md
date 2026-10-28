# 费用与告警

AWS Paid Plan 及任何云平台的普通预算提醒均**不是**银行卡扣款硬上限。把费用分为：实例运行计算、即使停机仍存在的磁盘/公网地址、按实际使用增长的互联网出站/日志/API，以及可能不被促销金覆盖的税费。

每月在官方 Billing/Payments 记录账单周期、原始用量费、Credits 抵扣、未清余额、税与查询时间；再核对运行资源、区域、快照和待入账项。Dashboard 的 AWS 卡片是人工更新的带时间戳快照，不会随页面刷新实时查询，也不能用 Hiddify 的上下行统计替代计费出站。

AWS 源项目在 2026-10-28 的一日内出现 T4g 试用计算 $0、gp3 与公网地址小额原始费用、出站仍在免费额度内；这些是历史账单而非未来承诺。2027 年起 T4g 试用结束后计算费可能明显上升。费用超过预期、Credit 余额跌到预设撤收门槛、失去免费资格或出现现金待付时，先暂停新增工作，核实 Bills/Payments，再经所有者批准执行停机/撤收。停机不等于完全停止收费。

OCI 方案实施前确认 A1.Flex、卷、公网地址和出站均在当前账户 Always Free 限额；不得用 PAYG 资源试错。相关官方规则：[AWS 互联网出站](https://aws.amazon.com/about-aws/global-infrastructure/global-network/faqs/)、[AWS T4g](https://aws.amazon.com/ec2/faqs/)、[OCI Always Free](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm)。
