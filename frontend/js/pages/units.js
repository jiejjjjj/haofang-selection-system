import { catalogApi } from '../api/catalog.js';
import { unitsApi } from '../api/units.js';
import { renderPager } from '../components/pager.js';
import { fillSelect, fillAlgoSelect } from '../components/select.js';
import { toggleCompare } from '../components/selection.js';
import { showUnitDetail } from '../components/unit-detail.js';
import { goto } from '../core/router.js';
import { state } from '../core/store.js';
import { quickAppoint } from './appointments.js';
import { UI } from '../ui.js';

const { $, el } = UI;

/* ================= 楼盘房源 ================= */
export async function renderProjects() {
  if (!state.meta) return;
  try {
    state.projects = await catalogApi.projects();
    const wrap = $('#projectCards');
    wrap.innerHTML = '';
    state.projects.forEach((p) => {
      const card = el('div', {
        class: 'project-card',
        onclick: () => { $('#fProject').value = p.id; onProjectChange(); goto('projects'); doSearch(1); },
      }, [
        el('div', { class: 'pc-top' }, [
          el('h3', { text: p.name }),
          el('div', { class: 'dist', text: `${p.district} · ${p.address}` }),
        ]),
        el('div', { class: 'pc-body' }, [
          el('div', { class: 'pc-price', html: `${(p.avg_price / 10000).toFixed(2)}<small> 万元/㎡ 均价</small>` }),
          el('div', { class: 'pc-meta' }, [
            el('span', { html: `总户数 <b>${p.total_units}</b>` }),
            el('span', { html: `在售 <b>${p.unit_available}</b> 套` }),
            el('span', { html: `面积 <b>${p.area_min}–${p.area_max}</b>㎡` }),
            el('span', { html: `总价 <b>${p.price_min}–${p.price_max}</b>万` }),
            el('span', { html: `容积率 <b>${p.plot_ratio}</b>` }),
            el('span', { html: `绿化率 <b>${(p.green_rate * 100).toFixed(0)}%</b>` }),
          ]),
          el('div', { class: 'pc-tags' }, (p.tags || []).map((t) => el('span', { class: 'tag', text: t }))),
        ]),
      ]);
      wrap.appendChild(card);
    });

    // 填充筛选下拉
    fillSelect($('#fProject'), state.projects.map((p) => ({ v: p.id, t: p.name })), '全部楼盘');
    fillSelect($('#fOrientation'), state.meta.orientations.map((o) => ({ v: o, t: o + '向' })), '全部朝向');
    fillSelect($('#fBedrooms'), state.meta.bedrooms.map((b) => ({ v: b, t: b + ' 室' })), '全部室数');
    fillSelect($('#fStatus'), state.meta.statuses.map((s) => ({ v: s, t: s })), '全部状态');
    fillAlgoSelect($('#fAlgorithm'));
    fillAlgoSelect($('#rankAlgo'));

    await onProjectChange();
    await doSearch(1);
  } catch (e) {
    UI.toast(e.message, true);
  }
}

async function onProjectChange() {
  const pid = $('#fProject').value;
  const blds = await catalogApi.buildings(pid || undefined);
  state.buildings = blds;
  fillSelect($('#fBuilding'), blds.map((b) => ({ v: b.id, t: `${b.name}（${b.floors}层，在售${b.unit_available}）` })), '全部楼栋');
  const lays = await catalogApi.layouts(pid || undefined);
  state.layouts = lays;
  fillSelect($('#fLayout'), lays.map((l) => ({ v: l.id, t: l.name })), '全部户型');
}

function collectQuery() {
  return {
    project_id: $('#fProject').value,
    building_id: $('#fBuilding').value,
    layout_id: $('#fLayout').value,
    orientation: $('#fOrientation').value,
    bedrooms: $('#fBedrooms').value,
    price_min: $('#fPriceMin').value,
    price_max: $('#fPriceMax').value,
    area_min: $('#fAreaMin').value,
    area_max: $('#fAreaMax').value,
    status: $('#fStatus').value,
    keyword: $('#fKeyword').value,
    sort_by: $('#fSortBy').value,
    order: $('#fOrder').value,
    algorithm: $('#fAlgorithm').value,
  };
}

async function doSearch(page) {
  const q = collectQuery();
  q.page = page || 1;
  state.unitQuery = q;
  const list = $('#unitList');
  list.innerHTML = '';
  list.appendChild(UI.loading());
  try {
    const res = await unitsApi.units(q);
    $('#unitCount').textContent = `${res.total} 套`;
    $('#unitAlgoHint').textContent = `排序算法：${res.algorithm_label}`;
    list.innerHTML = '';
    if (!res.items.length) {
      list.appendChild(UI.empty('没有符合条件的房源，请放宽筛选条件'));
    } else {
      res.items.forEach((it) => list.appendChild(unitCard(it)));
    }
    renderPager(res, doSearch);
  } catch (e) {
    list.innerHTML = '';
    list.appendChild(UI.empty(e.message));
  }
}

function unitCard(it) {
  const u = it.unit, l = it.layout;
  const picked = state.compareIds.indexOf(l.id) >= 0;
  const card = el('div', { class: 'unit-card' + (picked ? ' picked' : '') });
  if (state.compareMode) {
    card.appendChild(el('input', {
      type: 'checkbox', class: 'uc-check', checked: picked,
      onchange: (e) => toggleCompare(l.id, e.target.checked),
    }));
  }
  card.appendChild(el('div', { class: 'uc-head' }, [
    el('div', { class: 'uc-title' }, [
      `${u.building_name} ${u.floor}层 ${u.room_no}室`,
      el('span', { class: 'sub', text: `${it.project_name} · ${l.name}` }),
    ]),
    el('div', {
      class: 'uc-score',
      style: `background:${it.grade_color}`,
    }, [
      el('div', { class: 'n', text: it.score }),
      el('div', { class: 'g', text: it.grade }),
    ]),
  ]));
  card.appendChild(el('div', { class: 'uc-price', html: `${(u.total_price / 10000).toFixed(1)}<small> 万元</small>` }));
  card.appendChild(el('div', { class: 'uc-meta' }, [
    el('span', { html: `单价 <b>${u.unit_price}</b> 元/㎡` }),
    el('span', { html: `建面 <b>${l.building_area}</b>㎡` }),
    el('span', { html: `套内 <b>${l.inner_area}</b>㎡` }),
    el('span', { html: `得房率 <b>${(l.efficiency * 100).toFixed(1)}%</b>` }),
    el('span', { html: `户型 <b>${l.bedrooms}室${l.living_rooms}厅${l.bathrooms}卫</b>` }),
    el('span', { html: `朝向 <b>${u.orientation}</b>` }),
  ]));
  card.appendChild(el('div', { class: 'pc-tags' }, [
    el('span', { class: 'tag ' + (u.status === '在售' ? '' : 'gray'), text: u.status }),
    ...(l.features || []).slice(0, 2).map((f) => el('span', { class: 'tag blue', text: f })),
  ]));
  card.appendChild(el('div', { class: 'uc-foot' }, [
    el('button', { class: 'btn btn-ghost', text: '详情', onclick: () => showUnitDetail(u.id) }),
    el('button', { class: 'btn btn-primary', text: '预约看房', onclick: () => quickAppoint(u.id) }),
  ]));
  return card;
}


export function bindUnits() {
  // 房源筛选
  $('#fProject').addEventListener('change', async () => { await onProjectChange(); });
  $('#btnSearch').addEventListener('click', () => doSearch(1));
  $('#btnReset').addEventListener('click', async () => {
    ['fBuilding', 'fLayout', 'fOrientation', 'fBedrooms', 'fPriceMin', 'fPriceMax',
      'fAreaMin', 'fAreaMax', 'fStatus', 'fKeyword'].forEach((id) => { $('#' + id).value = ''; });
    $('#fSortBy').value = 'score'; $('#fOrder').value = 'desc'; $('#fAlgorithm').value = 'quick';
    await onProjectChange();
    doSearch(1);
  });
  $('#fCompareMode').addEventListener('change', (e) => {
    state.compareMode = e.target.checked;
    state.compareIds = [];
    $('#btnGoCompare').style.display = 'none';
    doSearch(state.unitQuery.page || 1);
  });
  $('#btnGoCompare').addEventListener('click', () => { goto('compare'); });
  $('#fKeyword').addEventListener('keydown', (e) => { if (e.key === 'Enter') doSearch(1); });
}
