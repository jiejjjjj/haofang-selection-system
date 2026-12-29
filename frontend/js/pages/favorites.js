import { favoritesApi } from '../api/favorites.js';
import { quickTourButton, showUnitDetail } from '../components/unit-detail.js';
import { quickAppoint } from './appointments.js';
import { UI } from '../ui.js';

const { $, el } = UI;

/* ================= 我的收藏 ================= */
export async function renderFavorites() {
  const list = $('#favList');
  list.innerHTML = '';
  list.appendChild(UI.loading());
  try {
    const rows = await favoritesApi.favorites();
    list.innerHTML = '';
    if (!rows.length) { list.appendChild(UI.empty('还没有收藏任何房源，去楼盘房源页看看吧')); return; }
    rows.forEach((d) => {
      const u = d.unit, l = d.layout, r = d.report;
      const canBook = u.status === '在售';
      const reason = `该房源当前状态为「${u.status}」，暂不可预约看房`;
      const card = el('div', { class: 'unit-card' });
      card.appendChild(el('div', { class: 'uc-head' }, [
        el('div', { class: 'uc-title' }, [
          `${u.building_name} ${u.floor}层 ${u.room_no}室`,
          el('span', { class: 'sub', text: (d.project?.name || '') + ' · ' + l.name }),
        ]),
        el('div', { class: 'uc-score', style: `background:${r.color}` }, [
          el('div', { class: 'n', text: r.total }),
          el('div', { class: 'g', text: r.grade }),
        ]),
      ]));
      card.appendChild(el('div', { class: 'uc-price', html: `${(u.total_price / 10000).toFixed(1)}<small> 万元</small>` }));
      card.appendChild(el('div', { class: 'uc-meta' }, [
        el('span', { html: `建面 <b>${l.building_area}</b>㎡` }),
        el('span', { html: `户型 <b>${l.bedrooms}室${l.bathrooms}卫</b>` }),
        el('span', { html: `朝向 <b>${u.orientation}</b>` }),
        el('span', { html: `状态 <b>${u.status}</b>` }),
      ]));
      if (!canBook) card.appendChild(el('div', { class: 'uc-unavail', text: reason }));
      card.appendChild(el('div', { class: 'uc-foot' }, [
        el('button', { class: 'btn btn-ghost', text: '详情', onclick: () => showUnitDetail(u.id) }),
        quickTourButton(u),
        canBook
          ? el('button', { class: 'btn btn-primary', text: '预约看房', onclick: () => quickAppoint(u.id) })
          : el('button', { class: 'btn btn-primary', text: '暂不可预约', disabled: 'disabled', title: reason }),
        el('button', { class: 'btn btn-danger', text: '取消收藏', onclick: () => removeFav(u.id) }),
      ]));
      list.appendChild(card);
    });
  } catch (e) {
    list.innerHTML = '';
    list.appendChild(UI.empty(e.message));
  }
}

async function removeFav(uid) {
  try {
    await favoritesApi.removeFavorite(uid);
    UI.toast('已取消收藏');
    renderFavorites();
  } catch (e) { UI.toast(e.message, true); }
}
