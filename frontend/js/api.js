/* =====================================================================
   接口封装层：统一处理请求、错误与 JSON 解析。
   与后端 backend/api/server.py 中的路由一一对应。
   ===================================================================== */
const API = (() => {
  const base = '';

  async function request(method, path, body) {
    const opt = { method, headers: {} };
    if (body !== undefined) {
      opt.headers['Content-Type'] = 'application/json';
      opt.body = JSON.stringify(body);
    }
    let res;
    try {
      res = await fetch(base + path, opt);
    } catch (e) {
      throw new Error('无法连接到服务，请确认后端已启动');
    }
    let json;
    try {
      json = await res.json();
    } catch (e) {
      throw new Error(`响应解析失败（HTTP ${res.status}）`);
    }
    if (!res.ok || json.ok === false) {
      throw new Error(json.error || `请求失败（HTTP ${res.status}）`);
    }
    return json.data;
  }

  const get = (p) => request('GET', p);
  const post = (p, b) => request('POST', p, b || {});
  const put = (p, b) => request('PUT', p, b || {});
  const del = (p) => request('DELETE', p);

  /** 把对象转成查询串，跳过空值 */
  function qs(params) {
    const parts = [];
    Object.keys(params || {}).forEach((k) => {
      const v = params[k];
      if (v === undefined || v === null || v === '') return;
      parts.push(`${encodeURIComponent(k)}=${encodeURIComponent(v)}`);
    });
    return parts.length ? '?' + parts.join('&') : '';
  }

  return {
    health: () => get('/api/health'),
    meta: () => get('/api/meta'),
    overview: () => get('/api/overview'),

    projects: () => get('/api/projects'),
    project: (id) => get(`/api/projects/${id}`),
    buildings: (pid) => get('/api/buildings' + qs({ project_id: pid })),
    buildingGrid: (bid) => get(`/api/buildings/${bid}/grid`),

    layouts: (pid) => get('/api/layouts' + qs({ project_id: pid })),
    layout: (id) => get(`/api/layouts/${id}`),
    layoutRank: (top, algo) => get('/api/layouts/rank' + qs({ top, algorithm: algo })),
    evaluateLayout: (id) => get(`/api/layouts/${id}/evaluate`),
    compareLayouts: (ids, weights) => post('/api/layouts/compare', { layout_ids: ids, weights }),

    units: (params) => get('/api/units' + qs(params)),
    unitDetail: (id) => get(`/api/units/${id}`),
    evaluateUnit: (id) => get(`/api/units/${id}/evaluate`),

    advise: (profile, topN) => post('/api/advisor/recommend', { profile, top_n: topN }),

    favorites: () => get('/api/favorites'),
    addFavorite: (uid) => post('/api/favorites', { unit_id: uid }),
    removeFavorite: (uid) => del(`/api/favorites/${uid}`),

    appointments: (status) => get('/api/appointments' + qs({ status })),
    createAppointment: (payload) => post('/api/appointments', payload),
    updateAppointment: (id, status) => put(`/api/appointments/${id}`, { status }),
    deleteAppointment: (id) => del(`/api/appointments/${id}`),

    dashboard: () => get('/api/admin/dashboard'),
    seed: () => post('/api/admin/seed'),
  };
})();
