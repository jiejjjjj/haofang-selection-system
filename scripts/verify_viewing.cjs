// 由 verify_system.cjs viewing 启动，使用同一隔离 HTTP 服务和浏览器。
const assert = require('node:assert/strict');

module.exports = async function verifyViewing(p, output) {
  const url = new URL(p.url()).origin;
  p.on('dialog', (d) => d.accept());
  const shot = async (name) => {
    await p.waitForTimeout(500);
    await p.screenshot({ path: output + '/' + name + '.png' });
  };
  const click = (s) => p.locator(s).click();
  await click('[data-view="evaluate"]');
  for (const code of 'ABCDEF') {
    await p
      .locator('.layout-pick-item')
      .filter({ hasText: code + '户型' })
      .first()
      .click();
    await p
      .locator('#evResult h3')
      .filter({ hasText: code + '户型' })
      .waitFor();
    await click('#evResult .tour-open');
    await p.locator('dialog canvas').waitFor();
    await shot('plan-' + code);
    const count = await p.locator('.tour-label').count();
    assert.equal(count, await p.locator('.tour-map button').count());
    assert.ok(count >= 8);
    if (code === 'B') await p.locator('.tour-tools select').last().selectOption({ label: '现代灰岩' });
    await p.locator('.tour-label').filter({ hasText: '客厅' }).click();
    await p.locator('.tour-map .current').waitFor();
    if (code === 'A') {
      await shot('inside');
      await p.locator('.tour-tools select').last().selectOption({ label: '胡桃暖棕' });
      await click('.tour-tools button[title]');
      await shot('night');
      await p.mouse.move(720, 415);
      await p.mouse.down();
      await p.mouse.move(345, 420, { steps: 4 });
      await p.mouse.up();
      await shot('turn');
      await p.locator('.tour-map button').filter({ hasText: '主卧' }).click();
      assert.match(await p.locator('.tour header span').innerText(), /主卧/);
      await p.getByText('返回鸟瞰').click();
      await p.getByRole('button', { name: '放大' }).click();
      await p.mouse.move(700, 270);
      await p.mouse.down();
      await p.mouse.move(500, 240, { steps: 5 });
      await p.mouse.up();
      await shot('rotated');
    }
    await click('.tour header button');
    await p.locator('.tour').waitFor({ state: 'detached' });
    console.log('OK', code);
  }
  await p.setViewportSize({ width: 390, height: 844 });
  await click('#evResult .tour-open');
  await p.locator('.tour-label').first().waitFor();
  await shot('mobile');
  await p.locator('.tour-label').filter({ hasText: '客厅' }).click();
  await shot('small-inside');
  await p.keyboard.press('Escape');
  await p.setViewportSize({ width: 1280, height: 830 });
  const units = (await (await p.request.get(url + '/api/units?status=在售')).json()).data.items;
  const uid = units[0].unit.id;
  await p.goto(url + '/?intent#unit=' + uid);
  await click('#modalMask .tour-open');
  await p.locator('.tour canvas').waitFor();
  await p.keyboard.press('Escape');
  await p.getByText('意向选房', { exact: true }).click();
  await p.getByText('取消意向', { exact: true }).last().waitFor();
  await click('#modalClose');
  await p.goto(url + '/?records#pick');
  await p.locator('.intent-row').waitFor();
  await shot('intent');
  await click('.intent-row .btn-ghost');
  await p.locator('.intent-row').waitFor({ state: 'detached' });
  await p.goto(url + '/?book#unit=' + uid);
  await p.locator('#modalMask .btn-primary').filter({ hasText: '预约看房' }).click();
  await p.waitForFunction((id) => document.querySelector('#apUnit').value === id, uid);
  await p.fill('#apName', '演示访客');
  await p.fill('#apPhone', '13800000000');
  const now = new Date(Date.now() + 20 * 60000);
  await p.fill('#apTime', new Date(+now - now.getTimezoneOffset() * 60000).toISOString().slice(0, 16));
  await click('#btnAppointment');
  await p.locator('#visitReminder').waitFor();
  await shot('reminder');
  await click('#visitReminder button');
  await click('[data-view=home]');
  await click('#inbox summary');
  await shot('inbox');
  await click('#readAll');
  await p.getByText('暂无未读').waitFor();
  await p.reload();
  await p.getByText('暂无未读').waitFor();
  assert.equal(await p.locator('#visitReminder').count(), 0);
  await click('[data-view=appointment]');
  await p.locator('.appt-item').filter({ hasText: '演示访客' }).getByText('取消预约').click();
  await p
    .locator('.appt-item')
    .filter({ hasText: '演示访客' })
    .getByText('已取消', { exact: true })
    .waitFor();
  await click('[data-view=home]');
  await p.getByText('1 条未读', { exact: true }).waitFor();
  assert.equal(await p.locator('#visitReminder').count(), 0);
};
