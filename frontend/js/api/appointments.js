import { get, post, put, del, qs } from '../core/request.js';

export const appointmentsApi = {
  appointments: (status) => get('/api/appointments' + qs({ status })),
  createAppointment: (payload) => post('/api/appointments', payload),
  updateAppointment: (id, status) => put(`/api/appointments/${id}`, { status }),
  deleteAppointment: (id) => del(`/api/appointments/${id}`),
};
