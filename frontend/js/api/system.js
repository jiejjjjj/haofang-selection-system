import { get, post } from '../core/request.js';

export const systemApi = {
  health: () => get('/api/health'),
  meta: () => get('/api/meta'),
  overview: () => get('/api/overview'),
  dashboard: () => get('/api/admin/dashboard'),
  seed: () => post('/api/admin/seed'),
};
