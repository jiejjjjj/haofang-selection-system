import time
from typing import Any, Dict, List, Optional
from backend import config as C
from backend.models.entities import Appointment
from backend.repositories.json_store import Repository
from backend.repositories.base import next_id


class AppointmentService:
    def __init__(self, repo: Repository):
        self.repo = repo

    # ============================================================ 预约看房
    def create_appointment(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        unit_id = payload.get("unit_id", "")
        u = self.repo.units.find(unit_id)
        if u is None:
            return {"error": "房源不存在"}
        name = (payload.get("visitor_name") or "").strip()
        phone = (payload.get("phone") or "").strip()
        visit_time = (payload.get("visit_time") or "").strip()
        if not name:
            return {"error": "请填写看房人姓名"}
        if not (len(phone) == 11 and phone.isdigit() and phone.startswith("1")):
            return {"error": "请填写 11 位有效手机号"}
        if not visit_time:
            return {"error": "请选择看房时间"}

        appts = self.repo.appointments.load_all()
        aid = next_id("A", [a.id for a in appts])
        proj = self.repo.projects.find(u.project_id)
        bld = self.repo.buildings.find(u.building_id)
        a = Appointment(
            id=aid,
            unit_id=unit_id,
            project_name=proj.name if proj else "",
            building_name=bld.name if bld else u.building_name,
            room_no=u.room_no,
            visitor_name=name,
            phone=phone,
            visit_time=visit_time,
            remark=payload.get("remark", ""),
            status="待确认",
            create_time=time.time(),
            notify=f"已收到您的预约申请，置业顾问将在 2 小时内电话与您确认 {visit_time} 的看房安排。",
        )
        self.repo.appointments.upsert(a)
        return {"ok": True, "appointment": a.to_dict()}

    def list_appointments(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        appts = [a.to_dict() for a in self.repo.appointments.by_status(status)]
        appts.sort(key=lambda a: -a.get("create_time", 0))
        return appts

    def update_appointment(self, aid: str, status: str) -> Dict[str, Any]:
        if status not in C.APPOINTMENT_STATUSES:
            return {"error": f"非法状态：{status}"}
        a = self.repo.appointments.find(aid)
        if a is None:
            return {"error": "预约记录不存在"}
        a.status = status
        notify_map = {
            "已确认": "您的看房预约已确认，请按时到访售楼处，置业顾问将在门口迎接。",
            "已完成": "感谢您的到访，如需进一步咨询或安排复看，欢迎随时联系。",
            "已取消": "您的预约已取消。如需重新安排看房，可随时在系统中再次预约。",
        }
        a.notify = notify_map.get(status, a.notify)
        self.repo.appointments.upsert(a)
        return {"ok": True, "appointment": a.to_dict()}

    def delete_appointment(self, aid: str) -> Dict[str, Any]:
        ok = self.repo.appointments.remove(aid)
        return {"ok": ok} if ok else {"error": "预约记录不存在"}
