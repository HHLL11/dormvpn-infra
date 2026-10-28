const assert = require('node:assert/strict');
const {awsView} = require('../static/aws_view.js');
const now = Date.parse('2026-10-28T02:07:00Z');
const old = awsView({source_at: '2026-10-27T13:05:00Z', issued_usd: 160,
  remaining_usd: 160, gross_actual_usd: 0}, now + 25 * 3600 * 1000);
assert.equal(old.stale, true);
assert.match(old.budget, /不能证明当前费用为零/);
const current = awsView({source_at: '2026-10-28T02:07:00Z', issued_usd: 180,
  remaining_usd: 180, plan_remaining_usd: 179.84, estimated_remaining_usd: 179.84,
  estimated_credit_use_usd: 0.16, gross_actual_usd: 0.156,
  budget_source_at: '2026-10-28T02:07:00Z'}, now);
assert.equal(current.issued, '$180.00');
assert.equal(current.remaining, '$180.00');
assert.equal(current.planRemaining, '$179.84');
assert.equal(current.estimatedUse, '$0.16');
assert.equal(current.cashDue, '未核实');
assert.equal(current.applied, '未核实');
assert.equal(current.stale, false);
const expired = awsView({source_at: '2026-10-27T02:00:00Z', issued_usd: 180,
  auth_state: 'expired'}, now);
assert.equal(expired.stale, true);
assert.equal(expired.action, '需要管理员重新授权更新');
console.log('AWS view 3 cases PASS');
