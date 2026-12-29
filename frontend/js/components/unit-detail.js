import { compareButton, viewSelection, syncCompareActions } from './selection.js';
import { intentButton } from './intent.js';
import { tourButton } from '../tour/entry.js';
import { unitsApi } from '../api/units.js';
import { addFav } from './favorite-action.js';
import { quickAppoint } from '../pages/appointments.js';
import { UI } from '../ui.js';

const { $, el, floorPlan, scoreBar } = UI;

export function quickTourButton(u) {
  return el('button',{class:'btn btn-ghost quick-tour', text:'3D 看房',onclick:()=>showUnitDetail(u.id,true)});
}

export async function showUnitDetail(uid, enterTour = false) {
  const loading = UI.loading();
  UI.modal('房源详情', loading);
  try {
    const d = await unitsApi.unitDetail(uid);
    if (!loading.isConnected || !$('#modalMask').classList.contains('show')) return;
    const u = d.unit, l = d.layout, r = d.report;
    const box = el('div');
    box.appendChild(el('div', { class: 'ev-head' }, [
      el('div', { class: 'ev-score-big', style: `background:${r.color}` }, [
        el('div', { class: 'n', text: r.total }),
        el('div', { class: 'g', text: r.grade }),
      ]),
      el('div', { class: 'ev-head-info' }, [
        el('h3', { text: `${d.project ? d.project.name : ''} ${u.building_name} ${u.floor}层 ${u.room_no}室` }),
        el('div', { class: 'meta', html: `${l.name}　|　建筑面积 ${l.building_area}㎡　|　套内 ${l.inner_area}㎡　|　得房率 ${(l.efficiency * 100).toFixed(1)}%` }),
        el('div', { class: 'meta', html: `朝向 ${u.orientation}　|　总价 <b style="color:#c62828">${(u.total_price / 10000).toFixed(1)} 万元</b>　|　单价 ${u.unit_price} 元/㎡　|　${u.status}` }),
      ]),
    ]));
    const canBook = u.status === '在售' && !u.sold;
    const book = () => { UI.closeModal(); quickAppoint(uid); };
    const tour = tourButton(l, u, {book:canBook ? book : null});
    const openCompare = el('button',{class:'btn btn-ghost detail-compare',text:'查看已选对比',onclick:viewSelection});
    box.append(el('div', {class:'view-actions'}, [
      tour, intentButton(u, showUnitDetail),
      el('button',{class:'btn btn-ghost',text:'收藏',onclick:()=>addFav(uid)}),
      compareButton(l.id),openCompare,
      canBook ? el('button',{class:'btn btn-primary',text:'预约看房',onclick:book})
        : el('button',{class:'btn btn-primary',disabled:true,text:'暂不可预约（'+u.status+'）'}),
    ]), floorPlan(l,{unit:u}));
    if(!canBook) box.append(el('div',{class:'uc-unavail',text:'该房源当前状态为「'+u.status+'」，暂不可预约看房'}));
    box.appendChild(el('h3', { class: 'panel-title mt', text: '户型智能评估明细' }));
    const dl = el('div', { class: 'ev-dim-list' });
    r.dimensions.forEach((dm) => {
      dl.appendChild(el('div', { class: 'ev-dim' }, [
        el('div', { class: 'ev-dim-head' }, [
          el('div', { class: 'ev-dim-name' }, [dm.name, el('span', { class: 'w', text: `权重 ${(dm.weight * 100).toFixed(0)}%` })]),
          el('div', { class: 'ev-dim-score', style: `color:${UI.scoreColor(dm.score)}`, text: dm.score }),
        ]),
        scoreBar(dm.score),
        el('div', { class: 'ev-dim-reason', text: dm.reason }),
      ]));
    });
    box.appendChild(dl);
    box.appendChild(el('div', { class: 'ev-comment', text: r.comment }));
    UI.modal('房源详情', box);
    syncCompareActions();
    if(enterTour) tour.click();
  } catch (e) {
    if (loading.isConnected && $('#modalMask').classList.contains('show')) {
      UI.modal('房源详情', UI.empty(e.message));
    }
  }
}
