#!/usr/bin/env node
/**
 * 预约与收藏页面回归验证（对应 Issue #2 #5 #7 #8 #9 #10）。
 *
 * 运行：node scripts/verify_booking_ui.mjs
 * 依赖：Node 22+（内置 fetch / WebSocket）、Python（启动临时数据服务）、本机 Edge 或 Chrome。
 *
 * 隔离方式：先把 backend/data/*.json 复制到系统临时目录，在副本上启动服务并修改一套
 * 收藏房源状态为「已认购」，浏览器全程访问临时数据；脚本结束时核对默认数据未被修改。
 */
import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const DATA_SRC = path.join(ROOT, 'backend', 'data');
const EDGE_CANDIDATES = [
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
];
const LATENCY_MS = 400;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

let failures = 0;
let checks = 0;

function check(name, cond, detail = '') {
  checks += 1;
  if (!cond) failures += 1;
  console.log(`${cond ? 'PASS' : 'FAIL'} | ${name}${detail ? ' | ' + detail : ''}`);
  return !!cond;
}

function getFreePort() {
  return new Promise((resolve, reject) => {
    const srv = net.createServer();
    srv.unref();
    srv.on('error', reject);
    srv.listen(0, '127.0.0.1', () => {
      const port = srv.address().port;
      srv.close(() => resolve(port));
    });
  });
}

class CDP {
  constructor(wsUrl) {
    this.wsUrl = wsUrl;
    this.id = 0;
    this.pending = new Map();
  }

  open() {
    return new Promise((resolve, reject) => {
      this.ws = new WebSocket(this.wsUrl);
      this.ws.onopen = () => resolve();
      this.ws.onerror = () => reject(new Error('浏览器调试 WebSocket 连接失败'));
      this.ws.onmessage = (ev) => {
        const raw = typeof ev.data === 'string' ? ev.data : Buffer.from(ev.data).toString('utf8');
        const msg = JSON.parse(raw);
        if (msg.id && this.pending.has(msg.id)) {
          const { resolve: ok, reject: bad } = this.pending.get(msg.id);
          this.pending.delete(msg.id);
          if (msg.error) bad(new Error(msg.error.message || 'CDP error'));
          else ok(msg.result);
        }
      };
    });
  }

  send(method, params = {}) {
    const id = ++this.id;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }

  close() {
    try { this.ws.close(); } catch (e) { /* ignore */ }
  }
}

let tmpDir = null;
let serverProc = null;
let edgeProc = null;
let cdp = null;

async function cleanup() {
  try { if (cdp) cdp.close(); } catch (e) { /* ignore */ }
  try {
    if (edgeProc && process.platform === 'win32') {
      spawnSync('taskkill', ['/pid', String(edgeProc.pid), '/T', '/F'], { stdio: 'ignore' });
    } else if (edgeProc) {
      edgeProc.kill();
    }
  } catch (e) { /* ignore */ }
  try { if (serverProc) serverProc.kill(); } catch (e) { /* ignore */ }
  await sleep(500);
  if (tmpDir) {
    try { fs.rmSync(tmpDir, { recursive: true, force: true, maxRetries: 5, retryDelay: 300 }); }
    catch (e) { /* 临时目录由系统清理 */ }
  }
}

async function main() {
  const dataFiles = fs.readdirSync(DATA_SRC).filter((f) => f.endsWith('.json')).sort();
  const defaultBefore = Object.fromEntries(
    dataFiles.map((f) => [f, fs.readFileSync(path.join(DATA_SRC, f))]));

  // ---------- 临时数据：复制演示数据并让一套收藏房源失效 ----------
  tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'haofang-ui-verify-'));
  for (const f of dataFiles) fs.copyFileSync(path.join(DATA_SRC, f), path.join(tmpDir, f));
  const favSeed = JSON.parse(fs.readFileSync(path.join(tmpDir, 'favorites.json'), 'utf8'));
  const favUnitId = favSeed[0].unit_id;
  const unitsFile = path.join(tmpDir, 'units.json');
  const tempUnits = JSON.parse(fs.readFileSync(unitsFile, 'utf8'));
  const favUnit = tempUnits.find((u) => u.id === favUnitId);
  favUnit.status = '已认购';
  fs.writeFileSync(unitsFile, JSON.stringify(tempUnits, null, 2), 'utf8');
  console.log(`临时数据目录：${tmpDir}`);
  console.log(`失效收藏房源：${favUnitId}（已改为「已认购」），共 ${favSeed.length} 条收藏`);

  // ---------- 启动临时数据服务 ----------
  const pyCode = [
    'import sys',
    `sys.path.insert(0, ${JSON.stringify(ROOT)})`,
    'from pathlib import Path',
    'from backend.api.server import serve',
    'from backend.repositories.json_store import Repository',
    'from backend.services.haofang_service import HaoFangService',
    `svc = HaoFangService(Repository.at(Path(${JSON.stringify(tmpDir)})))`,
    'httpd = serve("127.0.0.1", 0, service=svc)',
    'print("READY_PORT", httpd.server_port, flush=True)',
    'httpd.serve_forever()',
  ].join('\n');
  serverProc = spawn(process.env.PYTHON || 'python', ['-u', '-c', pyCode], {
    cwd: ROOT,
    env: { ...process.env, PYTHONIOENCODING: 'utf-8' },
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  let srvOut = '';
  const port = await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error('临时服务启动超时：' + srvOut.slice(-300))), 20000);
    serverProc.stdout.on('data', (d) => {
      srvOut += d.toString();
      const m = srvOut.match(/READY_PORT (\d+)/);
      if (m) { clearTimeout(timer); resolve(Number(m[1])); }
    });
    serverProc.stderr.on('data', (d) => { srvOut += d.toString(); });
    serverProc.on('exit', (code) => { clearTimeout(timer); reject(new Error(`临时服务提前退出(${code})：${srvOut.slice(-400)}`)); });
  });
  const base = `http://127.0.0.1:${port}`;
  console.log(`临时服务地址：${base}`);

  async function nodeApi(pathname, opts) {
    const res = await fetch(base + pathname, opts);
    let json = null;
    try { json = await res.json(); } catch (e) { /* ignore */ }
    return { status: res.status, json };
  }
  const postJSON = (pathname, body, method = 'POST') => nodeApi(pathname, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });

  // ---------- 选出测试目标 ----------
  const top200Res = await nodeApi('/api/units?status=' + encodeURIComponent('在售') + '&page_size=200');
  const top200Ids = new Set(top200Res.json.data.items.map((it) => it.unit.id));
  const allAvailRes = await nodeApi('/api/units?status=' + encodeURIComponent('在售') + '&page_size=100000');
  const beyond200 = allAvailRes.json.data.items.find((it) => !top200Ids.has(it.unit.id));
  const uid200 = beyond200.unit.id;
  const lockedRes = await nodeApi('/api/units?status=' + encodeURIComponent('已认购') + '&page_size=1');
  const uidLocked = lockedRes.json.data.items[0].unit.id;
  console.log(`前 200 之外的在售房源：${uid200}（在售共 ${allAvailRes.json.data.total} 套，前 200 条不含它：${!top200Ids.has(uid200)}）`);
  console.log(`非在售房源：${uidLocked}`);

  // ---------- 启动 Edge 无头并模拟 400ms 延迟 ----------
  const browser = EDGE_CANDIDATES.find((p) => fs.existsSync(p));
  if (!browser) throw new Error('未找到 Edge/Chrome，请手动设置 EDGE_CANDIDATES');
  const dbgPort = await getFreePort();
  edgeProc = spawn(browser, [
    '--headless=new', '--disable-gpu', '--no-first-run', '--disable-extensions',
    '--disable-background-networking', '--disable-sync',
    `--user-data-dir=${path.join(tmpDir, 'edge-profile')}`,
    `--remote-debugging-port=${dbgPort}`, '--remote-allow-origins=*',
    '--window-size=1440,1200', 'about:blank',
  ], { stdio: 'ignore' });

  let target = null;
  for (let i = 0; i < 150 && !target; i++) {
    try {
      const res = await fetch(`http://127.0.0.1:${dbgPort}/json/list`);
      const list = await res.json();
      target = list.find((t) => t.type === 'page' && t.webSocketDebuggerUrl);
    } catch (e) { /* retry */ }
    if (!target) await sleep(200);
  }
  if (!target) throw new Error('Edge 远程调试端口未就绪');
  cdp = new CDP(target.webSocketDebuggerUrl);
  await cdp.open();
  await cdp.send('Page.enable');
  await cdp.send('Runtime.enable');
  await cdp.send('Network.enable');
  await cdp.send('Network.emulateNetworkConditions', {
    offline: false, latency: LATENCY_MS, downloadThroughput: -1, uploadThroughput: -1,
  });

  async function evalJS(expression, awaitPromise = false) {
    const r = await cdp.send('Runtime.evaluate', { expression, awaitPromise, returnByValue: true });
    if (r.exceptionDetails) {
      const ex = r.exceptionDetails.exception;
      throw new Error('页面脚本异常：' + ((ex && (ex.description || ex.value)) || r.exceptionDetails.text));
    }
    return r.result ? r.result.value : undefined;
  }

  async function waitFor(expression, what, timeout = 30000) {
    const start = Date.now();
    let lastErr = '';
    while (Date.now() - start < timeout) {
      try {
        const v = await evalJS(expression);
        if (v) return v;
      } catch (e) { lastErr = e.message; }
      await sleep(120);
    }
    throw new Error(`等待超时（${what}）：${lastErr}`);
  }

  let navSeq = 0;
  async function openView(hash) {
    navSeq += 1;
    const search = `?r=${navSeq}`;
    await cdp.send('Page.navigate', { url: `${base}/${search}${hash}` });
    await waitFor(`location.search === ${JSON.stringify(search)} && document.readyState === 'complete'`, '页面加载 ' + hash);
    await waitFor('!!(window.__state && window.__state.meta)', '应用初始化 ' + hash);
  }

  async function pageApi(pathname, opts) {
    return evalJS(`(async () => {
      const res = await fetch(${JSON.stringify(pathname)}, ${JSON.stringify(opts || { method: 'GET' })});
      let json = null;
      try { json = await res.json(); } catch (e) {}
      return { status: res.status, json };
    })()`, true);
  }
  const jsonHeaders = { 'Content-Type': 'application/json' };

  // 先进入应用首页，确认延迟模拟生效后再开始业务验证
  await openView('#home');
  const probe = await evalJS(`(async () => { const t = performance.now(); await fetch('/api/health'); return performance.now() - t; })()`, true);
  check(`网络延迟模拟生效（${LATENCY_MS}ms）`, probe >= LATENCY_MS - 40, `页面请求 /api/health 耗时 ${Math.round(probe)}ms`);

  // ============================================================
  // #2 房源详情跳转预约页预选（慢加载 + 前 200 之外 + 异常提示）
  // ============================================================
  await openView('#unit=' + uid200);
  await waitFor(`document.querySelector('#modalMask').classList.contains('show') && [...document.querySelectorAll('#modalBody button')].some((b) => b.textContent.trim() === '预约看房')`, '打开前 200 之外房源详情');
  const modalInfo = await evalJS(`(() => { const b = [...document.querySelectorAll('#modalBody button')].find((x) => x.textContent.trim() === '预约看房'); return { disabled: b.disabled, text: b.textContent.trim() }; })()`);
  check('#2/#8 在售房源详情保留可用预约入口', modalInfo.text === '预约看房' && !modalInfo.disabled);
  const clickAt = Date.now();
  await evalJS(`[...document.querySelectorAll('#modalBody button')].find((x) => x.textContent.trim() === '预约看房').click()`);
  await sleep(60);
  const optionsAtClick = await evalJS(`document.querySelector('#apUnit') ? document.querySelector('#apUnit').options.length : -1`);
  check('#2 慢加载：点击后 60ms 房源选项尚未到达（旧逻辑定时器失效场景）', optionsAtClick <= 1, `点击后 60ms 选项数=${optionsAtClick}`);
  await waitFor(`document.querySelector('#apUnit').value === ${JSON.stringify(uid200)}`, '前 200 之外房源自动预选', 30000);
  const preselected = await evalJS(`(() => {
    const s = document.querySelector('#apUnit');
    const o = [...s.options].find((x) => x.value === ${JSON.stringify(uid200)});
    return { value: s.value, hasOption: !!o, optionText: o ? o.textContent : '', count: s.options.length,
             msg: document.querySelector('#apMsg').textContent, cls: document.querySelector('#apMsg').className };
  })()`);
  check('#2 前 200 之外房源在 ' + LATENCY_MS + 'ms 延迟下正确预选',
    preselected.value === uid200 && preselected.hasOption && preselected.count >= 201,
    `选项数=${preselected.count}，耗时约 ${Math.round((Date.now() - clickAt) / 100) / 10}s，提示=${preselected.msg}`);
  check('#2 预选成功提示', /已为您预选房源/.test(preselected.msg) && /ok/.test(preselected.cls), preselected.msg);

  const switched = await evalJS(`(() => {
    const s = document.querySelector('#apUnit');
    const other = [...s.options].find((o) => o.value && o.value !== ${JSON.stringify(uid200)});
    s.value = other.value;
    s.dispatchEvent(new Event('change', { bubbles: true }));
    return { chosen: other.value, value: s.value, changed: s.value !== ${JSON.stringify(uid200)} };
  })()`);
  check('#2 用户仍可主动切换到其他可预约房源', switched.changed && switched.chosen === switched.value, `切换为 ${switched.value}`);

  // 不可预约房源（动态导入与页面卡片同一入口 quickAppoint）
  await evalJS(`import('/js/pages/appointments.js').then((m) => m.quickAppoint(${JSON.stringify(uidLocked)}))`, true);
  await waitFor(`/暂不可预约/.test(document.querySelector('#apMsg').textContent)`, '不可预约提示', 20000);
  const lockedMsg = await evalJS(`({ msg: document.querySelector('#apMsg').textContent, cls: document.querySelector('#apMsg').className, value: document.querySelector('#apUnit').value })`);
  check('#2 目标房源不可预约时显示明确提示且不误选', /已认购/.test(lockedMsg.msg) && /暂不可预约/.test(lockedMsg.msg) && /err/.test(lockedMsg.cls) && lockedMsg.value !== uidLocked, lockedMsg.msg);

  await evalJS(`import('/js/pages/appointments.js').then((m) => m.quickAppoint('U99999999'))`, true);
  await waitFor(`/目标房源不存在/.test(document.querySelector('#apMsg').textContent)`, '不存在房源提示', 20000);
  const missingMsg = await evalJS(`document.querySelector('#apMsg').textContent`);
  check('#2 目标房源不存在时显示明确提示', /目标房源不存在/.test(missingMsg), missingMsg);

  // ============================================================
  // #5 预约提交校验与页面提示（慢请求场景下完整走一遍）
  // ============================================================
  await openView('#appointment');
  await waitFor(`document.querySelector('#apUnit') && document.querySelector('#apUnit').options.length > 1`, '预约页房源选项加载');
  const uidTop = await evalJS(`[...document.querySelector('#apUnit').options].find((o) => o.value).value`);
  console.log(`表单测试使用前 200 条内的在售房源：${uidTop}`);
  const setForm = (vals) => evalJS(`(() => {
    const v = ${JSON.stringify(vals)};
    document.querySelector('#apUnit').value = v.unit;
    document.querySelector('#apName').value = v.name;
    document.querySelector('#apPhone').value = v.phone;
    document.querySelector('#apTime').value = v.time;
    document.querySelector('#apRemark').value = v.remark || '';
    return document.querySelector('#apUnit').value;
  })()`);
  const clickSubmit = () => evalJS(`document.querySelector('#btnAppointment').click()`);
  const totalAppointments = async () => (await nodeApi('/api/appointments')).json.data.length;

  const count0 = await totalAppointments();
  await setForm({ unit: uidTop, name: '界面测试A', phone: '13800138011', time: '2099-10-10T10:00', remark: '浏览器回归' });
  await clickSubmit();
  await waitFor(`document.querySelector('#apMsg').classList.contains('ok') && /预约提交成功/.test(document.querySelector('#apMsg').textContent)`, '合法预约提交成功', 25000);
  const count1 = await totalAppointments();
  check('#5 在售房源 + 有效未来时间提交成功并新增 1 条记录', count1 === count0 + 1, `记录数 ${count0} -> ${count1}`);
  await waitFor(`[...document.querySelectorAll('#apList .appt-item')].some((it) => /界面测试A/.test(it.textContent))`, '列表出现新预约');
  const topItem = await evalJS(`(() => { const it = document.querySelector('#apList .appt-item'); return { badge: it.querySelector('.st-badge').textContent.trim(), notify: (it.querySelector('.ap-notify') || {}).textContent || '', text: it.textContent }; })()`);
  check('#5 新预约显示为待确认并带通知文案', topItem.badge === '待确认' && /2 小时内/.test(topItem.notify), topItem.notify);
  const apptsNow = (await nodeApi('/api/appointments')).json.data;
  const aidA = apptsNow.find((a) => a.visitor_name === '界面测试A').id;

  // 过去时间
  const count2 = await totalAppointments();
  await setForm({ unit: uidTop, name: '界面测试B', phone: '13800138012', time: '2020-01-01T10:00', remark: '' });
  await clickSubmit();
  await waitFor(`document.querySelector('#apMsg').classList.contains('err') && /晚于当前时间/.test(document.querySelector('#apMsg').textContent)`, '过去时间被拒绝', 25000);
  const pastState = await evalJS(`({ msg: document.querySelector('#apMsg').textContent, name: document.querySelector('#apName').value, phone: document.querySelector('#apPhone').value })`);
  const count2b = await totalAppointments();
  check('#5 过去时间被拒绝且页面显示原因，已填表单保留可修改',
    count2b === count2 && /晚于当前时间/.test(pastState.msg) && pastState.name === '界面测试B' && pastState.phone === '13800138012', pastState.msg);

  // 非在售房源（向页面下拉临时注入一套在售之外的房源以触发服务端拒绝）
  const count3 = await totalAppointments();
  await evalJS(`(() => { const s = document.querySelector('#apUnit'); const o = document.createElement('option'); o.value = ${JSON.stringify(uidLocked)}; o.textContent = '失效房源测试'; s.appendChild(o); return true; })()`);
  await setForm({ unit: uidLocked, name: '界面测试C', phone: '13800138013', time: '2099-10-10T11:00', remark: '' });
  await clickSubmit();
  await waitFor(`document.querySelector('#apMsg').classList.contains('err') && /仅「在售」房源/.test(document.querySelector('#apMsg').textContent)`, '非在售房源被拒绝', 25000);
  const lockedState = await evalJS(`({ msg: document.querySelector('#apMsg').textContent, unit: document.querySelector('#apUnit').value })`);
  const count3b = await totalAppointments();
  check('#5 非在售房源被拒绝、页面显示状态原因且不新增记录',
    count3b === count3 && /已认购/.test(lockedState.msg) && /仅「在售」房源/.test(lockedState.msg), lockedState.msg);

  // 按提示改回在售房源后可成功提交
  await setForm({ unit: uidTop, name: '界面测试C', phone: '13800138013', time: '2099-10-10T11:00', remark: '修正后提交' });
  await clickSubmit();
  await waitFor(`document.querySelector('#apMsg').classList.contains('ok') && /预约提交成功/.test(document.querySelector('#apMsg').textContent)`, '修正后预约成功', 25000);
  const count4 = await totalAppointments();
  check('#5 按提示改回在售房源后可成功提交', count4 === count3b + 1, `记录数 ${count3b} -> ${count4}`);
  const aidC = (await nodeApi('/api/appointments')).json.data.find((a) => a.visitor_name === '界面测试C').id;

  // 重复预约（字段保持上次成功提交内容）
  const count5 = await totalAppointments();
  await clickSubmit();
  await waitFor(`document.querySelector('#apMsg').classList.contains('err') && /请勿重复提交/.test(document.querySelector('#apMsg').textContent)`, '重复预约被拒绝', 25000);
  const dupMsg = await evalJS(`document.querySelector('#apMsg').textContent`);
  const count5b = await totalAppointments();
  check('#5 同一手机号/房源/时间重复提交被拒绝且记录数不变', count5b === count5 && /请勿重复提交/.test(dupMsg), dupMsg);

  // 未选择看房时间
  await evalJS(`document.querySelector('#apTime').value = ''`);
  await clickSubmit();
  await waitFor(`document.querySelector('#apMsg').classList.contains('err') && /请选择看房时间/.test(document.querySelector('#apMsg').textContent)`, '缺少看房时间提示', 25000);
  const count6 = await totalAppointments();
  check('#5 缺少/无效看房时间时提示「请选择看房时间」且记录数不变', count6 === count5b, `记录数=${count6}`);

  // ============================================================
  // #7 状态流转：前台操作、后台操作一致与非法迁移
  // ============================================================
  await waitFor(`[...document.querySelectorAll('#apList .appt-item')].some((it) => /界面测试A/.test(it.textContent) && it.querySelector('.st-badge').textContent.trim() === '待确认')`, '预约记录列表刷新');
  const buttonsA = await evalJS(`(() => { const it = [...document.querySelectorAll('#apList .appt-item')].find((x) => /界面测试A/.test(x.textContent)); return [...it.querySelectorAll('.ap-actions button')].map((b) => b.textContent.trim()); })()`);
  check('#7 前台「待确认」仅提供：确认预约 / 取消预约', JSON.stringify(buttonsA) === JSON.stringify(['确认预约', '取消预约']), buttonsA.join('、'));

  await evalJS(`(() => { const it = [...document.querySelectorAll('#apList .appt-item')].find((x) => /界面测试A/.test(x.textContent)); [...it.querySelectorAll('.ap-actions button')].find((b) => b.textContent.trim() === '确认预约').click(); })()`);
  await waitFor(`(() => { const it = [...document.querySelectorAll('#apList .appt-item')].find((x) => /界面测试A/.test(x.textContent)); if (!it) return false; const btns = [...it.querySelectorAll('.ap-actions button')].map((b) => b.textContent.trim()).join('|'); return it.querySelector('.st-badge').textContent.trim() === '已确认' && btns === '标记完成|取消预约' && /已确认/.test((it.querySelector('.ap-notify') || {}).textContent || ''); })()`, '确认后状态与按钮刷新', 30000);
  check('#7 确认后列表刷新显示「已确认」、新按钮与新通知', true, '按钮：标记完成 / 取消预约');

  await evalJS(`(() => { const it = [...document.querySelectorAll('#apList .appt-item')].find((x) => /界面测试A/.test(x.textContent)); [...it.querySelectorAll('.ap-actions button')].find((b) => b.textContent.trim() === '标记完成').click(); })()`);
  await waitFor(`(() => { const it = [...document.querySelectorAll('#apList .appt-item')].find((x) => /界面测试A/.test(x.textContent)); if (!it) return false; return it.querySelector('.st-badge').textContent.trim() === '已完成' && !it.querySelector('.ap-actions') && /感谢您的到访/.test((it.querySelector('.ap-notify') || {}).textContent || ''); })()`, '完成后状态与通知刷新', 30000);
  check('#7 「已完成」不再显示任何状态操作按钮，通知更新为到访感谢', true);

  await evalJS(`(() => { const it = [...document.querySelectorAll('#apList .appt-item')].find((x) => /界面测试C/.test(x.textContent)); [...it.querySelectorAll('.ap-actions button')].find((b) => b.textContent.trim() === '取消预约').click(); })()`);
  await waitFor(`(() => { const it = [...document.querySelectorAll('#apList .appt-item')].find((x) => /界面测试C/.test(x.textContent)); if (!it) return false; return it.querySelector('.st-badge').textContent.trim() === '已取消' && !it.querySelector('.ap-actions') && /已取消/.test((it.querySelector('.ap-notify') || {}).textContent || ''); })()`, '取消后状态与通知刷新', 30000);
  check('#7 「待确认」可直接取消，取消后无操作按钮且通知更新', true);

  const persisted = (await nodeApi('/api/appointments')).json.data;
  const rowA = persisted.find((a) => a.id === aidA);
  const rowC = persisted.find((a) => a.id === aidC);
  check('#7 前台操作已落盘：A=已完成 / C=已取消', rowA.status === '已完成' && rowC.status === '已取消' && /感谢您的到访/.test(rowA.notify) && /已取消/.test(rowC.notify));

  const illegal = await nodeApi('/api/appointments/' + aidA, {
    method: 'PUT', headers: jsonHeaders, body: JSON.stringify({ status: '已取消' }),
  });
  const afterIllegal = (await nodeApi('/api/appointments')).json.data.find((a) => a.id === aidA);
  check('#7 非法迁移（已完成 -> 已取消）返回 400 且记录保持原样',
    illegal.status === 400 && /不能变更为/.test(illegal.json.message || '') && afterIllegal.status === '已完成' && afterIllegal.notify === rowA.notify,
    illegal.json && illegal.json.message);

  // 后台：新建一条预约用于后台操作
  const adminCreate = await postJSON('/api/appointments', {
    unit_id: uidTop, visitor_name: '后台测试', phone: '13800138014', visit_time: '2099-10-10 12:00', remark: '',
  });
  const aidAdmin = adminCreate.json.data.appointment.id;
  await openView('#admin');
  await waitFor(`[...document.querySelectorAll('#adminApptList .appt-item')].some((it) => /后台测试/.test(it.textContent)) && [...document.querySelectorAll('#adminApptList .appt-item')].some((it) => /界面测试A/.test(it.textContent))`, '后台预约处理列表加载', 30000);

  const adminButtons = await evalJS(`(() => {
    const list = [...document.querySelectorAll('#adminApptList .appt-item')];
    const pick = (name) => { const it = list.find((x) => new RegExp(name).test(x.textContent)); return { badge: it.querySelector('.st-badge').textContent.trim(), buttons: [...it.querySelectorAll('.ap-actions button')].map((b) => b.textContent.trim()) }; };
    return { pending: pick('后台测试'), done: pick('界面测试A') };
  })()`);
  check('#7 后台「待确认」按钮为 确认 / 取消 / 删除（与前台迁移一致）',
    adminButtons.pending.badge === '待确认' && JSON.stringify(adminButtons.pending.buttons) === JSON.stringify(['确认', '取消', '删除']), adminButtons.pending.buttons.join('、'));
  check('#7 后台「已完成」不再显示取消按钮（仅保留删除）',
    adminButtons.done.badge === '已完成' && JSON.stringify(adminButtons.done.buttons) === JSON.stringify(['删除']), adminButtons.done.buttons.join('、'));

  await evalJS(`(() => { const it = [...document.querySelectorAll('#adminApptList .appt-item')].find((x) => /后台测试/.test(x.textContent)); [...it.querySelectorAll('button')].find((b) => b.textContent.trim() === '确认').click(); })()`);
  await waitFor(`(() => { const it = [...document.querySelectorAll('#adminApptList .appt-item')].find((x) => /后台测试/.test(x.textContent)); if (!it) return false; const btns = [...it.querySelectorAll('.ap-actions button')].map((b) => b.textContent.trim()).join('|'); return it.querySelector('.st-badge').textContent.trim() === '已确认' && btns === '完成|取消|删除' && /已确认/.test((it.querySelector('.ap-notify') || {}).textContent || ''); })()`, '后台确认预约后刷新', 30000);
  check('#7 后台确认后刷新显示「已确认」、按钮变为 完成 / 取消 / 删除 并显示新通知', true);

  await openView('#admin');
  await waitFor(`(() => { const it = [...document.querySelectorAll('#adminApptList .appt-item')].find((x) => /后台测试/.test(x.textContent)); if (!it) return false; const btns = [...it.querySelectorAll('.ap-actions button')].map((b) => b.textContent.trim()).join('|'); return it.querySelector('.st-badge').textContent.trim() === '已确认' && btns === '完成|取消|删除'; })()`, '刷新页面后后台状态保持', 30000);
  check('#7 刷新后台页面后仍显示「已确认」及对应操作', true);

  await evalJS(`(() => { const it = [...document.querySelectorAll('#adminApptList .appt-item')].find((x) => /后台测试/.test(x.textContent)); [...it.querySelectorAll('button')].find((b) => b.textContent.trim() === '完成').click(); })()`);
  await waitFor(`(() => { const it = [...document.querySelectorAll('#adminApptList .appt-item')].find((x) => /后台测试/.test(x.textContent)); if (!it) return false; const btns = [...it.querySelectorAll('.ap-actions button')].map((b) => b.textContent.trim()).join('|'); return it.querySelector('.st-badge').textContent.trim() === '已完成' && btns === '删除' && /感谢您的到访/.test((it.querySelector('.ap-notify') || {}).textContent || ''); })()`, '后台完成预约后刷新', 30000);
  const adminDone = (await nodeApi('/api/appointments')).json.data.find((a) => a.id === aidAdmin);
  check('#7 后台完成后状态=已完成、仅剩删除按钮，且已落盘', adminDone.status === '已完成' && /感谢您的到访/.test(adminDone.notify));

  // ============================================================
  // #8 收藏页失效房源禁用预约、详情禁用与取消收藏
  // ============================================================
  const favBefore = (await nodeApi('/api/favorites')).json.data;
  const favIdsBefore = favBefore.map((d) => d.unit.id);
  await openView('#favorites');
  await waitFor(`document.querySelectorAll('#favList .unit-card').length === ${favBefore.length}`, '收藏列表加载');
  const favCards = await evalJS(`(() => [...document.querySelectorAll('#favList .unit-card')].map((c) => ({
    text: c.textContent,
    unavail: (c.querySelector('.uc-unavail') || {}).textContent || '',
    buttons: [...c.querySelectorAll('.uc-foot button')].map((b) => ({ text: b.textContent.trim(), disabled: b.disabled })),
  })))()`);
  const invalid = favCards.find((c) => c.unavail);
  const valid = favCards.filter((c) => !c.unavail);
  check('#8 收藏页识别失效房源并在卡片给出原因',
    !!invalid && /已认购/.test(invalid.unavail) && /暂不可预约看房/.test(invalid.unavail) && /已认购/.test(invalid.text),
    invalid ? invalid.unavail : '未找到失效卡片');
  check('#8 失效卡片禁用预约入口，其余在售收藏保留预约',
    !!invalid && invalid.buttons.some((b) => b.text === '暂不可预约' && b.disabled) &&
    !invalid.buttons.some((b) => b.text === '预约看房' && !b.disabled) &&
    valid.length === favBefore.length - 1 &&
    valid.every((c) => c.buttons.some((b) => b.text === '预约看房' && !b.disabled)),
    `失效 1 张，在售 ${valid.length} 张`);

  await evalJS(`(() => { const c = [...document.querySelectorAll('#favList .unit-card')].find((x) => x.querySelector('.uc-unavail')); [...c.querySelectorAll('button')].find((b) => b.textContent.trim() === '详情').click(); })()`);
  await waitFor(`(() => {
    if (!document.querySelector('#modalMask').classList.contains('show')) return false;
    const body = document.querySelector('#modalBody');
    const b = [...body.querySelectorAll('button')].find((x) => x.textContent.includes('暂不可预约'));
    return b && b.disabled && /已认购/.test(body.textContent) && /暂不可预约看房/.test(body.textContent);
  })()`, '详情弹层禁用预约', 25000);
  check('#8 房源详情弹层对失效房源禁用预约并给出原因', true);
  await evalJS(`document.querySelector('#modalClose').click()`);

  await evalJS(`(() => { const c = [...document.querySelectorAll('#favList .unit-card')].find((x) => x.querySelector('.uc-unavail')); [...c.querySelectorAll('button')].find((b) => b.textContent.trim() === '取消收藏').click(); })()`);
  await waitFor(`document.querySelectorAll('#favList .unit-card').length === ${favBefore.length - 1}`, '取消收藏后列表刷新');
  const favAfter = (await nodeApi('/api/favorites')).json.data;
  const favIdsAfter = favAfter.map((d) => d.unit.id);
  check('#8 取消失效收藏后重新加载，其他收藏不受影响',
    !favIdsAfter.includes(favUnitId) && favIdsAfter.length === favIdsBefore.length - 1 &&
    favIdsBefore.filter((id) => id !== favUnitId).every((id) => favIdsAfter.includes(id)),
    `剩余 ${favIdsAfter.length} 条收藏`);

  await openView('#favorites');
  await waitFor(`document.querySelectorAll('#favList .unit-card').length === ${favIdsAfter.length}`, '重新打开收藏页');
  const favReload = await evalJS(`({ count: document.querySelectorAll('#favList .unit-card').length, unavail: document.querySelectorAll('#favList .uc-unavail').length, enabledBook: [...document.querySelectorAll('#favList .uc-foot button')].filter((b) => b.textContent.trim() === '预约看房' && !b.disabled).length })`);
  check('#8 重新打开收藏列表：失效项已移除、其余项均可预约', favReload.count === favIdsAfter.length && favReload.unavail === 0 && favReload.enabledBook === favIdsAfter.length, `卡片=${favReload.count}，启用预约=${favReload.enabledBook}`);

  // ============================================================
  // #9 预约记录按状态、看房日期、姓名查询（页面操作）
  // ============================================================
  await openView('#appointment');
  await waitFor(`document.querySelector('#apUnit').options.length > 1`, '预约页加载');
  const allRows = (await nodeApi('/api/appointments')).json.data;
  await waitFor(`document.querySelectorAll('#apList .appt-item').length === ${allRows.length}`, '默认全部预约加载');

  await evalJS(`(() => { const d = document.querySelector('#apDate'); d.value = '2026-10-02'; d.dispatchEvent(new Event('change', { bubbles: true })); })()`);
  const dateRows = (await nodeApi('/api/appointments?visit_date=2026-10-02')).json.data;
  await waitFor(`document.querySelectorAll('#apList .appt-item').length === ${dateRows.length}`, '按日期筛选刷新');
  const dateTextOk = await evalJS(`[...document.querySelectorAll('#apList .appt-item')].every((it) => /2026-10-02/.test(it.textContent))`);
  check('#9 页面按看房日期单条件筛选', dateRows.length > 0 && dateTextOk, `匹配 ${dateRows.length} 条`);

  await evalJS(`(() => { document.querySelector('#apNameFilter').value = ' 陈志明 '; document.querySelector('#btnApQuery').click(); })()`);
  const combo1Rows = (await nodeApi('/api/appointments?visit_date=2026-10-02&name=' + encodeURIComponent('陈志明'))).json.data;
  await waitFor(`document.querySelectorAll('#apList .appt-item').length === ${combo1Rows.length}`, '日期+姓名组合筛选刷新');
  const combo1TextOk = await evalJS(`[...document.querySelectorAll('#apList .appt-item')].every((it) => /2026-10-02/.test(it.textContent) && /陈志明/.test(it.textContent))`);
  check('#9 网页姓名输入去除首尾空白后与日期组合筛选', combo1Rows.length > 0 && combo1TextOk, `匹配 ${combo1Rows.length} 条`);

  await evalJS(`(() => { const s = document.querySelector('#apFilter'); s.value = '待确认'; s.dispatchEvent(new Event('change', { bubbles: true })); })()`);
  const combo2Rows = (await nodeApi('/api/appointments?status=' + encodeURIComponent('待确认') + '&visit_date=2026-10-02&name=' + encodeURIComponent('陈志明'))).json.data;
  await waitFor(`document.querySelectorAll('#apList .appt-item').length === ${combo2Rows.length}`, '状态+日期+姓名组合筛选刷新');
  check('#9 状态+看房日期+姓名三条件组合筛选', combo2Rows.length > 0, `匹配 ${combo2Rows.length} 条`);

  await evalJS(`(() => { document.querySelector('#apNameFilter').value = '不存在的看房人'; document.querySelector('#btnApQuery').click(); })()`);
  await waitFor(`(document.querySelector('#apList .empty-tip') || {}).textContent && /没有符合筛选条件/.test(document.querySelector('#apList .empty-tip').textContent)`, '无结果提示', 25000);
  const emptyTip = await evalJS(`document.querySelector('#apList .empty-tip').textContent`);
  check('#9 无匹配记录时展示无结果提示', /没有符合筛选条件的预约记录/.test(emptyTip), emptyTip);

  await evalJS(`document.querySelector('#btnApClear').click()`);
  await waitFor(`(() => { const s = document.querySelector('#apFilter').value, d = document.querySelector('#apDate').value, n = document.querySelector('#apNameFilter').value; return s === '' && d === '' && n === '' && document.querySelectorAll('#apList .appt-item').length === ${allRows.length}; })()`, '清空条件恢复全部记录');
  const firstRestored = await evalJS(`document.querySelector('#apList .appt-item').textContent`);
  check('#9 清空条件后恢复原有倒序列表（最新记录在首位）',
    firstRestored.includes(allRows[0].visitor_name) && firstRestored.includes(allRows[0].room_no),
    `共 ${allRows.length} 条`);

  // ============================================================
  // #10 默认演示数据保持不变
  // ============================================================
  const defaultAfter = Object.fromEntries(
    dataFiles.map((f) => [f, fs.readFileSync(path.join(DATA_SRC, f))]));
  const defaultSame = dataFiles.every((f) => defaultBefore[f].equals(defaultAfter[f]));
  check('#10 浏览器验证使用临时数据，默认演示数据未被修改', defaultSame, `${dataFiles.length} 个 JSON 文件逐字节一致`);

  console.log(`\n汇总：${checks - failures}/${checks} 项通过，失败 ${failures} 项`);
}

main()
  .catch((e) => {
    failures += 1;
    console.error('ERROR | ' + (e && e.stack ? e.stack : e));
  })
  .finally(async () => {
    await cleanup();
    process.exit(failures ? 1 : 0);
  });
