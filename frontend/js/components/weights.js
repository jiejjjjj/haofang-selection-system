import { state } from '../core/store.js';
import { UI } from '../ui.js';

const { $, el } = UI;

const WEIGHT_DEFS = [
  { key: 'daylight', name: '采光条件', doc: '依据全屋外窗数量、南向可采光面宽占比以及是否存在暗厨暗卫综合评定。' },
  { key: 'ventilation', name: '通风效果', doc: '依据南北通透性、进深面宽比以及可实现双向通风的房间数量评定。' },
  { key: 'circulation', name: '空间动线', doc: '依据交通面积占比、动静分区清晰度以及是否设有独立玄关评定。' },
  { key: 'efficiency', name: '面积得房率', doc: '套内面积与建筑面积之比，反映公共分摊面积的实际使用效率。' },
  { key: 'functionality', name: '功能完备度', doc: '依据面积段应有的卧室数、卫浴数量、独立餐厅与阳台配置评定。' },
  { key: 'orientation', name: '朝向优劣', doc: '按主朝向的日照与能耗基准分评定，南向最优、北向最弱。' },
];

const AD_WEIGHT_DEFS = [
  { key: 'quality', name: '户型质量', doc: '直接采用六维度户型评估的综合得分。' },
  { key: 'budget', name: '预算契合', doc: '总价是否落在用户设定的预算区间内，越接近中位越优。' },
  { key: 'area', name: '面积契合', doc: '建筑面积是否匹配家庭结构对应的建议面积段。' },
  { key: 'floor', name: '楼层契合', doc: '楼层是否落在用户偏好区间，并考虑顶层与首层的固有风险。' },
  { key: 'orientation', name: '朝向契合', doc: '主朝向与用户偏好朝向的一致程度。' },
];

const evValEls = {};

export function formatWeightPct(weight) {
  const pct = Number((weight * 100).toFixed(1));
  return `${pct}%`;
}

export function getNormalizedEvWeights(weights = state.evWeights) {
  if (!weights) return null;
  const entries = WEIGHT_DEFS.map((d) => [d.key, Number(weights[d.key] || 0)]);
  const total = entries.reduce((acc, [, v]) => acc + v, 0);
  if (total <= 0) return null;
  const norm = {};
  let sum = 0;
  let topKey = entries[0][0];
  let topVal = -1;
  entries.forEach(([k, v]) => {
    const nv = Math.round((v / total) * 1e6) / 1e6;
    norm[k] = nv;
    sum += nv;
    if (nv > topVal) {
      topVal = nv;
      topKey = k;
    }
  });
  const diff = Math.round((1 - sum) * 1e6) / 1e6;
  if (diff) norm[topKey] = Math.round((norm[topKey] + diff) * 1e6) / 1e6;
  return norm;
}

export function buildEvWeightSliders(initialWeights) {
  const defaults = state.meta.rules.evaluator.weights;
  const w = Object.assign({}, defaults, initialWeights || {});
  state.evWeights = Object.assign({}, w);
  const grid = $('#evWeights');
  grid.innerHTML = '';
  WEIGHT_DEFS.forEach((d) => {
    const val = el('span', { class: 'weight-val', text: (w[d.key] * 100).toFixed(0) + '%' });
    evValEls[d.key] = val;
    const range = el('input', {
      type: 'range', min: 0, max: 50, step: 1, value: Math.round(w[d.key] * 100),
      'data-weight-key': d.key,
      oninput: (e) => {
        state.evWeights[d.key] = Number(e.target.value) / 100;
        updateWeightSum();
      },
    });
    grid.appendChild(el('div', { class: 'weight-item' }, [
      el('div', { class: 'weight-head' }, [el('span', { text: d.name }), val]),
      range,
      el('div', { class: 'weight-doc', text: d.doc }),
    ]));
  });
  updateWeightSum();
}

export function buildAdvisorWeightSliders() {
  const aw = state.meta.rules.advisor.weights;
  state.adWeights = Object.assign({}, aw);
  const agrid = $('#adWeights');
  agrid.innerHTML = '';
  AD_WEIGHT_DEFS.forEach((d) => {
    const av = el('span', { class: 'weight-val', text: (aw[d.key] * 100).toFixed(0) + '%' });
    agrid.appendChild(el('div', { class: 'weight-item' }, [
      el('div', { class: 'weight-head' }, [el('span', { text: d.name }), av]),
      el('input', {
        type: 'range', min: 0, max: 60, step: 1, value: Math.round(aw[d.key] * 100),
        'data-ad-weight-key': d.key,
        oninput: (e) => { state.adWeights[d.key] = Number(e.target.value) / 100; av.textContent = e.target.value + '%'; },
      }),
      el('div', { class: 'weight-doc', text: d.doc }),
    ]));
  });
}

export function buildWeightSliders(initialEvWeights) {
  buildEvWeightSliders(initialEvWeights);
  if (!$('#adWeights').children.length) {
    buildAdvisorWeightSliders();
  }
}

export function updateWeightSum() {
  const s = Object.values(state.evWeights || {}).reduce((a, b) => a + Number(b || 0), 0);
  const norm = getNormalizedEvWeights(state.evWeights);
  const el2 = $('#weightSum');
  const applyBtn = $('#btnApplyWeights');
  const needNorm = norm && Math.abs(s - 1) >= 0.001;

  WEIGHT_DEFS.forEach((d) => {
    const span = evValEls[d.key];
    if (!span) return;
    const rawPct = Math.round(Number(state.evWeights[d.key] || 0) * 100);
    if (!norm) {
      span.textContent = `${rawPct}%`;
    } else if (needNorm) {
      span.textContent = `${rawPct}% → 实际 ${formatWeightPct(norm[d.key])}`;
    } else {
      span.textContent = `${rawPct}%`;
    }
  });

  if (s <= 0) {
    el2.textContent = '当前权重合计 0%，至少需保留一个大于 0 的维度，全零权重不可提交';
    el2.style.color = '#c62828';
    if (applyBtn) applyBtn.disabled = true;
    return;
  }
  if (applyBtn) applyBtn.disabled = false;
  if (Math.abs(s - 1) < 0.001) {
    el2.textContent = '当前权重合计 100%，与实际采用权重一致';
    el2.style.color = '#2e7d32';
  } else {
    el2.textContent = `当前权重合计 ${(s * 100).toFixed(0)}%，提交后按比例归一化为 100%（各维度右侧为实际采用权重）`;
    el2.style.color = '#ef6c00';
  }
}
