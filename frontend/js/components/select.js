import { state } from '../core/store.js';
import { UI } from '../ui.js';

const { el } = UI;

export function fillSelect(sel, items, placeholder) {
  const old = sel.value;
  sel.innerHTML = '';
  if (placeholder !== undefined) sel.appendChild(el('option', { value: '', text: placeholder }));
  items.forEach((it) => sel.appendChild(el('option', { value: it.v, text: it.t })));
  if (old) sel.value = old;
}

export function fillAlgoSelect(sel) {
  const algos = state.meta.rules.sort_algorithms;
  sel.innerHTML = '';
  Object.keys(algos).forEach((k) => {
    sel.appendChild(el('option', { value: k, text: algos[k] }));
  });
  sel.value = 'quick';
}
