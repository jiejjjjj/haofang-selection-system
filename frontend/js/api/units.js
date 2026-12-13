import { get, qs } from '../core/request.js';

export const unitsApi = {
  units: (params) => get('/api/units' + qs(params)),
  unitDetail: (id) => get(`/api/units/${id}`),
};
