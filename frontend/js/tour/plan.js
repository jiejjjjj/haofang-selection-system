// 平面坐标以西南为原点。墙段的 at 为固定轴，start/end 沿另一轴递增。
// 同一面墙只生成一次，二维、鸟瞰和室内使用相同的门窗开口。
export function walls(layout) {
  const lines = [];
  const hall = layout.rooms.find((r) => r.name === '过道');
  if (!hall) return lines;
  const rightEntry = hall.door_dir === 'E';
  const add = (vertical, at, start, end, kind = 'wall', width = 0) => {
    const center = (start + end) / 2;
    const half = Math.min(width, end - start - 0.12) / 2;
    const part = (a, b, type) => lines.push({ vertical, at, start: a, end: b, kind: type });
    if (!width) return part(start, end, kind);
    part(start, center - half, 'wall');
    part(center - half, center + half, kind);
    part(center + half, end, 'wall');
  };
  for (const r of layout.rooms) {
    const { x, y, w, h, name } = r;
    if (r === hall) {
      add(true, rightEntry ? layout.width : 0, y, y + h, 'entry', 0.94);
      add(true, rightEntry ? 0 : layout.width, y, y + h);
      continue;
    }
    const south = r.door_dir === 'N';
    const balcony = name === '阳台';
    const open = ['客厅', '餐厅'].includes(name);
    const neighbor = layout.rooms.find((a) => Math.abs(a.x + a.w - x) < 0.001 && a.y === y);
    const sliding = neighbor && (balcony || neighbor.name === '阳台');
    const sideWindow = (x === 0 || x + w > layout.width - 0.001) && r.windows > 1;
    const span = sideWindow ? h * (balcony ? 0.87 : 0.52) : 0;
    if (!x) add(true, 0, y, y + h, 'window', span);
    else add(true, x, y, y + h, sliding ? 'slider' : 'wall', sliding ? h * 0.76 : 0);
    if (x + w > layout.width - 0.001) add(true, layout.width, y, y + h, 'window', span);
    add(false, south ? y + h : y, x, x + w, 'door', balcony ? 0 : open ? w * 0.85 : 0.88);
    const outer = south ? 0 : layout.depth;
    const count = Math.max(1, r.windows - Number(sideWindow));
    for (let i = 0; i < count; i++) {
      add(
        false,
        outer,
        x + (w * i) / count,
        x + (w * (i + 1)) / count,
        'window',
        r.windows ? (w / count) * (name === '卫生间' ? 0.45 : 0.76) : 0,
      );
    }
  }
  return lines;
}

export function roomName(layout, index) {
  const { name } = layout.rooms[index];
  const matches = layout.rooms.filter((r) => r.name === name);
  return matches.length > 1 ? name + (matches.indexOf(layout.rooms[index]) + 1) : name;
}

export function area(r) {
  return (r.w * r.h).toFixed(1) + ' ㎡';
}
