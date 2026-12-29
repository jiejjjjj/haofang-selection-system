import { viewSelection, clearCompareSelection, syncCompareActions } from './components/selection.js';
import { bindNotifications } from './components/notifications.js';
import { systemApi } from './api/system.js';
import { showUnitDetail } from './components/unit-detail.js';
import { registerViews, goto } from './core/router.js';
import { state } from './core/store.js';
import { renderAdmin, bindAdmin } from './pages/admin.js';
import { renderAdvisor, bindAdvisor } from './pages/advisor.js';
import { renderAppointment, bindAppointments } from './pages/appointments.js';
import { renderCompare, bindComparison } from './pages/comparison.js';
import { renderEvaluate, bindEvaluation } from './pages/evaluation.js';
import { renderFavorites } from './pages/favorites.js';
import { renderHome, bindHome } from './pages/home.js';
import { renderPick } from './pages/pick.js';
import { renderProjects, bindUnits } from './pages/units.js';
import { UI } from './ui.js';

const { $, $$, esc } = UI;

const VIEW_RENDERERS = {
  home: renderHome,
  projects: renderProjects,
  pick: renderPick,
  evaluate: renderEvaluate,
  advisor: renderAdvisor,
  compare: renderCompare,
  appointment: renderAppointment,
  favorites: renderFavorites,
  admin: renderAdmin,
};

registerViews(VIEW_RENDERERS);

/* ================= 事件绑定 ================= */
function bindEvents() {
  $$('.nav-item').forEach((n) => {
    n.addEventListener('click', () => goto(n.dataset.view));
  });
  $$('[data-goto]').forEach((b) => {
    b.addEventListener('click', () => goto(b.dataset.goto));
  });

  $('#shortlistGo').onclick=viewSelection;
  $('#shortlistClear').onclick=clearCompareSelection;
  window.addEventListener('viewchange',syncCompareActions);
  bindNotifications();
  bindUnits();
  bindHome();
  bindEvaluation();
  bindAdvisor();
  bindComparison();
  bindAppointments();
  bindAdmin();

  // 弹层
  $('#modalClose').addEventListener('click', UI.closeModal);
  $('#modalMask').addEventListener('click', (e) => { if (e.target.id === 'modalMask') UI.closeModal(); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !document.querySelector('dialog[open]')) UI.closeModal(); });
}

/* ================= 启动 ================= */
async function boot() {
  try {
    state.meta = await systemApi.meta();
    state.projects = state.meta.projects;
    $('#verBadge').textContent = 'v' + state.meta.app.version;
    document.title = state.meta.app.name;
    bindEvents();
    // 支持 #view 与 #view=param 形式的地址直达（便于分享与自动化测试）
    const hash = (location.hash || '').replace('#', '');
    const eq = hash.indexOf('=');
    const hview = eq > 0 ? hash.slice(0, eq) : hash;
    const hparam = eq > 0 ? hash.slice(eq + 1) : '';
    if (hash) {
      // 深链进入时关闭过渡动画，保证自动化截图稳定
      document.body.classList.add('no-anim');
    }
    if (hview === 'unit' && hparam) {
      goto('projects', true);
      showUnitDetail(hparam);
    } else {
      goto(Object.hasOwn(VIEW_RENDERERS, hview) ? hview : 'home', true);
    }
  } catch (e) {
    document.querySelector('main').innerHTML =
      `<div class="panel"><div class="empty-tip">初始化失败：${esc(e.message)}<br><br>
       请确认已通过 <code>python -m main</code> 启动后端服务。</div></div>`;
  }
}

document.addEventListener('DOMContentLoaded', boot);
window.__state = state;   // 便于自动化测试与截图脚本读取状态
