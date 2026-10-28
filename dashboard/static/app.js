const $ = id => document.getElementById(id);
const login = $('loginView'), dash = $('dashboard');

function showLogin() { login.hidden = false; dash.hidden = true; $('logout').hidden = true; }
function showDash() { login.hidden = true; dash.hidden = false; $('logout').hidden = false; $('connectError').hidden = true; }
function text(id, value) { $(id).textContent = value; }
function fmtDate(value) {
  if (!value) return '未知';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? String(value) :
    new Intl.DateTimeFormat('zh-CN', {timeZone: 'Asia/Shanghai', dateStyle: 'short', timeStyle: 'short'}).format(date);
}
function row(label, value) {
  const p = document.createElement('p'), a = document.createElement('span'), b = document.createElement('strong');
  a.textContent = label; b.textContent = value; p.append(a, b); return p;
}

function renderUser(user) {
  const box = document.createElement('article'); box.className = 'user';
  const top = document.createElement('div'); top.className = 'user-top';
  const name = document.createElement('span'); name.textContent = user.name || '未知用户';
  const state = document.createElement('span'); state.className = 'user-status' + (user.enabled && user.active ? '' : ' off');
  state.textContent = user.enabled && user.active ? '正常' : '停用或不可用'; top.append(name, state);
  const usage = document.createElement('div'); usage.className = 'usage';
  const number = document.createElement('strong'); number.textContent = `${Number(user.used_gib || 0).toFixed(2)} / ${Number(user.limit_gib || 0).toFixed(0)} GiB`;
  const remaining = document.createElement('span'); remaining.textContent = `剩余 ${Number(user.remaining_gib || 0).toFixed(2)} GiB`; usage.append(number, remaining);
  const pct = user.limit_gib > 0 ? user.used_gib / user.limit_gib * 100 : 0;
  const bar = document.createElement('div'); bar.className = 'bar' + (pct >= 90 ? ' critical' : pct >= 75 ? ' warning' : '');
  const fill = document.createElement('span'); fill.style.width = `${Math.max(0, Math.min(100, pct))}%`; bar.append(fill);
  const bottom = document.createElement('div'); bottom.className = 'user-bottom';
  const today = document.createElement('small'); today.textContent = `今日监控增量 ${Number(user.today_gib || 0).toFixed(3)} GiB`;
  const month = document.createElement('small'); month.textContent = `本月监控增量 ${Number(user.month_gib || 0).toFixed(3)} GiB`;
  const reset = document.createElement('small'); reset.textContent = `周期截止 ${user.reset_at || user.expires_at || '未知'}`;
  bottom.append(today, month, reset); box.append(top, usage, bar, bottom); return box;
}

function render(data) {
  showDash();
  const age = Date.now() - Date.parse(data.server?.sampled_at || '');
  const stale = data.collector_status !== 'ok' || !Number.isFinite(age) || age > 120000;
  const banner = $('stale'); banner.hidden = !stale;
  if (stale) banner.textContent = `数据过期或采集失败；上次服务器采样：${fmtDate(data.server?.sampled_at)}。请勿将旧数据当作实时状态。`;
  text('checked', `最近服务器采集：${fmtDate(data.server?.sampled_at)} · 监控处理：${fmtDate(data.checked_at)}`);
  text('health', stale ? '数据过期' : data.server?.hiddify_active ? '正常运行' : '服务异常');
  $('health').style.color = stale ? '#a45a05' : data.server?.hiddify_active ? '#0b7656' : '#b83339';
  text('serverStatus', stale ? '未核实' : data.server?.hiddify_active ? '在线' : '异常');
  text('serverMeta', `固定出口 ${data.server?.eip || '未知'} · Hiddify 上次采样时 ${data.server?.hiddify_active ? '运行' : '状态异常'}`);
  const rate = stale ? null : data.traffic?.['1m'];
  text('traffic1m', stale ? '数据过期' : rate ? `${rate.up_mbps.toFixed(2)} / ${rate.down_mbps.toFixed(2)} Mbps` : '采样中');
  text('trafficMeta', rate ? `上传 / 下载 · ${rate.sample_seconds} 秒采样窗口` : '上传 / 下载；至少约 1 分钟后显示');
  const aggregate = data.traffic?.aggregate;
  text('trafficTotal', stale ? '历史流量可能已过期' : aggregate ?
    `今日服务器上行 ${Number(aggregate.today_out_gib).toFixed(2)} GiB · 本月监控以来 ${Number(aggregate.month_out_gib).toFixed(2)} GiB` :
    '今日 / 本月监控增量待采样');
  text('resources', `${data.server?.cpu_pct ?? '—'}% / ${data.server?.memory_pct ?? '—'}%`);
  text('diskMeta', `CPU / 内存 · 磁盘 ${data.server?.disk_pct ?? '—'}%，剩余 ${data.server?.disk_free_gib ?? '—'} GiB`);
  $('users').replaceChildren(...(Array.isArray(data.users) ? data.users : []).map(renderUser));
  const aws = data.aws || {}, view = window.DormVpnAwsView(aws);
  const awsStale = $('awsStale');
  awsStale.hidden = !view.stale;
  if (view.stale) awsStale.textContent = `AWS 数据已过期，上次官方核对：${fmtDate(aws.source_at)}。${view.action}。`;
  text('credit', view.remaining);
  $('awsDetails').replaceChildren(
    row('上次官方核对', fmtDate(aws.source_at)),
    row('抵扣金累计发放', view.issued),
    row('Billing Credits 逐笔剩余', view.remaining),
    row('预计剩余抵扣金', `${view.estimatedRemaining}（可能随入账调整）`),
    row('Free Tier 计划余额', `${view.planRemaining}（API 口径可能不同步）`),
    row('预计已用抵扣金', view.estimatedUse),
    row('账单已确认抵扣', view.applied),
    row('现金待付', view.cashDue),
    row('本月预计净账单', `${view.estimatedBill}（账单待结算）`),
    row('账单页面核对', fmtDate(aws.bills_source_at)),
    row('付款页面核对', fmtDate(aws.payments_source_at)),
    row('税费', view.tax),
    row('本月计费互联网出站', view.dto),
    row('待入账费用', aws.unbilled_note || '未核实'),
    row('EC2 / Bedrock 奖励', `${aws.ec2_reward || '未核实'} / ${aws.bedrock_reward || '未核实'}`),
    row('原始费用预算', view.budget),
    row('预算数据核对', fmtDate(aws.budget_source_at || aws.source_at)),
    row('抵扣金到期', fmtDate(aws.expires_at))
  );
  const items = stale ? [{level: 'warning', text: '采集失联，告警状态无法确认'}] : (Array.isArray(data.alerts) ? data.alerts : []);
  $('alerts').replaceChildren(...(items.length ? items : [{level: 'ok', text: '当前采集未发现用量阈值或服务异常'}]).map(alert => {
    const el = document.createElement('div'); el.className = 'alert ' + (alert.level || '');
    const labels = {'resolved': '已修复', 'verified-risk': '已验证风险', 'check-failed': '检查失败', 'data-stale': '数据过期', 'pending': '待完成'};
    el.textContent = `${labels[alert.category] ? '【' + labels[alert.category] + '】' : ''}${alert.text}`; return el;
  }));
  text('budgetAlert', `预算邮件实际送达：${aws.budget_delivery || '未验证'}`);
}

async function refresh() {
  try {
    const res = await fetch('/api/snapshot', {credentials: 'same-origin', cache: 'no-store'});
    if (res.status === 401) { $('connectError').hidden = true; showLogin(); return; }
    if (!res.ok) throw Error('unavailable');
    render(await res.json());
  } catch {
    if (!dash.hidden) { $('stale').hidden = false; $('stale').textContent = '无法取得监控数据；当前数值可能已经过期。'; }
    else { showLogin(); $('connectError').hidden = false; }
  }
}

$('loginForm').addEventListener('submit', async event => {
  event.preventDefault(); text('loginError', '');
  try {
    const res = await fetch('/api/login', {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({password: $('password').value})});
    $('password').value = '';
    if (!res.ok) { text('loginError', res.status === 429 ? '尝试过多，请稍后重试。' : '密码错误或登录暂不可用。'); return; }
    await refresh();
  } catch { text('loginError', '服务暂不可用。请确认 Tailscale 已连接，或用 AWS 官方 App 查看实例状态。'); }
});
$('logout').addEventListener('click', async () => {
  try { await fetch('/api/logout', {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'}, body: '{}'}); }
  finally { showLogin(); }
});
$('refresh').addEventListener('click', refresh);
refresh();
setInterval(() => { if (!dash.hidden) refresh(); }, 60000);
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});
