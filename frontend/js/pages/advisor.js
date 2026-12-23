import { evaluationApi } from '../api/evaluation.js';
import { fillSelect } from '../components/select.js';
import { showUnitDetail } from '../components/unit-detail.js';
import { state } from '../core/store.js';
import { quickAppoint } from './appointments.js';
import { UI } from '../ui.js';

const { $, el, scoreBar } = UI;

/* ================= 智能选房顾问 ================= */
export async function renderAdvisor() {
  if (!state.meta) return;
  const ad = state.meta.rules.advisor;
  if (!$('#adFamily').options.length) {
    fillSelect($('#adFamily'), ad.families.map((f) => ({ v: f, t: f })));
    fillSelect($('#adOrientation'), ad.orientations.map((o) => ({ v: o, t: o + '向' })));
    fillSelect($('#adFloor'), ad.floor_prefs.map((f) => ({ v: f, t: f })));
    fillSelect($('#adBedrooms'), [1, 2, 3, 4].map((b) => ({ v: b, t: b + ' 室及以上' })), '不限');
    $('#adFamily').value = '三口之家';
    $('#adOrientation').value = '南';
    $('#adFloor').value = '中楼层';
    $('#adBedrooms').value = 2;
    // 面积提示
    const hint = ad.family_area;
    $('#adFamily').onchange = () => {
      const h = hint[$('#adFamily').value];
      if (h) {
        $('#adBudgetMin').placeholder = `${h[0]}㎡ 建议`;
        ui_familyHint(h);
      }
    };
  }
  if (!state.advisorDone) runAdvisor();
}

function ui_familyHint(h) {
  UI.toast(`「${$('#adFamily').value}」建议建筑面积 ${h[0]}–${h[1]} ㎡`);
}

async function runAdvisor() {
  const payload = {
    family: $('#adFamily').value,
    budget_min: Number($('#adBudgetMin').value || 0),
    budget_max: Number($('#adBudgetMax').value || 300),
    prefer_orientation: $('#adOrientation').value,
    floor_pref: $('#adFloor').value,
    min_bedrooms: Number($('#adBedrooms').value || 0),
    weights: state.adWeights || {},
  };
  const box = $('#advisorResult');
  box.innerHTML = '';
  box.appendChild(UI.loading('正在依据您的需求计算推荐得分…'));
  try {
    const res = await evaluationApi.advise(payload, Number($('#adTopN').value));
    state.advisorDone = true;
    box.innerHTML = '';
    box.appendChild(el('div', { class: 'panel' }, [
      el('h3', { class: 'panel-title' }, [
        '选购建议', el('span', { class: 'hint', text: `共在 ${res.total_candidates} 套符合条件房源中筛选` }),
      ]),
      el('div', { class: 'advice-box', text: res.advice }),
    ]));
    const panel = el('div', { class: 'panel' }, [
      el('h3', { class: 'panel-title' }, ['推荐房源清单', el('span', { class: 'hint', text: `按推荐得分排序` })]),
    ]);
    const list = el('div', { class: 'rec-list' });
    res.recommendations.forEach((it, i) => {
      const u = it.unit, l = it.layout;
      const item = el('div', { class: 'rec-item' });
      item.appendChild(el('div', { class: 'rec-rank' + (i < 3 ? ` r${i + 1}` : ''), text: i + 1 }));
      const main = el('div', { class: 'rec-main' }, [
        el('div', { class: 'rec-title' }, [
          `${it.project_name} ${u.building_name} ${u.floor}层 ${u.room_no}室`,
          el('span', { class: 'sub', text: l.name }),
        ]),
        el('div', { class: 'rec-facts', html: `建筑面积 <b>${l.building_area}㎡</b>　户型 <b>${l.bedrooms}室${l.living_rooms}厅${l.bathrooms}卫</b>　朝向 <b>${u.orientation}</b>　总价 <b style="color:#c62828">${(u.total_price / 10000).toFixed(1)} 万元</b>　户型质量 <b>${it.quality} 分（${it.grade}）</b>` }),
      ]);
      const dims = el('div', { class: 'rec-dims' });
      it.dimensions.forEach((d) => {
        dims.appendChild(el('div', { class: 'rec-dim' }, [
          el('div', { class: 'rd-head' }, [
            el('span', { text: `${d.name}（权重 ${(d.weight * 100).toFixed(0)}%）` }),
            el('b', { style: `color:${UI.scoreColor(d.score)}`, text: d.score }),
          ]),
          scoreBar(d.score),
          el('div', { class: 'rd-reason', text: d.reason }),
        ]));
      });
      main.appendChild(dims);
      item.appendChild(main);
      item.appendChild(el('div', { class: 'rec-side' }, [
        el('div', { class: 'rec-score-big', text: it.score }),
        el('div', { class: 'lab', text: '推荐得分' }),
        el('button', { class: 'btn btn-sm btn-primary', text: '查看房源', onclick: () => showUnitDetail(u.id) }),
        el('button', { class: 'btn btn-sm btn-ghost', text: '预约', onclick: () => quickAppoint(u.id) }),
      ]));
      list.appendChild(item);
    });
    panel.appendChild(list);
    box.appendChild(panel);
    if (!res.recommendations.length) {
      box.appendChild(el('div', { class: 'panel' }, UI.empty('没有符合条件的房源，请放宽预算或减少卧室数要求')));
    }
  } catch (e) {
    box.innerHTML = '';
    box.appendChild(el('div', { class: 'panel' }, UI.empty(e.message)));
  }
}


export function bindAdvisor() {
  // 顾问
  $('#btnAdvisor').addEventListener('click', runAdvisor);
}
