import { get, post } from '../core/request.js';

export const evaluationApi = {
  evaluateLayout: (id) => get(`/api/layouts/${id}/evaluate`),
  compareLayouts: (ids, weights) => post('/api/layouts/compare', { layout_ids: ids, weights }),
  evaluateUnit: (id) => get(`/api/units/${id}/evaluate`),

  advise: (profile, topN) => post('/api/advisor/recommend', { profile, top_n: topN }),
};
