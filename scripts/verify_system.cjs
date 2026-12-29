// 在仓库根目录执行。仅操作临时服务，依赖 playwright-core 和 Edge。
const { chromium } = require('playwright-core');
const { spawn } = require('node:child_process');
const { once } = require('node:events');
const { createInterface } = require('node:readline');
const { mkdirSync, readFileSync, writeFileSync } = require('node:fs');
const assert = require('node:assert/strict');
const output = 'output/playwright/system';
mkdirSync(output, { recursive: true });
const log = [];
function record(message) {
  console.log(message);
  log.push(message);
  writeFileSync(output + '/' + (process.argv[2] || 'system') + '-steps.txt', log.join('\n') + '\n');
}

function check(doc) {
  assert.equal(doc.ok, true);
  assert.equal(doc.success, true);
  assert.equal(doc.code, 200);
  assert.ok(doc.message && doc.data != null);
  return doc.data;
}

async function flow(page) {
  const go = view => page.click('[data-view="' + view + '"]');
  const see = selector => page.locator(selector).first().waitFor();
  async function action(method, path, trigger) {
    const [response] = await Promise.all([
      page.waitForResponse(r => r.request().method() === method && new URL(r.url()).pathname === path),
      trigger(),
    ]);
    assert.equal(response.status(), 200);
    return check(await response.json());
  }

  await go('projects');
  await see('#unitList .unit-card');
  await page.selectOption('#fStatus', '在售');
  await page.selectOption('#fSortBy', 'price');
  await page.selectOption('#fOrder', 'asc');
  const rows = await action('GET', '/api/units', () => page.click('#btnSearch'));
  assert.ok(rows.items.length && rows.items.every(({ unit }, i, list) =>
    unit.status === '在售' && (!i || unit.total_price >= list[i - 1].unit.total_price)));
  const u = rows.items[0].unit;
  record('在售总价升序，跟踪 ' + u.id + ' / ' + u.building_id + ' / ' + u.room_no);

  await go('pick');
  await see('.unit-chip');
  if (await page.inputValue('#pickProject') !== u.project_id) {
    await page.selectOption('#pickProject', u.project_id);
    await page.locator('#pickBuilding option[value="' + u.building_id + '"]').waitFor({ state: 'attached' });
  }
  if (await page.inputValue('#pickBuilding') !== u.building_id) {
    await action('GET', '/api/buildings/' + u.building_id + '/grid',
      () => page.selectOption('#pickBuilding', u.building_id));
  }
  const chip = page.locator('.unit-chip.st-在售').filter({
    has: page.getByText(u.room_no, { exact: true }),
  });
  const detail = await action('GET', '/api/units/' + u.id, () => chip.click());
  assert.deepEqual(detail.unit, u);
  await see('#modalBody .ev-dim');
  assert.ok((await page.innerText('#modalBody .ev-head h3')).includes(u.room_no));
  await action('POST', '/api/favorites', () => page.click('#modalBody button:text-is("收藏")'));
  await page.click('#modalClose');
  const favorites = await action('GET', '/api/favorites', () => go('favorites'));
  const index = favorites.findIndex(item => item.unit.id === u.id);
  assert.notEqual(index, -1);
  await page.locator('#favList .unit-card').nth(index).getByText('预约看房').click();
  await page.waitForFunction(id => document.querySelector('#apUnit').value === id, u.id);
  record('楼层网格、详情、收藏和预约预选 ID 一致');
  await page.fill('#apName', '流程验收');
  await page.fill('#apPhone', '13800000001');
  await page.fill('#apTime', '2099-12-31T10:00');
  const { appointment } = await action('POST', '/api/appointments', () => page.click('#btnAppointment'));
  assert.equal(appointment.unit_id, u.id);
  await see('#apMsg.ok');
  await go('admin');
  const row = page.locator('#adminApptList .appt-item').filter({ hasText: '流程验收' });
  await action('PUT', '/api/appointments/' + appointment.id, () => row.getByText('确认', { exact: true }).click());
  await row.getByText('已确认', { exact: true }).waitFor();
  const after = await action('GET', '/api/appointments', () => page.reload({ waitUntil: 'networkidle' }));
  await row.getByText('已确认', { exact: true }).waitFor();
  assert.equal(after.find(a => a.id === appointment.id && a.unit_id === u.id).status, '已确认');
  record('后台确认并刷新复查 ' + appointment.id);

  const evaluation = await action('GET', '/api/layouts/L001/evaluate', () => go('evaluate'));
  await see('#evResult .ev-head');
  assert.equal(Number(await page.textContent('#evResult .ev-score-big .n')), evaluation.total);
  await go('compare');
  await page.locator('.cmp-card').first().click();
  await see('.cmp-card.on');
  const report = await action('POST', '/api/layouts/compare', () => page.locator('.cmp-card').nth(1).click());
  await see('.cmp-table');
  const [file] = await Promise.all([page.waitForEvent('download'), page.click('#btnExportCompare')]);
  await file.saveAs(output + '/comparison.txt');
  const content = readFileSync(output + '/comparison.txt', 'utf8');
  assert.equal(report.ranking.length, 2);
  for (const r of report.ranking) assert.ok(content.includes(r.layout_name + ' — ' + r.total + ' 分'));
  assert.ok(content.includes(report.report_text));
  record('核对评估分数 ' + evaluation.total + '，下载并核对两户型排名、分数与报告正文');
  const advice = await action('POST', '/api/advisor/recommend', () => go('advisor'));
  const target = advice.recommendations[0].unit;
  const fromAdvice = await action('GET', '/api/units/' + target.id,
    () => page.locator('.rec-item').first().getByText('查看房源').click());
  assert.equal(fromAdvice.unit.id, target.id);
  await see('#modalBody .ev-dim');
  assert.ok((await page.innerText('#modalBody .ev-head h3')).includes(target.room_no));
  record('推荐首项跳转详情 ' + target.id);
}

async function run() {
  const server = spawn('python', ['-B', '-u', '-X', 'utf8', '-c', [
    'import sys, tempfile, threading',
    'from pathlib import Path',
    'from backend.api.server import serve, HaoFangService',
    'from backend.repositories.json_store import Repository',
    'with tempfile.TemporaryDirectory() as tmp:',
    '    service = HaoFangService(Repository.at(Path(tmp)))',
    '    service.seed()',
    '    with serve("127.0.0.1", 0, service=service) as http:',
    '        t = threading.Thread(target=http.serve_forever, daemon=True)',
    '        t.start()',
    '        sys.stdin.read()',
    '        http.shutdown()',
    '        t.join()',
  ].join('\n')], { windowsHide: true, stdio: ['pipe', 'pipe', 'inherit'] });
  const exited = once(server, 'exit');
  const lines = createInterface({ input: server.stdout });
  let browser;
  try {
    const [line] = await Promise.race([once(lines, 'line'), exited]);
    const url = line.match(/http:\/\/127\.0\.0\.1:\d+\//)[0];
    browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || 'msedge' });
    record('Node ' + process.version + ' / Chromium ' + browser.version());
    const page = await browser.newPage({ viewport: { width: 1440, height: 960 } });
    const errors = [];
    page.setDefaultTimeout(10000);
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(url, { waitUntil: 'networkidle' });
    const mode = process.argv[2];
    if (mode === 'journey') await require('./verify_journey.cjs')(page, output);
    else if (mode === 'viewing') await require('./verify_viewing.cjs')(page, output);
    else if (mode) await require('./verify_catalog.cjs')(page, mode, output);
    else await flow(page);
    assert.deepEqual(errors, []);
    record('PASS ' + (mode || 'system'));
  } finally {
    server.stdin.end();
    if (browser) await browser.close();
    await exited;
  }
}

run().catch(e => {
  record('FAIL ' + e.stack);
  process.exitCode = 1;
});
