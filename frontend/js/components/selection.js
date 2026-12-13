import { state } from '../core/store.js';
import { UI } from '../ui.js';

const { $ } = UI;

export function toggleCompare(lid, on) {
  const i = state.compareIds.indexOf(lid);
  if (on) {
    if (i < 0) {
      if (state.compareIds.length >= state.meta.max_compare) {
        UI.toast(`最多同时对比 ${state.meta.max_compare} 个户型`, true);
        return;
      }
      state.compareIds.push(lid);
    }
  } else if (i >= 0) {
    state.compareIds.splice(i, 1);
  }
  $('#btnGoCompare').style.display = state.compareIds.length ? '' : 'none';
  $('#btnGoCompare').textContent = `去对比（已选 ${state.compareIds.length}）`;
}
