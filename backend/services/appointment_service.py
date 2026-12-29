import re
import time
from datetime import datetime
from typing import Any, Dict, List, Optional
from backend import config as C
from backend.models.entities import Appointment
from backend.repositories.json_store import Repository
from backend.repositories.base import next_id

VISIT_TIME_FORMAT = "%Y-%m-%d %H:%M"
_VISIT_TIME_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}")


def parse_visit_time(value: str) -> datetime:
    """严格解析看房时间（YYYY-MM-DD HH:mm）；格式或日期非法时抛出 ValueError。"""
    if not _VISIT_TIME_RE.fullmatch(value or ""):
        raise ValueError("visit_time 格式应为 YYYY-MM-DD HH:mm")
    return datetime.strptime(value, VISIT_TIME_FORMAT)


class AppointmentService:
    def __init__(self, repo: Repository):
        self.repo = repo

    # ============================================================ 预约看房
    def create_appointment(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        unit_id = (payload.get("unit_id") or "").strip()
        u = self.repo.units.find(unit_id)
        if u is None:
            return {"error": "房源不存在"}
        if u.status != "在售":
            return {"error": f"该房源当前状态为「{u.status}」，仅「在售」房源可以预约看房"}
        name = (payload.get("visitor_name") or "").strip()
        phone = (payload.get("phone") or "").strip()
        visit_time = (payload.get("visit_time") or "").strip()
        if not name:
            return {"error": "请填写看房人姓名"}
        if not (len(phone) == 11 and phone.isdigit() and phone.startswith("1")):
            return {"error": "请填写 11 位有效手机号"}
        if not visit_time:
            return {"error": "请选择看房时间"}
        try:
            visit_dt = parse_visit_time(visit_time)
        except ValueError:
            return {"error": "看房时间格式应为 YYYY-MM-DD HH:mm"}
        if visit_dt <= datetime.now():
            return {"error": "看房时间必须晚于当前时间，请重新选择未来时段"}
        if self._has_active_duplicate(phone, unit_id, visit_time):
            return {"error": f"手机号 {phone} 已预约该房源 {visit_time} 的看房，请勿重复提交"}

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

    def _has_active_duplicate(self, phone: str, unit_id: str, visit_time: str) -> bool:
        """同一手机号、同一房源、同一看房时间是否已存在未取消的预约。"""
        return any(
            a.phone == phone and a.unit_id == unit_id
            and a.visit_time == visit_time and a.status != "已取消"
            for a in self.repo.appointments.load_all()
        )

    def list_appointments(
        self,
        status: Optional[str] = None,
        visit_date: Optional[str] = None,
        name: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        rows = self.repo.appointments.query(
            status=status, visit_date=visit_date, name=name)
        appts = [a.to_dict() for a in rows]
        appts.sort(key=lambda a: -a.get("create_time", 0))
        return appts

    def update_appointment(self, aid: str, status: str) -> Dict[str, Any]:
        if status not in C.APPOINTMENT_STATUSES:
            return {"error": f"非法状态：{status}"}
        a = self.repo.appointments.find(aid)
        if a is None:
            return {"error": "预约记录不存在"}
        allowed = C.APPOINTMENT_TRANSITIONS.get(a.status, ())
        if status not in allowed:
            return {"error": f"预约当前为「{a.status}」，不能变更为「{status}」"}
        a.status = status
        notify_map = {
            "已确认": "您的看房预约已确认，请按时到访售楼处，置业顾问将在门口迎接。",
            "已完成": "感谢您的到访，如需进一步咨询或安排复看，欢迎随时联系。",
            "已取消": "您的预约已取消。如需重新安排看房，可随时在系统中再次预约。",
        }
        a.notify = notify_map.get(status, a.notify)
        self.repo.appointments.upsert(a)
        return {"ok": True, "appointment": a.to_dict()}

    def notifications(self, now=None):
        """只返回看房提示信息，按服务端本地时间判断提醒窗口。"""
        now = now or datetime.now()
        messages = []
        for a in self.repo.appointments.load_all():
            try:
                seconds = (parse_visit_time(a.visit_time) - now).total_seconds()
            except ValueError:
                continue
            if seconds < -7 * 86400:
                continue
            # 删除后编号可能复用，加入创建时间区分不同预约。
            key = f"{a.id}:{a.create_time}"
            location = f"{a.project_name} {a.building_name} {a.room_no}室"
            info = {"location": location, "visit_time": a.visit_time,
                    "status": a.status, "created": a.create_time}
            messages.append(dict(info, key=f"{key}:{a.status}", reminder=False))
            if 0 < seconds <= 1800 and a.status in ("待确认", "已确认"):
                messages.append(dict(info, key=f"{key}:due", reminder=True))
        return sorted(messages, key=lambda m: (not m["reminder"], -m["created"]))

    def delete_appointment(self, aid: str) -> Dict[str, Any]:
        ok = self.repo.appointments.remove(aid)
        return {"ok": ok} if ok else {"error": "预约记录不存在"}
