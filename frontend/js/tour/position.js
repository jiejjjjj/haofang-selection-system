const headings = ['北', '东北', '东', '东南', '南', '西南', '西', '西北'];
const profiles = {
  P001: ['星湖湾 · 湖景', 'lake'],
  P002: ['鼎湖悦府 · 山林', 'park'],
  P003: ['高要幸福里 · 街区', 'town'],
  P004: ['四会江畔名邸 · 滨江', 'river'],
};
export function direction(angle) {
  return headings[((Math.round((angle * 4) / Math.PI) % 8) + 8) % 8];
}

// 图纸保持阅读方向。将客厅至景观阳台的方向对齐房源主朝向，反向旋转外景与光照。
export function viewpoint(layout, unit) {
  const [name, kind] = profiles[layout.project_id] || ['城市示意', 'town'];
  const orientation = unit?.orientation || layout.orientation;
  const angle = (Math.PI / 4) * Math.max(0, headings.indexOf(orientation));
  const { rooms } = layout;
  const living = rooms.findIndex((r) => r.name === '客厅');
  const balcony = rooms.find((r) => r.name === '阳台' && r.access === living);
  const axes = { N: 0, E: Math.PI / 2, S: Math.PI, W: -Math.PI / 2 };
  const outward = balcony ? axes[balcony.door_dir] + Math.PI : Math.PI;
  const roomAngles = rooms.map((r, i) => {
    if (i === living || r === balcony) return outward;
    if (r.facades) return axes[r.facades[0]] + 0.22;
    if (r.name === '过道') return r.w > r.h ? Math.PI / 2 : 0;
    return axes[r.door_dir] || 0;
  });
  const floor = unit?.floor ?? 6;
  const building = Number(unit?.building_id?.split('-B')[1] ?? 1);
  const slot = Number(unit?.room_no?.slice(-2) ?? 2);
  return {
    name,
    kind,
    orientation,
    rotation: angle - outward,
    roomAngles,
    elevation: (floor - 1) * 3,
    offsetX: (building - 2) * 46 + (slot - 2.5) * 10,
    offsetZ: (building - 2) * 11,
  };
}
