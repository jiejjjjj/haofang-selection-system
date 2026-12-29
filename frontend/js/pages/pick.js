import { renderIntentions } from '../components/intent.js';
import { catalogApi } from '../api/catalog.js';
import { fillSelect } from '../components/select.js';
import { showUnitDetail } from '../components/unit-detail.js';
import { state } from '../core/store.js';
import { UI } from '../ui.js';

const { $, el } = UI;

/* ================= 在线选房 ================= */
let version = 0;

export async function renderPick() {
  if (!state.meta) return;
  renderIntentions(showUnitDetail);
  const pp = $('#pickProject');
  fillSelect(pp, state.projects.map((p) => ({ v: p.id, t: p.name })));
  pp.onchange = loadBuildings;
  $('#pickBuilding').onchange = loadGrid;
  await loadBuildings();
}

function clearGrid(content) {
  $('#pickStats').replaceChildren();
  $('#buildingView').replaceChildren(content);
}

async function loadBuildings() {
  const current = ++version;
  const pid = $('#pickProject').value;
  const select = $('#pickBuilding');
  const previous = select.value;
  select.replaceChildren();
  clearGrid(UI.loading());
  if (!pid) return clearGrid(UI.empty('暂无楼盘'));
  try {
    const blds = await catalogApi.buildings(pid);
    if (current !== version) return;
    fillSelect(select, blds.map((b) => ({ v: b.id, t: `${b.name}（${b.floors}层）` })));
    if (blds.some((b) => b.id === previous)) select.value = previous;
    await loadGrid();
  } catch (e) {
    if (current === version) clearGrid(UI.empty(e.message));
  }
}

async function loadGrid() {
  const current = ++version;
  const bid = $('#pickBuilding').value;
  const view = $('#buildingView');
  if (!bid) return clearGrid(UI.empty('该楼盘暂无楼栋'));
  clearGrid(UI.loading());
  try {
    const g = await catalogApi.buildingGrid(bid);
    if (current !== version) return;
    if (g.building.id !== bid) return clearGrid(UI.empty('楼栋信息不匹配，请重试'));
    $('#pickStats').replaceChildren(`${g.building.name}　可售 `,
      el('b', { text: g.stats.available }), ` 套 / 共 ${g.stats.total} 套`);
    view.replaceChildren();
    if (!g.floors.length) view.appendChild(UI.empty('该楼栋暂无房源'));
    g.floors.forEach((f) => {
      const row = el('div', { class: 'floor-row' }, [
        el('div', { class: 'floor-no', text: f.floor + 'F' }),
        el('div', { class: 'floor-units' }, f.units.map((u) => el('div', {
          'data-unit-id': u.unit_id,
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
    if (current === version) clearGrid(UI.empty(e.message));
  }
}
