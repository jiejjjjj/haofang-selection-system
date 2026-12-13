import { get, qs } from '../core/request.js';

export const catalogApi = {
  projects: () => get('/api/projects'),
  project: (id) => get(`/api/projects/${id}`),
  buildings: (pid) => get('/api/buildings' + qs({ project_id: pid })),
  buildingGrid: (bid) => get(`/api/buildings/${bid}/grid`),

  layouts: (pid) => get('/api/layouts' + qs({ project_id: pid })),
  layout: (id) => get(`/api/layouts/${id}`),
  layoutRank: (top, algo) => get('/api/layouts/rank' + qs({ top, algorithm: algo })),
};
