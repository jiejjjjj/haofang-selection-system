import { catalogApi } from '../api/catalog.js';
import { evaluationApi } from '../api/evaluation.js';
import { toggleCompare } from '../components/selection.js';
import { state } from '../core/store.js';
import { UI } from '../ui.js';

const { $, el, floorPlan } = UI;

/* ================= 户型对比 ================= */
export async function renderCompare() {
  if (!state.meta) return;
  const lays = await catalogApi.layouts();
  state.layouts = lays;

  // 支持深链：#compare=L001,L002 直接指定要对比的户型
  const m = (location.hash || '').match(/^#compare=([\w,\-]+)$/);
  if (m) {
    const ids = m[1].split(',').filter((x) => lays.some((l) => l.id === x));
    if (ids.length >= 2 && ids.join() !== state.compareIds.join()) {
      state.compareIds = ids.slice(0, state.meta.max_compare);
    }
  }

  const wrap = $('#comparePicker');
  wrap.innerHTML = '';
  lays.forEach((l) => {
    const on = state.compareIds.indexOf(l.id) >= 0;
    wrap.appendChild(el('div', {
      class: 'cmp-card' + (on ? ' on' : ''),
      onclick: () => {
        toggleCompare(l.id, !on);
        renderCompare();
      },
    }, [
      el('div', { class: 'cc-name', text: l.name }),
      el('div', { class: 'cc-meta' }, [
        el('span', { text: `${l.building_area}㎡ ${l.bedrooms}室` }),
        el('span', { style: `color:${l.grade_color};font-weight:700`, text: `${l.score}分 ${l.grade}` }),
      ]),
    ]));
  });
  $('#compareHint').textContent = `已选 ${state.compareIds.length} / ${state.meta.max_compare} 个户型`;
  if (state.compareIds.length >= 2) await loadCompare();
  else {
    const box = $('#compareResult');
    box.innerHTML = '';
    box.appendChild(el('div', { class: 'panel' }, UI.empty('请至少选择 2 个户型后生成对比报告')));
  }
}

async function loadCompare() {
  const box = $('#compareResult');
  box.innerHTML = '';
  box.appendChild(UI.loading('正在生成对比分析…'));
  try {
    const res = await evaluationApi.compareLayouts(state.compareIds, state.evWeights);
    state.compareResult = res;
    box.innerHTML = '';
    const names = res.layouts.map((l) => l.name);

    // 概览
    const ovPanel = el('div', { class: 'panel' }, [el('h3', { class: 'panel-title', text: '综合对比总览' })]);
    const tbl = el('table', { class: 'cmp-table' });
    const thead = el('thead', {}, [el('tr', {}, [
      el('th', { text: '对比项' }),
      ...res.layouts.map((l) => el('th', {}, [
        el('div', { text: l.name }),
        el('div', { style: `font-size:11px;font-weight:400;color:${l.grade_color}`, text: `在售 ${l.unit_available} 套，最低 ${l.price_min} 万` }),
      ])),
    ])]);
    tbl.appendChild(thead);
    const tb = el('tbody');
    tb.appendChild(el('tr', {}, [
      el('td', { text: '综合得分' }),
      ...res.reports.map((r) => el('td', {
        class: r.layout_id === res.champion ? 'best' : '',
        style: `color:${r.color};font-weight:700`,
        text: `${r.total} 分（${r.grade}）`,
      })),
    ]));
    [
      ['建筑面积', (l) => l.building_area + ' ㎡'],
      ['套内面积', (l) => l.inner_area + ' ㎡'],
      ['得房率', (l) => (l.inner_area / l.building_area * 100).toFixed(1) + '%'],
      ['户型', (l) => `${l.bedrooms}室${l.living_rooms}厅${l.bathrooms}卫`],
      ['主朝向', (l) => l.orientation + '向'],
      ['面宽 × 进深', (l) => `${l.width} × ${l.depth} m`],
      ['建筑面积区间总价', (l) => `${l.price_min} 万起`],
      ['小区特色', (l) => (l.features || []).join('、') || '—'],
    ].forEach(([label, fn]) => {
      tb.appendChild(el('tr', {}, [
        el('td', { text: label }),
        ...res.layouts.map((l) => el('td', { text: fn(l) })),
      ]));
    });
    tbl.appendChild(tb);
    ovPanel.appendChild(el('div', { class: 'cmp-table-wrap' }, [tbl]));
    box.appendChild(ovPanel);

    // 分维度对比
    const dimPanel = el('div', { class: 'panel' }, [el('h3', { class: 'panel-title', text: '分维度得分对比（绿色为该维度最优）' })]);
    const dt = el('table', { class: 'cmp-table' });
    dt.appendChild(el('thead', {}, [el('tr', {}, [
      el('th', { text: '评估维度（权重）' }),
      ...res.layouts.map((l) => el('th', { text: l.name.split(' · ')[0] })),
    ])]));
    const dtb = el('tbody');
    res.matrix.forEach((row) => {
      dtb.appendChild(el('tr', {}, [
        el('td', { text: `${row.name}（${(row.weight * 100).toFixed(0)}%）` }),
        ...row.scores.map((s) => el('td', { class: s.best ? 'best' : '', text: s.value })),
      ]));
    });
    dt.appendChild(dtb);
    dimPanel.appendChild(el('div', { class: 'cmp-table-wrap' }, [dt]));
    box.appendChild(dimPanel);

    // 报告文本
    const rankPanel = el('div', { class: 'panel' }, [el('h3', { class: 'panel-title', text: '结构化对比报告与选房建议' })]);
    rankPanel.appendChild(el('div', { class: 'report-text', text: res.report_text }));
    box.appendChild(rankPanel);

    // 户型图并排
    const planPanel = el('div', { class: 'panel' }, [el('h3', { class: 'panel-title', text: '户型图对照' })]);
    const grid = el('div', { style: 'display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px' });
    res.layouts.forEach((l) => {
      const r = res.reports.find((x) => x.layout_id === l.id);
      grid.appendChild(el('div', {}, [
        el('div', { style: 'text-align:center;font-size:13px;font-weight:700;margin-bottom:8px' }, [
          l.name,
          el('span', { style: `margin-left:6px;color:${r.color}`, text: `${r.total} 分` }),
        ]),
        floorPlan(l, { maxWidth: 380 }),
      ]));
    });
    planPanel.appendChild(grid);
    box.appendChild(planPanel);
  } catch (e) {
    box.innerHTML = '';
    box.appendChild(el('div', { class: 'panel' }, UI.empty(e.message)));
  }
}

function exportCompare() {
  if (!state.compareResult) { UI.toast('请先生成对比报告', true); return; }
  const res = state.compareResult;
  const lines = ['肇庆市“好房子”项目 户型对比报告', '='.repeat(40), ''];
  lines.push('一、对比户型');
  res.layouts.forEach((l, i) => lines.push(`  ${i + 1}. ${l.name}`));
  lines.push('');
  lines.push('二、综合排名');
  res.ranking.forEach((r) => lines.push(`  第${r.rank}名 ${r.layout_name} — ${r.total} 分（${r.grade}）`));
  lines.push('');
  lines.push(res.report_text);
  lines.push('');
  lines.push('— 本报告由户型智能评估引擎自动生成 —');
  const blob = new Blob([lines.join('\n')], { type: 'text/plain;charset=utf-8' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = '户型对比报告.txt';
  a.click();
  URL.revokeObjectURL(a.href);
  UI.toast('报告已导出');
}


export function bindComparison() {
  // 对比
  $('#btnCompare').addEventListener('click', () => {
    if (state.compareIds.length < 2) { UI.toast('请至少选择 2 个户型', true); return; }
    loadCompare();
  });
  $('#btnClearCompare').addEventListener('click', () => {
    state.compareIds = [];
    state.compareResult = null;
    renderCompare();
  });
  $('#btnExportCompare').addEventListener('click', exportCompare);
}
