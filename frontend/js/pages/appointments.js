import { appointmentsApi } from '../api/appointments.js';
import { unitsApi } from '../api/units.js';
import { fillSelect } from '../components/select.js';
import { goto } from '../core/router.js';
import { state } from '../core/store.js';
import { UI } from '../ui.js';

const { $, el, esc } = UI;

export function quickAppoint(uid) {
  goto('appointment');
  setTimeout(() => { if ($('#apUnit')) $('#apUnit').value = uid; }, 60);
}

/* ================= 预约看房 ================= */
export async function renderAppointment() {
  if (!state.meta) return;
  if (!$('#apUnit').options.length) {
    const res = await unitsApi.units({ status: '在售', page_size: 200, sort_by: 'score' });
    fillSelect($('#apUnit'), res.items.map((it) => ({
      v: it.unit.id,
      t: `${it.project_name} ${it.unit.building_name} ${it.unit.floor}层 ${it.unit.room_no}室 · ${it.layout.name} · ${(it.unit.total_price / 10000).toFixed(1)}万`,
    })), '请选择房源');
    const now = new Date(Date.now() + 86400000);
    now.setMinutes(0, 0, 0);
    $('#apTime').value = now.toISOString().slice(0, 16);
    $('#apFilter').onchange = loadAppointments;
  }
  await loadAppointments();
}

async function loadAppointments() {
  const list = $('#apList');
  list.innerHTML = '';
  list.appendChild(UI.loading());
  try {
    const rows = await appointmentsApi.appointments($('#apFilter').value);
    list.innerHTML = '';
    if (!rows.length) { list.appendChild(UI.empty('暂无预约记录')); return; }
    rows.forEach((a) => list.appendChild(apptItem(a, true)));
  } catch (e) {
    list.innerHTML = '';
    list.appendChild(UI.empty(e.message));
  }
}

export function apptItem(a, withActions) {
  const item = el('div', { class: 'appt-item' }, [
    el('div', { class: 'ap-head' }, [
      el('div', { class: 'ap-title', text: `${a.project_name} ${a.building_name} ${a.room_no}室` }),
      el('span', { class: 'st-badge sb-' + a.status, text: a.status }),
    ]),
    el('div', { class: 'ap-meta', html: `看房人 <b>${esc(a.visitor_name)}</b>　电话 <b>${esc(a.phone)}</b><br>看房时间 <b>${esc(a.visit_time)}</b>${a.remark ? `<br>备注：${esc(a.remark)}` : ''}` }),
  ]);
  if (a.notify) item.appendChild(el('div', { class: 'ap-notify', text: a.notify }));
  if (withActions && a.status !== '已完成' && a.status !== '已取消') {
    const acts = el('div', { class: 'ap-actions' });
    if (a.status === '待确认') {
      acts.appendChild(el('button', { class: 'btn btn-sm btn-primary', text: '确认预约', onclick: () => updAppt(a.id, '已确认') }));
    }
    if (a.status === '已确认') {
      acts.appendChild(el('button', { class: 'btn btn-sm btn-primary', text: '标记完成', onclick: () => updAppt(a.id, '已完成') }));
    }
    acts.appendChild(el('button', { class: 'btn btn-sm btn-danger', text: '取消预约', onclick: () => updAppt(a.id, '已取消') }));
    item.appendChild(acts);
  }
  return item;
}

export async function updAppt(id, status) {
  try {
    await appointmentsApi.updateAppointment(id, status);
    UI.toast(`预约状态已更新为「${status}」`);
    if (state.currentView === 'appointment') loadAppointments();
    if (state.currentView === 'admin') goto('admin');
  } catch (e) { UI.toast(e.message, true); }
}

async function submitAppointment() {
  const msg = $('#apMsg');
  msg.className = 'form-msg';
  msg.textContent = '';
  const payload = {
    unit_id: $('#apUnit').value,
    visitor_name: $('#apName').value.trim(),
    phone: $('#apPhone').value.trim(),
    visit_time: ($('#apTime').value || '').replace('T', ' '),
    remark: $('#apRemark').value.trim(),
  };
  if (!payload.unit_id) { msg.className = 'form-msg err'; msg.textContent = '请选择要预约的房源'; return; }
  try {
    const r = await appointmentsApi.createAppointment(payload);
    msg.className = 'form-msg ok';
    msg.textContent = `预约提交成功，预约编号 ${r.appointment.id}。${r.appointment.notify}`;
    $('#apRemark').value = '';
    UI.toast('预约提交成功');
    loadAppointments();
  } catch (e) {
    msg.className = 'form-msg err';
    msg.textContent = e.message;
  }
}


export function bindAppointments() {
  // 预约
  $('#btnAppointment').addEventListener('click', submitAppointment);
}
