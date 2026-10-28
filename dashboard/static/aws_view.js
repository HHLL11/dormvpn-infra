/* Presentation only. This file never calls AWS APIs. */
(function (root) {
  const dollars = value => typeof value === 'number' && Number.isFinite(value) ? `$${value.toFixed(2)}` : '未核实';
  function awsView(aws, nowMs = Date.now()) {
    aws = aws || {};
    const verifiedMs = Date.parse(aws.source_at || '');
    const stale = !Number.isFinite(verifiedMs) || nowMs - verifiedMs > 24 * 60 * 60 * 1000 || verifiedMs - nowMs > 5 * 60 * 1000;
    const budgetMs = Date.parse(aws.budget_source_at || aws.source_at || '');
    const budgetStale = !Number.isFinite(budgetMs) || nowMs - budgetMs > 24 * 60 * 60 * 1000;
    const budget = dollars(aws.gross_actual_usd);
    return {
      stale, budgetStale,
      issued: dollars(aws.issued_usd),
      remaining: dollars(aws.remaining_usd),
      planRemaining: dollars(aws.plan_remaining_usd),
      estimatedRemaining: dollars(aws.estimated_remaining_usd),
      estimatedUse: dollars(aws.estimated_credit_use_usd),
      applied: dollars(aws.credits_applied_usd),
      cashDue: dollars(aws.cash_due_usd),
      tax: dollars(aws.tax_usd),
      estimatedBill: dollars(aws.estimated_bill_net_usd),
      dto: typeof aws.billed_dto_gb === 'number' ? `${aws.billed_dto_gb.toFixed(2)} GB` : '未核实',
      budget: budget === '未核实' ? budget : `${budget}（${budgetStale ? '旧快照，不能证明当前费用为零' : '排除 Credits，非现金应付'}）`,
      action: aws.auth_state === 'expired' ? '需要管理员重新授权更新' : '需要管理员重新核验 AWS 官方数据'
    };
  }
  root.DormVpnAwsView = awsView;
  if (typeof module !== 'undefined' && module.exports) module.exports = {awsView};
})(globalThis);
