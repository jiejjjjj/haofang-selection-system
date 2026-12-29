import { state } from './store.js';
import { UI } from '../ui.js';

const { $$ } = UI;

const views = new Map();

export function registerViews(renderers) {
  for (const [key, render] of Object.entries(renderers)) views.set(key, render);
}

/* ================= 视图切换 ================= */
export function goto(view, skipHash) {
  if(state.currentView==='projects' && view!=='projects') state.listPosition=window.scrollY;
  state.currentView = view;
  window.dispatchEvent(new Event('viewchange'));
  $$('.view').forEach((v) => v.classList.toggle('active', v.id === 'view-' + view));
  $$('.nav-item').forEach((n) => n.classList.toggle('active', n.dataset.view === view));
  if (!skipHash && ('#' + view) !== location.hash) {
    history.replaceState(null, '', '#' + view);
  }
  window.scrollTo({ top: 0, behavior: 'instant' });
  const fn = views.get(view);
  if (fn) fn();
}
