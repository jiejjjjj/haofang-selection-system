import * as T from '../../vendor/three.module.min.js';

// 共享一片有固定世界坐标的示意街区。相机在房间内不动，按栋、户位与层高平移场地。
export function addLandscape(scene, view, night) {
  const site = new T.Group();
  const north = new T.Group();
  north.rotation.y = view.rotation;
  site.position.set(-view.offsetX, -view.elevation, -view.offsetZ);
  north.add(site);
  scene.add(north);
  const { kind } = view;
  const lake = kind === 'lake',
    river = kind === 'river',
    park = kind === 'park';
  scene.background = new T.Color(night ? '#172646' : '#a9d8f4');
  scene.fog = new T.Fog(night ? '#293450' : '#d1e6ed', 60, 540);
  const cube = new T.BoxGeometry(),
    crown = new T.IcosahedronGeometry(1, 1);
  const batches = new Map();
  const color = new T.Color();
  const put = (x, y, z, w, h, d, paint, geometry = cube, lit = false) => {
    const key = (geometry === cube ? 'block' : 'tree') + (lit ? 'lit' : '');
    if (!batches.has(key)) batches.set(key, { geometry, lit, items: [] });
    batches.get(key).items.push([new T.Matrix4().makeScale(w, h, d).setPosition(x, y, z), paint]);
  };
  let seed = { lake: 141, park: 502, town: 817, river: 104 }[kind];
  const random = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
  const ground = park ? '#87af70' : '#9cba8c';
  put(0, -0.36, 0, 1200, 0.5, 1200, ground);
  for (let i = 0; i < 52; i++) {
    const a = i * 0.36,
      h = (park ? 130 : 70) * (0.4 + random());
    put(330 * Math.cos(a), -14, 330 * Math.sin(a), 70, h, 64, i % 2 ? '#628f83' : '#709e97', crown);
  }
  if (lake || river) {
    const span = river ? 108 : 220;
    put(0, -0.03, 65 + span / 2, 940, 0.1, span, lake ? '#52b7c0' : '#4f98b4');
    for (let i = 0; i < 240; i++) {
      put(random() * 560 - 280, 0.04, 65 + span * random(), 2 + random() * 13, 0.012, 0.25, '#99d6d5');
    }
    if (river) {
      put(95, 8, 119, 11, 1.4, 140, '#e2dfcd');
      for (let z = 65; z < 180; z += 22) put(95, 4, z, 6, 8, 2, '#bbb8b5');
    } else {
      put(-75, 0.1, 144, 48, 5, 19, '#568d67', crown);
    }
  }
  const road = (z, width) => {
    put(0, 0.015, z, 840, 0.09, width, '#838f93');
    for (let x = -290; x < 300; x += 10) put(x, 0.08, z, 5, 0.02, 0.22, '#f6e8c5');
    for (let i = 0; i < 18; i++) {
      const x = random() * 400 - 200;
      put(x, 0.72, z + (i % 2 ? 1 : -1) * 2, 4, 1.3, 1.85, ['#dfe8e6', '#b56d56', '#44536b'][i % 3]);
    }
  };
  road(-39, 12);
  road(42, kind === 'town' ? 17 : 9);
  for (let i = 0; i < (park ? 580 : 236); i++) {
    const x = random() * 420 - 210,
      z = random() * 160 - 98;
    if (Math.abs(z) < 19 || Math.abs(z + 39) < 7 || Math.abs(z - 42) < 10) continue;
    const h = 3.6 + random() * 6;
    put(x, h * 0.36, z, 0.43, h * 0.72, 0.43, '#755845');
    put(x, h * 0.78, z, 2.7, h * 0.43, 2.6, ['#417858', '#679255', '#799f58'][i % 3], crown);
  }
  // 步道、绿篱和庭院灯在低楼层也能提供距离参照。留出楼栋所在区域。
  for (const side of [-1, 1]) {
    const z = side * 25;
    put(0, -0.03, z, 480, 0.15, 3.4, '#e2d8c0');
    put(0, -0.03, z + side * 1.8, 480, 0.2, 0.26, '#b9baac');
    for (let x = -210; x < 210; x += 14) {
      put(x, 0.27, z - side * 2.5, 10, 0.75, 1.1, '#588147');
      put(x, 1.5, z + side * 2.2, 0.12, 3, 0.12, '#464b51');
      put(x, 3, z + side * 2.2, 0.44, 0.48, 0.44, night ? '#ffe7ac' : '#e2ebe9', cube, night);
      put(x, 0.48, z + side * 1.3, 2.25, 0.14, 0.55, '#ab744c');
      for (const dx of [-0.85, 0.85]) put(x + dx, 0.25, z + side * 1.3, 0.12, 0.5, 0.42, '#444d50');
      for (let j = 0; j < 4; j++) {
        put(x + j * 1.6, 0.18, z + side * 4.4, 1.4, 0.65, 0.95, j % 2 ? '#74963f' : '#508f50', crown);
      }
    }
  }
  if (park) {
    for (let i = 0; i < 360; i++) {
      put(
        ((i * 31) % 370) - 185,
        1,
        65 + ((i * 17) % 76),
        6,
        3 + random() * 7,
        5,
        i % 2 ? '#659653' : '#517f43',
        crown,
      );
    }
  }
  const facade = ['#d6c7ac', '#cbdae0', '#eee4d1', '#cec9bf'];
  function tower(x, z, levels) {
    const h = levels * 3;
    put(x, h / 2, z, 18, h, 15, facade[Math.floor(random() * 4)]);
    put(x, h + 0.35, z, 18.4, 0.7, 15.4, '#839099');
    put(x, h + 1.5, z, 6, 3, 5, '#b7bfc3');
    const face = z > 0 ? -1 : 1;
    for (let level = 0; level < levels; level++) {
      for (let j = -2; j <= 2; j++) {
        const on = random() < 0.36 && night;
        put(
          x + j * 3.35,
          1.6 + level * 3,
          z + face * 7.52,
          2.15,
          1.68,
          0.14,
          on ? '#ffdd94' : night ? '#243251' : '#7997aa',
          cube,
          on,
        );
      }
    }
  }
  for (let i = -7; i <= 7; i++) {
    tower(i * 33, -75 - random() * 70, 4 + Math.floor(random() * 17));
    tower(
      i * 36,
      (river ? 195 : lake ? 300 : park ? 147 : 68) + random() * 38,
      4 + Math.floor(random() * (park ? 5 : 16)),
    );
  }
  for (const { geometry, lit, items } of batches.values()) {
    const material = lit
      ? new T.MeshBasicMaterial()
      : new T.MeshLambertMaterial({ color: night ? '#636d94' : '#ffffff' });
    const group = new T.InstancedMesh(geometry, material, items.length);
    items.forEach(([matrix, tint], i) => {
      group.setMatrixAt(i, matrix);
      group.setColorAt(i, color.set(tint));
    });
    site.add(group);
  }
}
