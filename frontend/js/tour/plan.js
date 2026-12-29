// 平面坐标以左下角为原点。墙段的 at 为固定轴，start/end 沿另一轴递增。
// 同一面墙只生成一次，二维、鸟瞰和室内使用相同的门窗开口。
export function walls(layout) {
  const lines = [];
  const add = (vertical, at, start, end, kind = 'wall', width = 0, panoramic = false) => {
    const center = (start + end) / 2;
    const half = Math.min(width, end - start - 0.12) / 2;
    const part = (a, b, type) =>
      lines.push({ vertical, at, start: a, end: b, kind: type, panoramic: panoramic && type === 'window' });
    if (!width) return part(start, end, 'wall');
    part(start, center - half, 'wall');
    part(center - half, center + half, kind);
    part(center + half, end, 'wall');
  };
  // 仅在两个房间实际共用的边段开门；长墙可以紧邻多个短房间。
  const rooms = layout.rooms;
  const close = (a, b) => Math.abs(a - b) < 0.00001;
  const common = ['过道', '玄关', '客厅', '餐厅'];
  rooms.forEach((r, i) => {
    const { x, y, w, h } = r;
    for (const [side, vertical, at, boundary, start, end] of [
      ['S', false, y, 0, x, x + w],
      ['N', false, y + h, layout.depth, x, x + w],
      ['W', true, x, 0, y, y + h],
      ['E', true, x + w, layout.width, y, y + h],
    ]) {
      if (close(at, boundary)) {
        const front = r.access === -1 && side === r.door_dir;
        const glazed = r.facades?.includes(side);
        const ratio = r.name === '卫生间' ? 0.38 : r.name === '阳台' ? 0.92 : 0.66;
        add(
          vertical,
          at,
          start,
          end,
          front ? 'entry' : 'window',
          front ? 0.96 : glazed ? Math.min(3.6, (end - start) * ratio) : 0,
          r.name === '阳台',
        );
      }
    }
    // 内墙只从左侧或下侧房间发起，避免重复绘制。
    rooms.forEach((other, j) => {
      if (i === j) return;
      const vertical = close(x + w, other.x);
      if (!vertical && !close(y + h, other.y)) return;
      const low = vertical ? Math.max(y, other.y) : Math.max(x, other.x);
      const high = vertical ? Math.min(y + h, other.y + other.h) : Math.min(x + w, other.x + other.w);
      if (high - low < 0.00001) return;
      const door = r.access === j || other.access === i;
      const balcony = [r.name, other.name].includes('阳台');
      const open = common.includes(r.name) && common.includes(other.name);
      const span = high - low;
      const opening = balcony ? span * 0.84 : open ? span * 0.88 : 0.9;
      add(vertical, vertical ? x + w : y + h, low, high, balcony ? 'slider' : 'door', door ? opening : 0);
    });
  });
  return lines;
}

export function roomName(layout, index) {
  const { name } = layout.rooms[index];
  const room = layout.rooms[index];
  const parent = layout.rooms[room.access];
  if (name === '卫生间' && parent?.name === '主卧') return '主卫';
  if (name === '卫生间' && layout.bathrooms > 1) return '公卫';
  if (name === '阳台') return !parent || parent.name === '客厅' ? '阳台' : '生活阳台';
  const matches = layout.rooms.filter((r) => r.name === name);
  return matches.length > 1 ? name + (matches.indexOf(layout.rooms[index]) + 1) : name;
}

export function area(r) {
  return (r.w * r.h).toFixed(1) + ' ㎡';
}
