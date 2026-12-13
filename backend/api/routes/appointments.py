from backend.core.response import ok, fail
from backend.core.validation import strings


def appointments(service, params, query, body):
    return ok(service.appointment.list_appointments(query.get("status") or None))


def appointment_add(service, params, query, body):
    strings(body, "unit_id", "phone", "visitor_name", "visit_time", "remark")
    r = service.appointment.create_appointment(body)
    return ok(r) if r.get("ok") else fail(r.get("error", "预约失败"))


def appointment_update(service, params, query, body):
    strings(body, "status")
    r = service.appointment.update_appointment(params["aid"], body.get("status", ""))
    return ok(r) if r.get("ok") else fail(r.get("error", "操作失败"))


def appointment_del(service, params, query, body):
    r = service.appointment.delete_appointment(params["aid"])
    return ok(r) if r.get("ok") else fail(r.get("error", "记录不存在"))


ROUTES = [
    ("GET", r"/api/appointments", appointments),
    ("POST", r"/api/appointments", appointment_add),
    ("PUT", r"/api/appointments/(?P<aid>[\w\-]+)", appointment_update),
    ("DELETE", r"/api/appointments/(?P<aid>[\w\-]+)", appointment_del),
]
