// 通过 verify_system.cjs 运行。先截留旧响应，等新结果可见后再放行。
const assert = require('node:assert/strict');

module.exports = async function verify(page, mode, output) {
  const go = view => page.click('[data-view="' + view + '"]');
  const see = selector => page.locator(selector).first().waitFor();
  const get = async path => (await (await page.request.get(new URL(path, page.url()).href)).json()).data;
  const values = id => page.locator(id + ' option').evaluateAll(opts => opts.map(o => o.value).filter(Boolean));
  const shot = (name, options) => page.screenshot({
    path: output + '/' + name + '.png', animations: 'disabled', ...options,
  });
  const once = (match, handler) => page.route(match, handler, { times: 1 });
  const empty = route => route.fulfill({ json: { ok: true, success: true, data: [] } });
  const fail = route => route.fulfill({ status: 503, json: { ok: false, message: '模拟失败' } });

  async function delayed(match, first, latest, modify) {
    let release;
    const gate = new Promise(resolve => { release = resolve; });
    await once(match, async route => {
      const response = await route.fetch();
      const json = await response.json();
      if (modify) modify(json);
      await gate;
      await route.fulfill({ response, json });
    });
    const done = page.waitForResponse(match);
    await Promise.all([page.waitForRequest(match), first()]);
    try { await latest(); } finally { release(); }
    await (await done).finished();
    await page.waitForLoadState('networkidle');
  }

  if (mode === 'home') {
    const ov = await get('/api/overview');
    assert.deepEqual((await get('/api/admin/dashboard')).overview, ov);
    assert.ok((await page.innerText('#homeStats')).includes('房源总数 ' + ov.unit_count + ' 套'));
    assert.equal((await values('#rankAlgo')).length, 6);
    for (const [name, n] of Object.entries(ov.by_status)) {
      assert.ok((await page.innerText('#homeStatus')).includes(name + ' ' + n + ' 套'));
    }
    await delayed('**/layouts/rank?*algorithm=heap', () => page.selectOption('#rankAlgo', 'heap'),
      async () => {
        await page.selectOption('#rankAlgo', 'merge');
        await see('.rank-row');
      }, json => { json.data[0].name = '过期排行'; });
    assert.equal(await page.locator('.rank-row').count(), 10);
    assert.ok(!(await page.innerText('#rankList')).includes('过期排行'));
    await once('**/layouts/rank?*', empty);
    await page.click('#rankRefresh');
    await see('#rankList .empty-tip');
    await once('**/layouts/rank?*', fail);
    await page.click('#rankRefresh');
    await see('#rankList :text("模拟失败")');
    await page.click('#rankRefresh');
    await see('.rank-row');
    await once('**/api/overview', fail);
    await go('home');
    await page.click('#homeStatus button');
    await see('#homeStats .stat-card');
    assert.equal(await page.locator('#dimChart .bar-row').count(), ov.dim_avg.length);
    assert.equal(await page.locator('.rank-row').count(), 10);
    await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'instant' }));
    await shot('home', { fullPage: true });
    await go('admin');
    await see('#adminStatusChart .bar-row');
    assert.equal(Number(await page.locator('#adminStats .v').first().innerText()), ov.unit_count);
    for (const row of await page.locator('#adminStatusChart .bar-row').all()) {
      assert.equal(await row.locator('.bar-value').innerText(), ov.by_status[await row.locator('.bar-label').innerText()] + ' 套');
    }
    await page.click('#btnAdminRefresh');
    await page.waitForLoadState('networkidle');
    assert.equal(await page.locator('#adminStatusChart .bar-row').count(), Object.keys(ov.by_status).length);
    await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'instant' }));
    await shot('admin', { clip: { x: 0, y: 0, width: 1440, height: 470 } });
  } else if (mode === 'projects') {
    await go('projects');
    await see('#unitList .unit-card');
    await page.selectOption('#fStatus', '在售');
    await page.fill('#fPriceMin', '10');
    await page.selectOption('#fBuilding', { index: 1 });
    await page.selectOption('#fLayout', { index: 1 });
    const choose = id => page.selectOption('#fProject', id);
    await delayed('**/layouts?project_id=P001', () => choose('P001'), async () => {
      await choose('P002');
      await see('#unitList .unit-card');
    });
    const expected = (await get('/api/projects/P002')).name;
    for (const [id, api] of [['#fBuilding', 'buildings'], ['#fLayout', 'layouts']]) {
      assert.equal(await page.inputValue(id), '');
      assert.deepEqual(await values(id), (await get('/api/' + api + '?project_id=P002')).map(x => x.id));
    }
    assert.ok((await page.locator('#unitList .sub').allTextContents()).every(t => t.includes(expected)));
    await page.click('#unitPager button:text("下一页")');
    await see('.pg-info:text("第 2")');
    await delayed('**/units?project_id=P003&*', () => choose('P003'), async () => {
      await choose('P002');
      await see('#unitList .unit-card');
    });
    assert.equal(await page.locator('#unitPager button.active').innerText(), '1');
    assert.ok((await page.locator('#unitList .sub').allTextContents()).every(t => t.includes(expected)));
    await page.locator('#unitList button:text("详情")').first().click();
    await see('#modalBody .ev-head');
    await page.click('#modalClose');
    assert.equal(await page.inputValue('#fStatus'), '在售');
    assert.equal(await page.inputValue('#fPriceMin'), '10');
    await page.evaluate(() => document.querySelector('#unitFilter').parentElement.scrollIntoView({ behavior: 'instant' }));
    await page.evaluate(() => window.scrollBy({ top: -80, behavior: 'instant' }));
    await shot('projects');
    await page.click('#btnReset');
    await see('#unitList .unit-card');
    for (const field of ['#fProject', '#fBuilding', '#fLayout', '#fStatus', '#fPriceMin']) {
      assert.equal(await page.inputValue(field), '');
    }
    assert.equal(await page.inputValue('#fAlgorithm'), 'quick');
  } else if (mode === 'grid') {
    await go('pick');
    await see('.unit-chip');
    const [a, b] = await values('#pickBuilding');
    const choose = id => page.selectOption('#pickBuilding', id);
    await delayed('**/buildings/' + b + '/grid', () => choose(b), async () => {
      await choose(a);
      await see('.unit-chip');
    });
    const g = await get('/api/buildings/' + a + '/grid');
    const cells = g.floors.flatMap(f => f.units);
    assert.deepEqual(await page.locator('.unit-chip').evaluateAll(nodes =>
      nodes.map(n => [n.dataset.unitId, n.querySelector('.rn').textContent, n.classList[1]])),
    cells.map(c => [c.unit_id, c.room_no, 'st-' + c.status]));
    assert.equal(await page.innerText('#pickStats b'), String(g.stats.available));
    await shot('grid');
    await Promise.all([page.waitForResponse('**/units/' + cells[0].unit_id), page.locator('.unit-chip').first().click()]);
    await see('#modalBody .ev-head');
    await page.click('#modalClose');
    await once('**/buildings/*/grid', fail);
    await choose(b);
    await see('#buildingView :text("模拟失败")');
    assert.equal(await page.innerText('#pickStats'), '');
    await choose(a);
    await see('.unit-chip');
    await once('**/buildings?project_id=*', empty);
    await page.selectOption('#pickProject', { index: 1 });
    await see('#buildingView .empty-tip');
    assert.equal(await page.innerText('#pickStats'), '');
    assert.equal(await page.locator('.unit-chip').count(), 0);
  } else throw Error('参数应为 home、projects 或 grid');
};
