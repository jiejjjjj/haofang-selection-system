#!/usr/bin/env node
/**
 * 评估、对比与推荐页面浏览器回归验证（对应 Issue #3 #6 #11 #12 #13 #14）。
 *
 * 运行：node scripts/verify_decision_ui.mjs
 * 依赖：Node 22+（内置 fetch / WebSocket）、Python、本机 Edge 或 Chrome。
 * 隔离方式：使用临时目录初始化固定种子数据，不触碰默认演示数据。
 */
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const EDGE_CANDIDATES = [
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
];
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

  async evalJs(expression) {
    const res = await this.send('Runtime.evaluate', {
      expression,
      awaitPromise: true,
      returnByValue: true,
    });
    if (res.exceptionDetails) {
      throw new Error(res.exceptionDetails.text || JSON.stringify(res.exceptionDetails));
    }
    return res.result ? res.result.value : undefined;
  }

  async waitFor(fnExpr, timeoutMs = 10000) {
    const end = Date.now() + timeoutMs;
    while (Date.now() < end) {
      const ok = await this.evalJs(`Boolean(${fnExpr})`);
      if (ok) return true;
      await sleep(100);
    }
    return false;
  }

  close() {
    try { this.ws.close(); } catch {}
  }
}

async function startServer(tmpDir, port) {
  const code = `
import sys
from pathlib import Path
from backend.api.server import serve
from backend.repositories.json_store import Repository
from backend.services.haofang_service import HaoFangService
service = HaoFangService(Repository.at(Path(sys.argv[1])))
service.seed()
srv = serve('127.0.0.1', int(sys.argv[2]), service=service)
print('READY', flush=True)
srv.serve_forever()
`;
  const proc = spawn('python', ['-B', '-u', '-X', 'utf8', '-c', code, path.join(tmpDir, 'data'), String(port)], {
    cwd: ROOT,
    stdio: ['ignore', 'pipe', 'pipe'],
    windowsHide: true,
  });
  let ready = false;
  let stderr = '';
  proc.stderr.on('data', (d) => { stderr += d.toString(); });
  await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error('服务启动超时: ' + stderr)), 10000);
    proc.stdout.on('data', (d) => {
      if (d.toString().includes('READY')) {
        ready = true;
        clearTimeout(timer);
        resolve();
      }
    });
    proc.on('exit', (code2) => {
      if (!ready) { clearTimeout(timer); reject(new Error(`服务异常退出(${code2}): ${stderr}`)); }
    });
  });
  return proc;
}

async function main() {
  const browserBin = EDGE_CANDIDATES.find((p) => fs.existsSync(p));
  if (!browserBin) throw new Error('未找到本机 Edge 或 Chrome');

  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'haofang-decision-ui-'));
  const profileDir = path.join(tmpDir, 'edge-profile');
  const port = await getFreePort();
  const debugPort = await getFreePort();
  const baseUrl = `http://127.0.0.1:${port}/`;

  let srv = null;
  let browser = null;
  let cdp = null;

  try {
    srv = await startServer(tmpDir, port);
    browser = spawn(browserBin, [
      '--headless=new',
      `--remote-debugging-port=${debugPort}`,
      `--user-data-dir=${profileDir}`,
      '--no-first-run',
      '--no-default-browser-check',
      '--window-size=1440,960',
      baseUrl,
    ], { stdio: 'ignore', windowsHide: true });

    let pageTarget = null;
    for (let i = 0; i < 60; i++) {
      try {
        const resp = await fetch(`http://127.0.0.1:${debugPort}/json/list`);
        const targets = await resp.json();
        pageTarget = targets.find((t) => t.type === 'page' && t.webSocketDebuggerUrl);
        if (pageTarget) break;
      } catch {}
      await sleep(150);
    }
    if (!pageTarget) throw new Error('无法连接浏览器调试端口');

    cdp = new CDP(pageTarget.webSocketDebuggerUrl);
    await cdp.open();
    await cdp.send('Page.enable');
    await cdp.send('Runtime.enable');

    await cdp.waitFor("document.querySelector('#homeStats .stat-card')");

    // ===== #3 & #11：评估页首次进入显示 6 项权重，修改后切换再切回一致，恢复默认还原 =====
    await cdp.evalJs("document.querySelector('.nav-item[data-view=\"evaluate\"]').click()");
    await cdp.waitFor("document.querySelectorAll('#evWeights input[type=\"range\"]').length === 6 && document.querySelector('#evResult .ev-score-big .n')");

    const initEv = await cdp.evalJs(`(() => ({
      sliderCount: document.querySelectorAll('#evWeights input[type="range"]').length,
      projectCount: document.querySelectorAll('#evProject option').length,
      layoutId: window.__state.evLayoutId,
      defaultScore: Number(document.querySelector('#evResult .ev-score-big .n').textContent),
      sumText: document.querySelector('#weightSum').textContent,
    }))()`);
    check('#3 首次进入评估页直接显示 6 项权重滑块', initEv.sliderCount === 6 && initEv.projectCount > 1, JSON.stringify(initEv));

    // 修改采光权重为 50%，检查归一化提示与按钮行为
    await cdp.evalJs(`(() => {
      const r = document.querySelector('#evWeights input[data-weight-key="daylight"]');
      r.value = '50';
      r.dispatchEvent(new Event('input', { bubbles: true }));
    })()`);
    const afterSlide = await cdp.evalJs(`({
      sumText: document.querySelector('#weightSum').textContent,
      daylightText: document.querySelector('#evWeights .weight-val').textContent,
    })`);
    check('#11 修改权重后页面提示包含归一化实际权重', afterSlide.sumText.includes('归一化') && afterSlide.daylightText.includes('实际'), JSON.stringify(afterSlide));

    // 应用权重
    await cdp.evalJs("document.querySelector('#btnApplyWeights').click()");
    await cdp.waitFor("window.__state.evAppliedWeights !== null && document.querySelector('#evResult .ev-score-big .n')");
    const scoreAppliedFirst = await cdp.evalJs("Number(document.querySelector('#evResult .ev-score-big .n').textContent)");

    // 切换到第二个户型再切回第一个户型
    const secondLid = await cdp.evalJs("document.querySelectorAll('#evLayoutList .layout-pick-item')[1].dataset.layoutId");
    await cdp.evalJs(`document.querySelector('#evLayoutList .layout-pick-item[data-layout-id="${secondLid}"]').click()`);
    await cdp.waitFor(`window.__state.evLayoutId === '${secondLid}' && document.querySelector('#evResult .ev-score-big .n')`);
    await sleep(250);
    await cdp.evalJs(`document.querySelector('#evLayoutList .layout-pick-item[data-layout-id="${initEv.layoutId}"]').click()`);
    await cdp.waitFor(`window.__state.evLayoutId === '${initEv.layoutId}' && document.querySelector('#evResult .ev-score-big .n')`);
    await sleep(250);
    const backState = await cdp.evalJs(`({
      sliderVal: document.querySelector('#evWeights input[data-weight-key="daylight"]').value,
      score: Number(document.querySelector('#evResult .ev-score-big .n').textContent),
    })`);
    check('#3 切换户型再切回后权重控件与评分保持一致', backState.sliderVal === '50' && backState.score === scoreAppliedFirst, JSON.stringify({ scoreAppliedFirst, backState }));

    // 恢复默认权重
    await cdp.evalJs("document.querySelector('#btnResetWeights').click()");
    await cdp.waitFor("window.__state.evAppliedWeights === null && document.querySelector('#evResult .ev-score-big .n')");
    await sleep(250);
    const resetState = await cdp.evalJs(`({
      sliderVal: document.querySelector('#evWeights input[data-weight-key="daylight"]').value,
      score: Number(document.querySelector('#evResult .ev-score-big .n').textContent),
    })`);
    check('#3 恢复默认后控件与评分恢复默认值', resetState.sliderVal === '24' && resetState.score === initEv.defaultScore, JSON.stringify({ defaultScore: initEv.defaultScore, resetState }));

    // ===== #6 & #12：分享链接进入 -> 清空 -> 刷新仍为空；移除户型旧报告失效且导出禁用；重选导出仅含新户型 =====
    await cdp.send('Page.navigate', { url: 'about:blank' });
    await sleep(150);
    await cdp.send('Page.navigate', { url: `${baseUrl}#compare=L001,L002` });
    await cdp.waitFor("document.querySelectorAll('#compareResult .cmp-table').length >= 2 && !document.querySelector('#btnExportCompare').disabled");

    const fromShare = await cdp.evalJs(`(() => {
      const headers = Array.from(document.querySelectorAll('#compareResult .cmp-table')[1].querySelectorAll('thead th')).map(th => th.textContent);
      return {
        ids: window.__state.compareIds,
        exportDisabled: document.querySelector('#btnExportCompare').disabled,
        dimHeaders: headers,
      };
    })()`);
    check('#12 对比页展示分维度差值与领先户型列', fromShare.dimHeaders.includes('最高-最低差值') && fromShare.dimHeaders.includes('领先户型'), JSON.stringify(fromShare.dimHeaders));

    // 移除一个户型，验证旧报告消失且导出按钮禁用
    await cdp.evalJs("document.querySelector('#comparePicker .cmp-card[data-layout-id=\"L002\"]').click()");
    await cdp.waitFor("window.__state.compareIds.length === 1 && document.querySelector('#btnExportCompare').disabled");
    const afterRemove = await cdp.evalJs(`({
      ids: window.__state.compareIds,
      hasTable: Boolean(document.querySelector('#compareResult .cmp-table')),
      exportDisabled: document.querySelector('#btnExportCompare').disabled,
      compareResultNull: window.__state.compareResult === null,
    })`);
    check('#6 移除一个户型后旧报告消失且导出不可用', !afterRemove.hasTable && afterRemove.exportDisabled && afterRemove.compareResultNull, JSON.stringify(afterRemove));

    // 重新通过分享链接进入，清空选择后刷新页面，确认刷新后仍为空
    await cdp.send('Page.navigate', { url: 'about:blank' });
    await sleep(150);
    await cdp.send('Page.navigate', { url: `${baseUrl}#compare=L001,L002` });
    await cdp.waitFor("document.querySelectorAll('#compareResult .cmp-table').length >= 2");
    await cdp.evalJs("document.querySelector('#btnClearCompare').click()");
    await cdp.waitFor("window.__state.compareIds.length === 0 && location.hash === '#compare'");
    await cdp.send('Page.reload', { ignoreCache: true });
    await cdp.waitFor("document.querySelector('#comparePicker .cmp-card')");
    await sleep(300);
    const afterReload = await cdp.evalJs(`({
      hash: location.hash,
      ids: window.__state.compareIds,
      exportDisabled: document.querySelector('#btnExportCompare').disabled,
    })`);
    check('#6 分享链接清空后刷新仍为空', afterReload.hash === '#compare' && afterReload.ids.length === 0 && afterReload.exportDisabled, JSON.stringify(afterReload));

    // 选择新的一组户型 L004, L006（名称与 L001/L002 完全不同）并拦截导出 Blob 内容，核对只含新户型
    await cdp.evalJs(`(() => {
      window.__lastExportText = null;
      const OrigBlob = window.Blob;
      window.Blob = function(parts, opts) {
        if (opts && String(opts.type || '').includes('text/plain')) {
          window.__lastExportText = parts.join('');
        }
        return new OrigBlob(parts, opts);
      };
      document.querySelector('#comparePicker .cmp-card[data-layout-id="L004"]').click();
    })()`);
    await cdp.waitFor("window.__state.compareIds.includes('L004')");
    await cdp.evalJs("document.querySelector('#comparePicker .cmp-card[data-layout-id=\"L006\"]').click()");
    await cdp.waitFor("document.querySelectorAll('#compareResult .cmp-table').length >= 2 && !document.querySelector('#btnExportCompare').disabled");
    await cdp.evalJs("document.querySelector('#btnExportCompare').click()");
    const exportCheck = await cdp.evalJs(`(() => {
      const names = window.__state.compareResult.layouts.map(l => l.name);
      const oldNames = window.__state.layouts.filter(l => l.id === 'L001' || l.id === 'L002').map(l => l.name);
      const txt = window.__lastExportText || '';
      return {
        ids: window.__state.compareIds,
        hasNew: names.every(n => txt.includes(n)),
        hasOld: oldNames.some(n => txt.includes(n)),
        hasGapSection: txt.includes('分维度差距与领先户型'),
      };
    })()`);
    check('#6 & #12 重选新户型后导出文件仅含新户型且含分维度差距', exportCheck.ids.join(',') === 'L004,L006' && exportCheck.hasNew && !exportCheck.hasOld && exportCheck.hasGapSection, JSON.stringify(exportCheck));

    // ===== #13：顾问页展示匹配依据与需权衡条件，无匹配时展示空状态 =====
    await cdp.evalJs("document.querySelector('.nav-item[data-view=\"advisor\"]').click()");
    await cdp.waitFor("document.querySelectorAll('#advisorResult .rec-item').length > 0");
    const adCheck = await cdp.evalJs(`(() => {
      const first = document.querySelector('#advisorResult .rec-item');
      return {
        weightSliders: document.querySelectorAll('#adWeights input[type="range"]').length,
        matchCount: first.querySelectorAll('.rec-match-reasons li').length,
        tradeoffCount: first.querySelectorAll('.rec-tradeoffs li').length,
      };
    })()`);
    check('#13 顾问页展示 >=2 项匹配依据与 >=1 项需权衡条件', adCheck.weightSliders === 5 && adCheck.matchCount >= 2 && adCheck.tradeoffCount >= 1, JSON.stringify(adCheck));

    // 触发空状态（预算上限设极低 5 万）
    await cdp.evalJs(`(() => {
      document.querySelector('#adBudgetMin').value = '1';
      document.querySelector('#adBudgetMax').value = '5';
      document.querySelector('#btnAdvisor').click();
    })()`);
    await cdp.waitFor("document.querySelector('#advisorResult .empty-tip')");
    const emptyAd = await cdp.evalJs("document.querySelector('#advisorResult .empty-tip').textContent");
    check('#13 无可推荐房源时展示空状态提示', emptyAd.includes('暂无可推荐房源'), emptyAd);

    console.log(`\nSUMMARY: ${checks - failures}/${checks} passed`);
    if (failures > 0) process.exitCode = 1;
  } finally {
    if (cdp) cdp.close();
    if (browser) try { browser.kill(); } catch {}
    if (srv) try { srv.kill(); } catch {}
    try { fs.rmSync(tmpDir, { recursive: true, force: true }); } catch {}
  }
}

main().catch((err) => {
  console.error('ERROR:', err);
  process.exit(1);
});
