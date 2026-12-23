import { appointmentsApi } from '../api/appointments.js';
import { systemApi } from '../api/system.js';
import { apptItem, updAppt } from './appointments.js';
import { UI } from '../ui.js';

const { $, el, barChart } = UI;

/* ================= 后台管理 ================= */
export async function renderAdmin() {
  try {
    const d = await systemApi.dashboard();
    const ov = d.overview;
    const stats = $('#adminStats');
    stats.innerHTML = '';
    [
      { k: '房源总数', v: ov.unit_count, s: `在售 ${ov.unit_available} 套` },
      { k: '户型种类', v: ov.layout_count, s: `平均得分 ${ov.avg_score} 分` },
      { k: '预约总量', v: ov.appointment_count, s: `待确认 ${ov.appointment_pending} 条` },
      { k: '收藏记录', v: ov.favorite_count, s: '演示会话' },
      { k: '总价区间', v: `${ov.price_min}–${ov.price_max}`, s: '单位：万元' },
      { k: '均价', v: ov.price_avg, s: '单位：万元' },
    ].forEach((c) => {
      stats.appendChild(el('div', { class: 'stat-card' }, [
        el('div', { class: 'k', text: c.k }),
        el('div', { class: 'v', text: c.v }),
        el('div', { class: 's', text: c.s }),
      ]));
    });

    const statusColors = { '在售': '#2e7d32', '已认购': '#ef6c00', '已签约': '#c62828', '锁定': '#90a4ae' };
    $('#adminStatusChart').replaceWith(
      Object.assign(barChart(
        Object.keys(ov.by_status).map((k) => ({
          label: k, value: ov.by_status[k], text: ov.by_status[k] + ' 套',
          color: statusColors[k] || '#0f6b5c',
        }))
      ), { id: 'adminStatusChart' })
    );
    $('#adminTimeline').replaceWith(
      Object.assign(barChart(
        d.timeline.map((t) => ({ label: t.date, value: t.count, text: t.count + ' 条' })),
        { suffix: '' }
      ), { id: 'adminTimeline' })
    );

    const recent = $('#adminRecent');
    recent.innerHTML = '';
    (d.recent_appointments.length ? d.recent_appointments : []).forEach((a) => recent.appendChild(apptItem(a, false)));
    if (!d.recent_appointments.length) recent.appendChild(UI.empty('暂无预约'));

    await loadAdminAppts();
  } catch (e) {
    UI.toast(e.message, true);
  }
}

async function loadAdminAppts() {
  const list = $('#adminApptList');
  list.innerHTML = '';
  try {
    const rows = await appointmentsApi.appointments($('#adminApFilter').value);
    if (!rows.length) { list.appendChild(UI.empty('暂无预约')); return; }
    rows.forEach((a) => {
      const item = apptItem(a, false);
      const acts = el('div', { class: 'ap-actions' });
      if (a.status === '待确认') acts.appendChild(el('button', { class: 'btn btn-sm btn-primary', text: '确认', onclick: () => updAppt(a.id, '已确认') }));
      if (a.status === '已确认') acts.appendChild(el('button', { class: 'btn btn-sm btn-primary', text: '完成', onclick: () => updAppt(a.id, '已完成') }));
      if (a.status !== '已取消') acts.appendChild(el('button', { class: 'btn btn-sm btn-danger', text: '取消', onclick: () => updAppt(a.id, '已取消') }));
      acts.appendChild(el('button', { class: 'btn btn-sm btn-ghost', text: '删除', onclick: () => delAppt(a.id) }));
      item.appendChild(acts);
      list.appendChild(item);
    });
  } catch (e) {
    list.innerHTML = '';
    list.appendChild(UI.empty(e.message));
  }
}

async function delAppt(id) {
  try {
    await appointmentsApi.deleteAppointment(id);
    UI.toast('预约记录已删除');
    renderAdmin();
  } catch (e) { UI.toast(e.message, true); }
}


export function bindAdmin() {
  // 后台
  $('#adminApFilter').addEventListener('change', loadAdminAppts);
  $('#btnAdminRefresh').addEventListener('click', renderAdmin);
  $('#btnReseed').addEventListener('click', async () => {
    if (!confirm('确定要重置为初始演示数据吗？当前预约与收藏记录将被清空。')) return;
    try {
      await systemApi.seed();
      UI.toast('演示数据已重置');
      renderAdmin();
    } catch (e) { UI.toast(e.message, true); }
  });
}
