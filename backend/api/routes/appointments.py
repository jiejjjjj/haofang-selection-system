from backend import config as C
from backend.core.response import ok, fail, InvalidRequest
from backend.core.validation import strings, date_text


def appointments(service, params, query, body):
    status = query.get("status") or None
    if status is not None and status not in C.APPOINTMENT_STATUSES:
        raise InvalidRequest("status 不在允许范围内")
    visit_date = date_text(query, "visit_date")
    name = (query.get("name") or "").strip() or None
    return ok(service.appointment.list_appointments(
        status=status, visit_date=visit_date, name=name))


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


def notifications(service, params, query, body):
    return ok(service.appointment.notifications())


ROUTES = [
    ("GET", r"/api/notifications", notifications),
    ("GET", r"/api/appointments", appointments),
    ("POST", r"/api/appointments", appointment_add),
    ("PUT", r"/api/appointments/(?P<aid>[\w\-]+)", appointment_update),
    ("DELETE", r"/api/appointments/(?P<aid>[\w\-]+)", appointment_del),
]
