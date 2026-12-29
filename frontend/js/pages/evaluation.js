import { showAvailable } from './units.js';
import { compareButton } from '../components/selection.js';
import { tourButton } from '../tour/entry.js';
import { catalogApi } from '../api/catalog.js';
import { evaluationApi } from '../api/evaluation.js';
import { fillSelect } from '../components/select.js';
import { buildEvWeightSliders, buildWeightSliders, formatWeightPct } from '../components/weights.js';
import { state } from '../core/store.js';
import { UI } from '../ui.js';

const { $, el, esc, floorPlan, scoreBar } = UI;

let evInitialized = false;
let evRequestVersion = 0;

/* ================= 户型智能评估 ================= */
export async function renderEvaluate() {
  if (!state.meta) return;
  if (!evInitialized) {
    evInitialized = true;
    fillSelect($('#evProject'), state.projects.map((p) => ({ v: p.id, t: p.name })), '全部楼盘');
    $('#evProject').onchange = () => loadEvLayouts(true);
    buildWeightSliders();
  } else if (!$('#evWeights').children.length) {
    buildEvWeightSliders(state.evAppliedWeights || state.evWeights);
  }
  await loadEvLayouts(true);
}

async function loadEvLayouts(loadCurrent = false) {
  const pid = $('#evProject').value;
  const lays = await catalogApi.layouts(pid || undefined);
  const list = $('#evLayoutList');
  list.innerHTML = '';
  if (!lays.length) {
    list.appendChild(UI.empty('暂无户型'));
    return;
  }
  if (!state.evLayoutId || !lays.some((l) => l.id === state.evLayoutId)) {
    state.evLayoutId = lays[0].id;
  }
  lays.forEach((l) => {
    list.appendChild(el('div', {
      class: 'layout-pick-item' + (l.id === state.evLayoutId ? ' active' : ''),
      'data-layout-id': l.id,
      onclick: () => {
        state.evLayoutId = l.id;
        list.querySelectorAll('.layout-pick-item').forEach((item) => {
          item.classList.toggle('active', item.dataset.layoutId === l.id);
        });
        loadEvResult(l.id);
      },
    }, [
      el('div', { class: 'lp-name', text: l.name }),
      el('div', { class: 'lp-meta' }, [
        el('span', { text: `${state.projects.find(p=>p.id===l.project_id)?.name.replace('好房子·','') || ''} · ${l.bedrooms}室${l.bathrooms}卫 · ${l.orientation}向` }),
        el('span', { class: 'lp-score', style: `color:${l.grade_color}`, text: `${l.score}分` }),
      ]),
    ]));
  });
  if (loadCurrent && state.evLayoutId) {
    await loadEvResult(state.evLayoutId);
  }
}

async function loadEvResult(lid) {
  const version = ++evRequestVersion;
  const box = $('#evResult');
  box.innerHTML = '';
  box.appendChild(UI.loading(state.evAppliedWeights ? '正在按当前权重计算…' : '正在加载…'));
  try {
    let r;
    if (state.evAppliedWeights) {
      const res = await evaluationApi.compareLayouts([lid], state.evAppliedWeights);
      if (version !== evRequestVersion) return;
      r = res.reports[0];
      r.layout = res.layouts[0];
    } else {
      r = await evaluationApi.evaluateLayout(lid);
      if (version !== evRequestVersion) return;
    }
    box.innerHTML = '';
    buildEvResult(box, r);
  } catch (e) {
    if (version !== evRequestVersion) return;
    box.innerHTML = '';
    box.appendChild(UI.empty(e.message));
  }
}

function buildEvResult(box, r) {
  const l = r.layout;
  box.appendChild(el('div', { class: 'ev-head' }, [
    el('div', { class: 'ev-score-big', style: `background:${r.color}` }, [
      el('div', { class: 'n', text: r.total }),
      el('div', { class: 'g', text: r.grade }),
    ]),
    el('div', { class: 'ev-head-info' }, [
      el('h3', { text: l.name }),
      el('div', { class: 'meta', html: `建筑面积 <b>${l.building_area}</b>㎡　套内 <b>${l.inner_area}</b>㎡　得房率 <b>${(l.inner_area / l.building_area * 100).toFixed(1)}%</b>` }),
      el('div', { class: 'meta', html: `${l.bedrooms}室${l.living_rooms}厅${l.bathrooms}卫　|　主朝向 ${l.orientation}　|　面宽 ${l.width}m　进深 ${l.depth.toFixed(2)}m` }),
      el('div', { class: 'pc-tags', style: 'margin-top:6px' }, (l.features || []).map((f) => el('span', { class: 'tag', text: f }))),
    ]),
  ]));
  box.append(el('div',{class:'view-actions'},[
    tourButton(l), compareButton(l.id),
    el('button',{class:'btn btn-ghost',text:'查看在售房源',onclick:()=>showAvailable(l)}),
  ]),floorPlan(l));

  box.appendChild(el('h3', { class: 'panel-title mt', text: '六维度评分明细' }));
  const dl = el('div', { class: 'ev-dim-list' });
  r.dimensions.forEach((d) => {
    dl.appendChild(el('div', { class: 'ev-dim' }, [
      el('div', { class: 'ev-dim-head' }, [
        el('div', { class: 'ev-dim-name' }, [d.name, el('span', { class: 'w', text: `权重 ${formatWeightPct(d.weight)}　加权贡献 ${d.weighted} 分` })]),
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
  const sum = Object.values(state.evWeights || {}).reduce((a, b) => a + Number(b || 0), 0);
  if (sum <= 0) {
    UI.toast('权重不能全为 0，至少需保留一个大于 0 的维度', true);
    return;
  }
  const version = ++evRequestVersion;
  const box = $('#evResult');
  box.innerHTML = '';
  box.appendChild(UI.loading('正在按新权重重新计算…'));
  const snapshot = Object.assign({}, state.evWeights);
  try {
    // 通过对比接口的 weights 参数复用同一套权重归一化逻辑，
    // 同时把已应用权重缓存到 state，供切换户型与户型对比页共享。
    const res = await evaluationApi.compareLayouts([state.evLayoutId], snapshot);
    if (version !== evRequestVersion) return;
    state.evAppliedWeights = Object.assign({}, snapshot);
    box.innerHTML = '';
    const r = res.reports[0];
    r.layout = res.layouts[0];
    buildEvResult(box, r);
    const activeDims = r.dimensions.filter((d) => d.weight > 0);
    UI.toast(`已按新权重重新评估（${activeDims.length} 个维度参与加权，总权重 100%）`);
  } catch (e) {
    if (version !== evRequestVersion) return;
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
  $('#btnResetWeights').addEventListener('click', async () => {
    state.evAppliedWeights = null;
    buildEvWeightSliders();
    if (state.evLayoutId) {
      await loadEvResult(state.evLayoutId);
      UI.toast('已恢复默认权重并重新评估');
    }
  });
}
