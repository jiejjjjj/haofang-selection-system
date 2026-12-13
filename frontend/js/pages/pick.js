import { catalogApi } from '../api/catalog.js';
import { fillSelect } from '../components/select.js';
import { showUnitDetail } from '../components/unit-detail.js';
import { state } from '../core/store.js';
import { UI } from '../ui.js';

const { $, el } = UI;

/* ================= 在线选房 ================= */
export async function renderPick() {
  if (!state.meta) return;
  const pp = $('#pickProject');
  if (!pp.options.length) {
    fillSelect(pp, state.projects.map((p) => ({ v: p.id, t: p.name })));
    pp.onchange = async () => {
      const blds = await catalogApi.buildings(pp.value);
      fillSelect($('#pickBuilding'), blds.map((b) => ({ v: b.id, t: `${b.name}（${b.floors}层）` })));
      loadGrid();
    };
    $('#pickBuilding').onchange = loadGrid;
  }
  if (state.projects.length && pp.value !== state.projects[0].id) pp.value = state.projects[0].id;
  const blds = await catalogApi.buildings(pp.value);
  fillSelect($('#pickBuilding'), blds.map((b) => ({ v: b.id, t: `${b.name}（${b.floors}层）` })));
  await loadGrid();
}

async function loadGrid() {
  const bid = $('#pickBuilding').value;
  const view = $('#buildingView');
  if (!bid) { view.innerHTML = ''; view.appendChild(UI.empty('请选择楼栋')); return; }
  view.innerHTML = '';
  view.appendChild(UI.loading());
  try {
    const g = await catalogApi.buildingGrid(bid);
    $('#pickStats').innerHTML = `${g.building.name}　可售 <b>${g.stats.available}</b> 套 / 共 ${g.stats.total} 套`;
    view.innerHTML = '';
    g.floors.forEach((f) => {
      const row = el('div', { class: 'floor-row' }, [
        el('div', { class: 'floor-no', text: f.floor + 'F' }),
        el('div', { class: 'floor-units' }, f.units.map((u) => el('div', {
          class: 'unit-chip st-' + u.status,
          title: `${u.layout_name}\n${u.building_area}㎡ ${u.bedrooms}室 ${u.orientation}向\n总价 ${(u.total_price / 10000).toFixed(1)} 万元\n状态：${u.status}`,
          onclick: () => showUnitDetail(u.unit_id),
        }, [
          el('div', { class: 'rn', text: u.room_no }),
          el('div', { class: 'ar', text: `${u.building_area}㎡` }),
        ]))),
      ]);
      view.appendChild(row);
    });
  } catch (e) {
    view.innerHTML = '';
    view.appendChild(UI.empty(e.message));
  }
}
