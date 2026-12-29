import { goto } from '../core/router.js';
import { state } from '../core/store.js';
import { UI } from '../ui.js';

const { $ } = UI;

export function compareButton(lid) {
  const button = UI.el('button', {
    class: 'btn btn-ghost pick-layout',
    'data-compare': lid,
    onclick: () => toggleCompare(lid, !state.compareIds.includes(lid)),
  });
  setLabel(button);
  return button;
}

function setLabel(button) {
  const on = state.compareIds.includes(button.dataset.compare);
  button.textContent = on ? '移出对比' : '加入对比';
  button.setAttribute('aria-pressed', String(on));
}

export function viewSelection() {
  UI.closeModal();
  state.jumpToReport = state.compareIds.length >= 2;
  goto('compare');
}

export function syncCompareActions() {
  UI.$$('[data-compare]').forEach(setLabel);
  UI.$$('.unit-card[data-layout]').forEach((card) => {
    const on = state.compareIds.includes(card.dataset.layout);
    card.classList.toggle('picked', on);
    const check = card.querySelector('.uc-check');
    if (check) check.checked = on;
  });
  const detail = $('.detail-compare');
  if (detail) detail.hidden = state.compareIds.length < 2;
  const tray = $('#shortlist');
  if (tray) {
    tray.hidden = !state.compareIds.length || state.currentView === 'compare';
    $('#shortlistGo').textContent =
      state.compareIds.length < 2
        ? '已选 1 个户型 · 再选一个'
        : '查看对比 · ' + state.compareIds.length + ' 个户型';
  }
  const goBtn = $('#btnGoCompare');
  if (goBtn) {
    goBtn.style.display = state.compareIds.length ? '' : 'none';
    goBtn.textContent = `去对比（已选 ${state.compareIds.length}）`;
  }
  const cmpBtn = $('#btnCompare');
  if (cmpBtn) cmpBtn.disabled = state.compareIds.length < 2;
  const exportBtn = $('#btnExportCompare');
  if (exportBtn) {
    const valid = Boolean(
      state.compareResult &&
        state.compareIds.length >= 2 &&
        state.compareResult.layouts &&
        state.compareResult.layouts.map((l) => l.id).join(',') === state.compareIds.join(','),
    );
    exportBtn.disabled = !valid;
  }
}

export function invalidateCompareResult() {
  state.compareResult = null;
  syncCompareActions();
}

export function clearCompareSelection() {
  state.compareIds = [];
  invalidateCompareResult();
}

export function toggleCompare(lid, on) {
  const i = state.compareIds.indexOf(lid);
  if (on) {
    if (i < 0) {
      if (state.compareIds.length >= state.meta.max_compare) {
        UI.toast(`最多同时对比 ${state.meta.max_compare} 个户型`, true);
        return false;
      }
      state.compareIds.push(lid);
    }
  } else if (i >= 0) {
    state.compareIds.splice(i, 1);
  }
  invalidateCompareResult();
  return true;
}
