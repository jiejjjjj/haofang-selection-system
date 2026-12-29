// node scripts/verify_system.cjs journey — 由隔离服务提供数据，使用与前端相同的几何算法。
const assert = require('node:assert/strict');

module.exports = async function journey(page, output) {
  const url = new URL(page.url()).origin;
  const { walls } = await import('../frontend/js/tour/plan.js');
  const { viewpoint, direction } = await import('../frontend/js/tour/position.js');
  const api = async (path) => (await (await page.request.get(url + '/api/' + path)).json()).data;
  const layouts = await api('layouts'),
    units = (await api('units?page_size=1000')).items.map((x) => x.unit);
  const scenes = new Set(),
    plans = new Set();
  for (const l of layouts) {
    const edges = walls(l);
    assert.equal(edges.filter((e) => e.kind === 'entry').length, 1);
    assert.equal(edges.filter((e) => ['door', 'slider'].includes(e.kind)).length, l.rooms.length - 1);
    assert.equal(
      edges.filter((e) => e.kind === 'window').length,
      l.rooms.reduce((n, r) => n + r.windows, 0),
    );
    assert.ok(edges.every((e) => e.end > e.start));
    // 分割后墙段总长 = 外周长 + 全部共墙长度。
    const expected = l.width + l.depth + l.rooms.reduce((n, r) => n + r.w + r.h, 0);
    assert.ok(Math.abs(edges.reduce((n, e) => n + e.end - e.start, 0) - expected) < 0.001, l.id);
    plans.add(JSON.stringify(edges));
  }
  for (const u of units) {
    const l = layouts.find((l) => l.id === u.layout_id);
    assert.equal(u.project_id, l.project_id);
    const v = viewpoint(l, u);
    assert.equal(
      direction(v.rotation + v.roomAngles[l.rooms.findIndex((r) => r.name === '客厅')]),
      u.orientation,
    );
    assert.equal(v.elevation, (u.floor - 1) * 3);
    scenes.add(JSON.stringify([l.id, v.kind, v.rotation, v.elevation, v.offsetX, v.offsetZ]));
  }
  assert.equal(plans.size, 20);
  assert.equal(scenes.size, 780);
  console.log(plans.size, 'plans /', scenes.size, 'unique scene parameters');
  const click = (s) => page.locator(s).click();
  const shot = async (name) => {
    await page.waitForTimeout(350);
    await page.screenshot({ path: output + '/' + name + '.png' });
  };
  await page.setViewportSize({ width: 1366, height: 800 });
  await page.getByText('浏览楼盘房源').click();
  await page.locator('.unit-card').first().waitFor();
  await page.fill('#fPriceMax', '120');
  await page.selectOption('#fStatus', '在售');
  await click('#btnSearch');
  const first = page.locator('#unitList .unit-card').first();
  await first.waitFor();
  await shot('search');
  assert.ok((await first.boundingBox()).y < 280);
  const prev = await page.evaluate(() => scrollY);
  await first.locator('.quick-tour').click();
  await page.locator('.tour-label').filter({ hasText: '客厅' }).click();
  const header = await page.locator('.tour header').innerText();
  await click('.tour-book');
  await page.waitForFunction(() => document.querySelector('#apUnit').value !== '');
  const selected = await page.locator('#apUnit option:checked').innerText();
  assert.ok(selected.includes(header.match(/\d+室/)[0]));
  await click('#backToListing');
  await first.waitFor();
  assert.equal(await page.inputValue('#fPriceMax'), '120');
  console.log('scroll before / after', prev, await page.evaluate(() => scrollY));
  assert.ok(Math.abs((await page.evaluate(() => scrollY)) - prev) < 6);
  await first.getByText('详情', { exact: true }).click();
  const book = page.locator('#modalBody').getByText('预约看房', { exact: true });
  await book.waitFor();
  console.log('booking button y', (await book.boundingBox()).y);
  assert.ok((await book.boundingBox()).y < 600);
  await shot('detail-new');
  await click('#modalClose');
  await click('#onePerLayout');
  await page.locator('.matching').first().waitFor();
  const kinds = await page
    .locator('#unitList .unit-card')
    .evaluateAll((cards) => cards.map((c) => c.dataset.layout));
  assert.equal(new Set(kinds).size, kinds.length);
  const desired = kinds[0];
  await first.locator('.pick-layout').click();
  await page.locator('#unitList .unit-card').nth(1).locator('.pick-layout').click();
  await shot('shortlist');
  await click('#shortlistGo');
  await page.locator('.cmp-table').first().waitFor();
  await page.locator('#compareResult').getByText('查看在售房源').first().click();
  await first.waitFor();
  assert.equal(await page.inputValue('#fLayout'), desired);
  assert.equal(await page.inputValue('#fStatus'), '在售');
  assert.equal(await first.getAttribute('data-layout'), desired);
  await click('#shortlistClear');
  console.log('PASS search, direct 3D, booking, return, comparison, available homes');
  await click('[data-view=evaluate]');
  for (const l of layouts) {
    await click('.layout-pick-item[data-layout-id="' + l.id + '"]');
    await page.locator('#evResult h3').filter({ hasText: l.name }).waitFor();
    await page
      .locator('#evResult .floorplan-wrap')
      .screenshot({ path: output + '/floor-' + l.id + '.png' });
    await click('#evResult .tour-open');
    await page.locator('.tour-label').first().waitFor();
    assert.equal(await page.locator('.tour-label').count(), l.rooms.length);
    await shot('layout-' + l.id);
    await page.locator('.tour-label').filter({ hasText: '客厅' }).click();
    await page.locator('.tour-map .current').waitFor();
    await click('.tour header button');
    await page.locator('.tour').waitFor({ state: 'detached' });
  }
  console.log('PASS all 20 interactive plans');
  for (const [id, name] of [
    ['U00110101', 'lake-low'],
    ['U00112601', 'lake-high'],
    ['U00112603', 'lake-southwest'],
    ['U00211801', 'park'],
    ['U00311401', 'town'],
    ['U00412201', 'river'],
  ]) {
    const u = units.find((u) => u.id === id);
    await page.goto(url + '/?sample=' + name + '#unit=' + id);
    await click('#modalMask .tour-open');
    await page.locator('.tour-label').filter({ hasText: '客厅' }).click();
    await page.locator('.tour-map .current').waitFor();
    const text = await page.locator('.tour header').innerText();
    assert.ok(text.includes(u.floor + '层 · ' + u.orientation + '向'));
    await shot(name + '-living');
    await page.locator('.tour-tools').getByText('阳台看景').click();
    assert.equal(await page.locator('.tour-map .current').innerText(), '阳台');
    assert.equal(await page.locator('.tour-compass').innerText(), '视线朝' + u.orientation);
    await shot(name);
    await click('.tour header button');
  }
  console.log('PASS four settings and different floors');
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(url + '/?mobile#projects');
  await first.waitFor();
  await first.locator('.quick-tour').click();
  await page.locator('.tour-label').filter({ hasText: '客厅' }).click();
  await shot('mobile-journey');
  assert.ok(await page.locator('.tour').evaluate((el) => el.scrollWidth <= el.clientWidth));
};
