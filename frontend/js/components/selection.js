import { state } from '../core/store.js';
import { UI } from '../ui.js';

const { $ } = UI;

export function syncCompareActions() {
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
      state.compareResult
      && state.compareIds.length >= 2
      && state.compareResult.layouts
      && state.compareResult.layouts.map((l) => l.id).join(',') === state.compareIds.join(','),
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
