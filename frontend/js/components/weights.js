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

export function buildWeightSliders() {
  const w = state.meta.rules.evaluator.weights;
  state.evWeights = Object.assign({}, w);
  const grid = $('#evWeights');
  grid.innerHTML = '';
  WEIGHT_DEFS.forEach((d) => {
    const val = el('span', { class: 'weight-val', text: (w[d.key] * 100).toFixed(0) + '%' });
    const range = el('input', {
      type: 'range', min: 0, max: 50, step: 1, value: Math.round(w[d.key] * 100),
      oninput: (e) => {
        state.evWeights[d.key] = Number(e.target.value) / 100;
        val.textContent = e.target.value + '%';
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

  // 顾问权重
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
        oninput: (e) => { state.adWeights[d.key] = Number(e.target.value) / 100; av.textContent = e.target.value + '%'; },
      }),
      el('div', { class: 'weight-doc', text: d.doc }),
    ]));
  });
}

const AD_WEIGHT_DEFS = [
  { key: 'quality', name: '户型质量', doc: '直接采用六维度户型评估的综合得分。' },
  { key: 'budget', name: '预算契合', doc: '总价是否落在用户设定的预算区间内，越接近中位越优。' },
  { key: 'area', name: '面积契合', doc: '建筑面积是否匹配家庭结构对应的建议面积段。' },
  { key: 'floor', name: '楼层契合', doc: '楼层是否落在用户偏好区间，并考虑顶层与首层的固有风险。' },
  { key: 'orientation', name: '朝向契合', doc: '主朝向与用户偏好朝向的一致程度。' },
];

function updateWeightSum() {
  const s = Object.values(state.evWeights).reduce((a, b) => a + b, 0);
  const el2 = $('#weightSum');
  el2.textContent = `当前权重合计 ${(s * 100).toFixed(0)}%，提交后系统会自动归一化`;
  el2.style.color = Math.abs(s - 1) < 0.001 ? '#2e7d32' : '#ef6c00';
}
