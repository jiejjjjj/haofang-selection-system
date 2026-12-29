import { get } from '../core/request.js';
import { UI } from '../ui.js';

const { $, el } = UI;
const storageKey = 'haofang.inbox.v1';
let messages = [],
  revision = 0,
  memory = {};

function saved() {
  try {
    return JSON.parse(localStorage.getItem(storageKey)) || memory;
  } catch {
    return memory;
  }
}

function mark(keys, flag) {
  const status = saved();
  keys.forEach((key) => {
    status[key] = { ...status[key], [flag]: true };
  });
  memory = status;
  try {
    localStorage.setItem(storageKey, JSON.stringify(status));
  } catch {
    /* 存储不可用时在本页内去重 */
  }
  render();
}

function description(m) {
  return (m.reminder ? '即将到访 · ' : '看房预约 · ') + m.status + '　' + m.visit_time + '　' + m.location;
}

function render() {
  const status = saved();
  const count = messages.filter((m) => !status[m.key]?.read).length;
  $('#unread').textContent = count ? count + ' 条未读' : '暂无未读';
  $('#readAll').disabled = !count;
  const list = $('#messages');
  list.replaceChildren(
    ...messages.map((m) => {
      const read = status[m.key]?.read;
      return el('button', {
        class: read ? 'seen' : 'new',
        text: description(m) + (read ? '　已读' : '　标为已读'),
        disabled: read,
        onclick: () => mark([m.key], 'read'),
      });
    }),
  );
  if (!messages.length) list.textContent = '暂无预约消息';
}

function remind() {
  const popup = $('#visitReminder');
  const due = messages.filter((m) => m.reminder);
  if (popup && !due.some((m) => m.key === popup.dataset.key)) popup.close();
  if (document.hidden || popup) return;
  const status = saved();
  const next = due.find((m) => !status[m.key]?.shown && !status[m.key]?.read);
  if (!next) return;
  const dialog = el('dialog', { id: 'visitReminder', 'data-key': next.key, 'aria-label': '看房提醒' }, [
    el('h3', { text: '看房提醒 · ' + next.status }),
    el('p', { text: next.location }),
    el('strong', { text: next.visit_time }),
    el('p', {
      text:
        next.status === '待确认'
          ? '距离预约时间不足 30 分钟，请先联系顾问确认。'
          : '距离预约时间不足 30 分钟，请安排好出行。',
    }),
    el('button', { class: 'btn btn-primary', text: '我知道了', onclick: () => dialog.close() }),
  ]);
  document.body.append(dialog);
  dialog.onclose = () => {
    dialog.remove();
    mark([next.key], 'read');
    remind();
  };
  dialog.onkeydown = (e) => e.stopPropagation();
  dialog.showModal();
  mark([next.key], 'shown');
}

export async function refreshNotices() {
  const current = ++revision;
  try {
    const data = await get('/api/notifications');
    if (current !== revision) return;
    messages = data;
    render();
    remind();
  } catch {
    if (current === revision) $('#unread').textContent = '暂时无法更新';
  }
}

export function bindNotifications() {
  $('#readAll').onclick = () =>
    mark(
      messages.map((m) => m.key),
      'read',
    );
  $('#inbox').ontoggle = () => {
    if ($('#inbox').open) refreshNotices();
  };
  window.addEventListener('storage', (e) => {
    if (e.key === storageKey) render();
  });
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) refreshNotices();
  });
  setInterval(refreshNotices, 15000);
  refreshNotices();
}
