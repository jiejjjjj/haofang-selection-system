import { refreshNotices } from '../components/notifications.js';
import { appointmentsApi } from '../api/appointments.js';
import { unitsApi } from '../api/units.js';
import { fillSelect } from '../components/select.js';
import { goto } from '../core/router.js';
import { state } from '../core/store.js';
import { UI } from '../ui.js';

const { $, el, esc } = UI;

/* 预约状态可执行的下一步操作，与后端 APPOINTMENT_TRANSITIONS 保持一致；前台与后台共用 */
const NEXT_ACTIONS = {
  '待确认': [
    { label: '确认预约', short: '确认', to: '已确认', cls: 'btn-primary' },
    { label: '取消预约', short: '取消', to: '已取消', cls: 'btn-danger' },
  ],
  '已确认': [
    { label: '标记完成', short: '完成', to: '已完成', cls: 'btn-primary' },
    { label: '取消预约', short: '取消', to: '已取消', cls: 'btn-danger' },
  ],
};

export function appointmentActions(status, short) {
  return (NEXT_ACTIONS[status] || []).map((a) => ({
    to: a.to, cls: a.cls, label: short ? a.short : a.label,
  }));
}

/* 预约页预选目标：交给 renderAppointment 在房源选项就绪后再选中，避免慢请求或定时器竞态 */
let pendingUnitId = null;
let unitOptionsReady = false;
let unitOptionsPromise = null;
let listSeq = 0;

export function quickAppoint(uid) {
  const source=state.currentView;
  const back=$('#backToListing');
  back.hidden=!['projects','pick','favorites','advisor'].includes(source);
  back.onclick=()=>goto(source);
  pendingUnitId = uid || null;
  goto('appointment');
}

function optionText(projectName, u, l) {
  return `${projectName || ''} ${u.building_name} ${u.floor}层 ${u.room_no}室 · ${l.name} · ${(u.total_price / 10000).toFixed(1)}万`.trim();
}

function setApptMsg(text, isErr) {
  const msg = $('#apMsg');
  msg.className = 'form-msg' + (text ? (isErr ? ' err' : ' ok') : '');
  msg.textContent = text || '';
}

/* 加载前 200 套在售房源作为下拉选项（只成功加载一次） */
async function ensureUnitOptions() {
  if (unitOptionsReady) return;
  if (!unitOptionsPromise) {
    unitOptionsPromise = (async () => {
      const res = await unitsApi.units({ status: '在售', page_size: 200, sort_by: 'score' });
      fillSelect($('#apUnit'), res.items.map((it) => ({
        v: it.unit.id,
        t: optionText(it.project_name, it.unit, it.layout),
      })), '请选择房源');
      const now = new Date(Date.now() + 86400000);
      now.setMinutes(0, 0, 0);
      $('#apTime').value = new Date(+now - now.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
      unitOptionsReady = true;
    })();
  }
  try {
    await unitOptionsPromise;
  } catch (e) {
    unitOptionsPromise = null;
    throw e;
  }
}

/* 按目标房源 ID 查详情后预选：不在前 200 条也可选中；不存在或非在售给出明确提示 */
async function applyPendingUnit() {
  if (!pendingUnitId) return;
  const uid = pendingUnitId;
  pendingUnitId = null;
  const sel = $('#apUnit');
  sel.value='';
  try {
    const d = await unitsApi.unitDetail(uid);
    const u = d.unit;
    if (u.status !== '在售') {
      setApptMsg(`该房源当前状态为「${u.status}」，暂不可预约，请改用其他在售房源`, true);
      return;
    }
    if (!Array.from(sel.options).some((o) => o.value === uid)) {
      sel.appendChild(el('option', { value: uid, text: optionText(d.project ? d.project.name : '', u, d.layout) }));
    }
    sel.value = uid;
    setApptMsg(`已为您预选房源：${d.project ? d.project.name + ' ' : ''}${u.building_name} ${u.floor}层 ${u.room_no}室`, false);
  } catch (e) {
    setApptMsg(/不存在/.test(e.message) ? '目标房源不存在或已下架，请重新选择在售房源' : e.message, true);
  }
}

/* ================= 预约看房 ================= */
export async function renderAppointment() {
  if (!state.meta) return;
  try {
    await ensureUnitOptions();
  } catch (e) {
    const list = $('#apList');
    list.innerHTML = '';
    list.appendChild(UI.empty(e.message));
    return;
  }
  await applyPendingUnit();
  await loadAppointments();
}

function apptQuery() {
  return {
    status: $('#apFilter').value,
    visit_date: $('#apDate').value,
    name: $('#apNameFilter').value.trim(),
  };
}

async function loadAppointments() {
  const list = $('#apList');
  const seq = ++listSeq;
  list.innerHTML = '';
  list.appendChild(UI.loading());
  const params = apptQuery();
  try {
    const rows = await appointmentsApi.appointments(params);
    if (seq !== listSeq) return;
    list.innerHTML = '';
    if (!rows.length) {
      const filtered = params.status || params.visit_date || params.name;
      list.appendChild(UI.empty(filtered ? '没有符合筛选条件的预约记录，请调整或清空条件' : '暂无预约记录'));
      return;
    }
    rows.forEach((a) => list.appendChild(apptItem(a, true)));
  } catch (e) {
    if (seq !== listSeq) return;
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
  const actions = withActions ? appointmentActions(a.status) : [];
  if (actions.length) {
    const acts = el('div', { class: 'ap-actions' });
    actions.forEach((act) => acts.appendChild(el('button', {
      class: `btn btn-sm ${act.cls}`, text: act.label, onclick: () => updAppt(a.id, act.to),
    })));
    item.appendChild(acts);
  }
  return item;
}

export async function updAppt(id, status) {
  try {
    await appointmentsApi.updateAppointment(id, status);
    refreshNotices();
    UI.toast(`预约状态已更新为「${status}」`);
    if (state.currentView === 'appointment') loadAppointments();
    if (state.currentView === 'admin') goto('admin');
  } catch (e) { UI.toast(e.message, true); }
}

async function submitAppointment() {
  const payload = {
    unit_id: $('#apUnit').value,
    visitor_name: $('#apName').value.trim(),
    phone: $('#apPhone').value.trim(),
    visit_time: ($('#apTime').value || '').replace('T', ' '),
    remark: $('#apRemark').value.trim(),
  };
  if (!payload.unit_id) { setApptMsg('请选择要预约的房源', true); return; }
  try {
    const r = await appointmentsApi.createAppointment(payload);
    refreshNotices();
    setApptMsg(`预约提交成功，预约编号 ${r.appointment.id}。${r.appointment.notify}`, false);
    $('#apRemark').value = '';
    UI.toast('预约提交成功');
    loadAppointments();
  } catch (e) {
    setApptMsg(e.message, true);
  }
}

export function bindAppointments() {
  // 预约
  $('#btnAppointment').addEventListener('click', submitAppointment);
  // 预约记录筛选：状态、看房日期、看房人姓名可单用或组合
  $('#apFilter').addEventListener('change', loadAppointments);
  $('#apDate').addEventListener('change', loadAppointments);
  $('#apNameFilter').addEventListener('keydown', (e) => { if (e.key === 'Enter') loadAppointments(); });
  $('#btnApQuery').addEventListener('click', loadAppointments);
  $('#btnApClear').addEventListener('click', () => {
    $('#apFilter').value = '';
    $('#apDate').value = '';
    $('#apNameFilter').value = '';
    loadAppointments();
  });
}
