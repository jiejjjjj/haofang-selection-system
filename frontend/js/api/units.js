import { get, qs, put, del } from '../core/request.js';

export const unitsApi = {
  intentions: () => get('/api/intentions'),
  setIntent: (id, selected) => (selected ? put : del)('/api/intentions/' + encodeURIComponent(id)),
  units: (params) => get('/api/units' + qs(params)),
  unitDetail: (id) => get(`/api/units/${id}`),
};
