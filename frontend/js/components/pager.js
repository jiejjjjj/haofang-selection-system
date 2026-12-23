import { UI } from '../ui.js';

const { $, el } = UI;

export function renderPager(res, doSearch) {
  const pager = $('#unitPager');
  pager.innerHTML = '';
  if (res.pages <= 1) return;
  const add = (label, page, opts) => {
    const o = opts || {};
    pager.appendChild(el('button', {
      text: label, disabled: o.disabled, class: o.active ? 'active' : '',
      onclick: () => { if (!o.disabled && !o.active) doSearch(page); },
    }));
  };
  add('上一页', res.page - 1, { disabled: res.page <= 1 });
  const win = [];
  for (let i = 1; i <= res.pages; i++) {
    if (i === 1 || i === res.pages || Math.abs(i - res.page) <= 2) win.push(i);
  }
  let last = 0;
  win.forEach((p) => {
    if (last && p - last > 1) pager.appendChild(el('span', { class: 'pg-info', text: '…' }));
    add(String(p), p, { active: p === res.page });
    last = p;
  });
  add('下一页', res.page + 1, { disabled: res.page >= res.pages });
  pager.appendChild(el('span', { class: 'pg-info', text: `第 ${res.page} / ${res.pages} 页，共 ${res.total} 条` }));
}
