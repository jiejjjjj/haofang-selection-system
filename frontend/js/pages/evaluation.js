import { catalogApi } from '../api/catalog.js';
import { evaluationApi } from '../api/evaluation.js';
import { fillSelect } from '../components/select.js';
import { buildWeightSliders } from '../components/weights.js';
import { state } from '../core/store.js';
import { UI } from '../ui.js';

const { $, el, esc, floorPlan, scoreBar } = UI;

/* ================= 户型智能评估 ================= */
export async function renderEvaluate() {
  if (!state.meta) return;
  if (!$('#evProject').options.length) {
    fillSelect($('#evProject'), state.projects.map((p) => ({ v: p.id, t: p.name })), '全部楼盘');
    $('#evProject').onchange = loadEvLayouts;
    buildWeightSliders();
  }
  await loadEvLayouts();
  if (state.evLayoutId) await loadEvResult(state.evLayoutId);
}

async function loadEvLayouts() {
  const pid = $('#evProject').value;
  const lays = await catalogApi.layouts(pid || undefined);
  const list = $('#evLayoutList');
  list.innerHTML = '';
  if (!lays.length) { list.appendChild(UI.empty('暂无户型')); return; }
  lays.forEach((l) => {
    list.appendChild(el('div', {
      class: 'layout-pick-item' + (l.id === state.evLayoutId ? ' active' : ''),
      onclick: () => { state.evLayoutId = l.id; loadEvLayouts(); loadEvResult(l.id); },
    }, [
      el('div', { class: 'lp-name', text: l.name }),
      el('div', { class: 'lp-meta' }, [
        el('span', { text: `${l.building_area}㎡ · ${l.bedrooms}室${l.bathrooms}卫 · ${l.orientation}向` }),
        el('span', { class: 'lp-score', style: `color:${l.grade_color}`, text: `${l.score}分` }),
      ]),
    ]));
  });
  if (!state.evLayoutId && lays.length) {
    state.evLayoutId = lays[0].id;
    loadEvLayouts();
    await loadEvResult(state.evLayoutId);
  }
}

async function loadEvResult(lid) {
  const box = $('#evResult');
  box.innerHTML = '';
  box.appendChild(UI.loading());
  try {
    const r = await evaluationApi.evaluateLayout(lid);
    box.innerHTML = '';
    buildEvResult(box, r);
  } catch (e) {
    box.innerHTML = '';
    box.appendChild(UI.empty(e.message));
  }
}

function buildEvResult(box, r, weights) {
  const l = r.layout;
  box.appendChild(el('div', { class: 'ev-head' }, [
    el('div', { class: 'ev-score-big', style: `background:${r.color}` }, [
      el('div', { class: 'n', text: r.total }),
      el('div', { class: 'g', text: r.grade }),
    ]),
    el('div', { class: 'ev-head-info' }, [
      el('h3', { text: l.name }),
      el('div', { class: 'meta', html: `建筑面积 <b>${l.building_area}</b>㎡　套内 <b>${l.inner_area}</b>㎡　得房率 <b>${(l.inner_area / l.building_area * 100).toFixed(1)}%</b>` }),
      el('div', { class: 'meta', html: `${l.bedrooms}室${l.living_rooms}厅${l.bathrooms}卫　|　主朝向 ${l.orientation}　|　面宽 ${l.width}m　进深 ${l.depth}m` }),
      el('div', { class: 'pc-tags', style: 'margin-top:6px' }, (l.features || []).map((f) => el('span', { class: 'tag', text: f }))),
    ]),
  ]));
  box.appendChild(floorPlan(l));

  box.appendChild(el('h3', { class: 'panel-title mt', text: '六维度评分明细' }));
  const dl = el('div', { class: 'ev-dim-list' });
  r.dimensions.forEach((d) => {
    dl.appendChild(el('div', { class: 'ev-dim' }, [
      el('div', { class: 'ev-dim-head' }, [
        el('div', { class: 'ev-dim-name' }, [d.name, el('span', { class: 'w', text: `权重 ${(d.weight * 100).toFixed(0)}%　加权贡献 ${d.weighted} 分` })]),
        el('div', { class: 'ev-dim-score', style: `color:${UI.scoreColor(d.score)}`, text: d.score }),
      ]),
      scoreBar(d.score),
      el('div', { class: 'ev-dim-reason', text: d.reason }),
    ]));
  });
  box.appendChild(dl);

  box.appendChild(el('div', { class: 'ev-comment', text: r.comment }));

  const sum = el('div', { class: 'ev-summary' });
  const mkBox = (title, items, emptyText) => el('div', { class: 'ev-sumbox' }, [
    el('h4', { text: title }),
    items.length
      ? el('ul', {}, items.map((s) => el('li', { html: `<b>${esc(s.name)}</b> ${s.score} 分 — ${esc(s.reason)}` })))
      : el('div', { class: 'hint', text: emptyText }),
  ]);
  sum.appendChild(mkBox('优势项（≥80 分）', r.strengths, '没有达到 80 分的维度'));
  sum.appendChild(mkBox('短板项（&lt;70 分）', r.weaknesses, '没有低于 70 分的维度'));
  box.appendChild(sum);
}

async function applyWeights() {
  if (!state.evLayoutId) return;
  const box = $('#evResult');
  box.innerHTML = '';
  box.appendChild(UI.loading('正在按新权重重新计算…'));
  try {
    // 通过对比接口的 weights 参数复用同一套权重归一化逻辑，
    // 同时把权重缓存到 state，供户型对比页共享。
    const res = await evaluationApi.compareLayouts([state.evLayoutId], state.evWeights);
    box.innerHTML = '';
    const r = res.reports[0];
    r.layout = res.layouts[0];
    buildEvResult(box, r);
    const names = Object.keys(state.evWeights).filter((k) => state.evWeights[k] > 0);
    UI.toast(`已按新权重重新评估（${names.length} 个维度参与加权）`);
  } catch (e) {
    box.innerHTML = '';
    box.appendChild(UI.empty(e.message));
  }
}


export function bindEvaluation() {
  // 评估权重
  $('#btnApplyWeights').addEventListener('click', () => {
    if (!state.evLayoutId) { UI.toast('请先选择一个户型', true); return; }
    applyWeights();
  });
  $('#btnResetWeights').addEventListener('click', () => {
    buildWeightSliders();
    applyWeights();
  });
}
