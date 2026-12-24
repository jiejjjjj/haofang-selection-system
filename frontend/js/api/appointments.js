import { get, post, put, del, qs } from '../core/request.js';

export const appointmentsApi = {
  // 兼容旧调用（传状态字符串）与新调用（{ status, visit_date, name }）
  appointments: (params) => {
    const q = typeof params === 'string' ? { status: params } : (params || {});
    return get('/api/appointments' + qs(q));
  },
  createAppointment: (payload) => post('/api/appointments', payload),
  updateAppointment: (id, status) => put(`/api/appointments/${id}`, { status }),
  deleteAppointment: (id) => del(`/api/appointments/${id}`),
};
