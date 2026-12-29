import * as T from '../../vendor/three.module.min.js';
import { walls } from './plan.js';

export const finishes = {
  浅木自然: ['#f6f1e5', '#ddbc8e', '#af8054', '#e4e3d9', '#5d8274'],
  现代灰岩: ['#e1e5e9', '#abb1b5', '#3b4956', '#dee3e8', '#596e81'],
  胡桃暖棕: ['#f3e0cc', '#996347', '#53382e', '#c7b19c', '#995d48'],
};

function texture(width, height, paint) {
  const c = document.createElement('canvas');
  c.width = width;
  c.height = height;
  paint(c.getContext('2d'));
  const map = new T.CanvasTexture(c);
  map.colorSpace = T.SRGBColorSpace;
  return map;
}

// 两米见方的饰面，按实际铺设长度重复，避免不同户型的纹理被拉伸。
function flooring(tile, color) {
  const map = texture(512, 512, (c) => {
    c.fillStyle = color;
    c.fillRect(0, 0, 512, 512);
    const step = tile ? 128 : 32;
    for (let y = 0; y < 512; y += step) {
      const width = tile ? 128 : 320;
      for (let x = tile ? 0 : -((y / step) % 3) * 104; x < 512; x += width) {
        c.fillStyle = 'rgba(255,255,255,' + (0.03 + ((x + y + 512) % 7) * 0.018) + ')';
        c.fillRect(x, y, width, step);
        c.strokeStyle = 'rgba(67,49,32,.24)';
        c.lineWidth = 2;
        c.strokeRect(x, y, width, step);
      }
    }
    for (let i = 0; i < 4500; i++) {
      c.fillStyle = i % 2 ? '#fff1' : '#3827130c';
      c.fillRect((i * 173.37) % 512, (i * i * 7.31) % 512, tile ? 2 : 34, 1);
    }
  });
  map.wrapS = map.wrapT = T.RepeatWrapping;
  map.anisotropy = 4;
  return map;
}

// 合成窗外远景，仅作日夜氛围示意。
function skyline(night) {
  const map = texture(2048, 512, (c) => {
    const sky = c.createLinearGradient(0, 0, 0, 360);
    sky.addColorStop(0, night ? '#101d3d' : '#6fb6e6');
    sky.addColorStop(1, night ? '#58648c' : '#fffbdf');
    c.fillStyle = sky;
    c.fillRect(0, 0, 2048, 512);
    for (let i = 0; i < 105; i++) {
      c.fillStyle = night ? '#fffbdc' : '#ffffff38';
      c.fillRect((i * 179) % 2048, (i * i * 7) % 215, night ? 2 : 50, 2);
    }
    for (let k = 0; k < 3; k++) {
      c.fillStyle = (night ? ['#414965', '#303650', '#1e273f'] : ['#99bac9', '#719caa', '#56897f'])[k];
      for (let x = 0; x < 2048; x++) {
        const y =
          234 + 15 * k + 6 * Math.sin(x * 0.012 + k) + 4 * Math.cos(x * 0.024) + 2 * Math.sin(x * 0.063);
        c.fillRect(x, y, 1, 512 - y);
      }
    }
    for (let i = 0; i < 55; i++) {
      const x = i * 39,
        y = 258 + ((i * 71) % 50);
      c.fillStyle = night ? '#232b46' : '#d3dee0';
      c.fillRect(x, y, 32, 512 - y);
      for (let j = 0; j < 55; j++) {
        c.fillStyle = night ? ((i + j) % 3 ? '#494a63' : '#ffcd80') : '#84a9b5';
        c.fillRect(x + 4 + (j % 4) * 7, y + 7 + Math.floor(j / 4) * 10, 4, 5);
      }
    }
  });
  const sky = new T.Mesh(
    new T.CylinderGeometry(38, 38, 74, 96, 1, true),
    new T.MeshBasicMaterial({ map, side: T.BackSide }),
  );
  // 让远景地平线与所有固定观察点等高。
  sky.position.y = 1.53;
  return sky;
}

export function buildScene(layout, style, night, inside) {
  const scene = new T.Scene();
  const [plaster, wood, trim, tile, accent] = finishes[style];
  const H = inside ? 2.85 : 1.05;
  const boxGeometry = new T.BoxGeometry();
  const batches = new Map();
  const material = (color) => new T.MeshLambertMaterial({ color });
  const wall = material(plaster),
    edge = material(trim),
    frame = material('#354b50');
  const glass = new T.MeshBasicMaterial({
    color: night ? '#6f8fda' : '#98ddfc',
    transparent: true,
    opacity: 0.18,
    depthWrite: false,
  });
  const light = new T.MeshBasicMaterial({ color: night ? '#ffdfa1' : '#fffbed' });
  const inset = material(accent);
  const stone = flooring(true, tile),
    parquet = flooring(style === '现代灰岩', wood);
  // 将相同材质的墙段、窗框和踢脚线合并为实例，避免逐个物体重绘。
  function box(x, y, z, w, h, d, mat) {
    if (w <= 0 || h <= 0 || d <= 0) return;
    if (!batches.has(mat)) batches.set(mat, []);
    batches.get(mat).push(new T.Matrix4().makeScale(w, h, d).setPosition(x, y, z));
  }
  const X = (x) => x - layout.width / 2;
  const Z = (y) => layout.depth / 2 - y;
  for (const r of layout.rooms) {
    const x = X(r.x + r.w / 2),
      z = Z(r.y + r.h / 2);
    const wet = ['厨房', '阳台', '卫生间'].includes(r.name);
    const map = (wet ? stone : parquet).clone();
    map.repeat.set(r.w / 2, r.h / 2);
    const floor = new T.Mesh(new T.PlaneGeometry(r.w, r.h), new T.MeshLambertMaterial({ map }));
    floor.rotation.x = -Math.PI / 2;
    floor.position.set(x, 0, z);
    scene.add(floor);
    if (inside) {
      box(x, H + 0.04, z, r.w, 0.08, r.h, wall);
      // 线型吸顶灯和顶角收边，过道按长度均布。
      const fixtures = r.name === '过道' ? Math.ceil(r.w / 3) : 1;
      for (let i = 0; i < fixtures; i++) {
        const px = x - r.w / 2 + ((i + 0.5) * r.w) / fixtures;
        box(px, H - 0.03, z, Math.min(1.34, r.w * 0.45), 0.06, 0.38, edge);
        box(px, H - 0.065, z, Math.min(1.3, r.w * 0.4), 0.02, 0.34, light);
      }
      if (night) {
        const lamp = new T.PointLight(0xffd6a2, 5, 5, 1.6);
        lamp.position.set(x, H - 0.2, z);
        scene.add(lamp);
      }
    }
  }
  box(0, -0.105, 0, layout.width + 0.18, 0.2, layout.depth + 0.18, edge);
  for (const { vertical, at, start, end, kind } of walls(layout)) {
    const length = end - start;
    const bar = (a, b, low, high, thick, mat) => {
      const mid = start + (a + b) / 2;
      box(
        X(vertical ? at : mid),
        (low + high) / 2,
        Z(vertical ? mid : at),
        vertical ? thick : b - a,
        high - low,
        vertical ? b - a : thick,
        mat,
      );
    };
    const full = (lo, hi, t, m) => bar(0, length, lo, hi, t, m);
    if (kind === 'wall') {
      full(0, H, 0.12, wall);
      full(0, 0.105, 0.145, edge);
      if (inside) {
        full(H - 0.09, H, 0.19, wall);
        full(H - 0.105, H - 0.09, 0.165, night ? light : edge);
      } else full(H, H + 0.02, 0.126, inset);
      continue;
    }
    const window = kind === 'window';
    const glazed = window || kind === 'slider';
    const bottom = window ? (inside ? 0.77 : 0.36) : 0;
    const top = inside ? (glazed ? 2.42 : 2.18) : H;
    if (window) {
      full(0, bottom, 0.12, wall);
      full(bottom - 0.04, bottom + 0.01, 0.21, edge);
    }
    if (inside) full(top, H, 0.12, wall);
    const casing = glazed ? frame : edge;
    for (const a of [0, length - 0.055]) bar(a, a + 0.055, bottom, top, 0.15, casing);
    if (inside || glazed) full(top - 0.06, top, 0.15, casing);
    if (glazed) {
      full(bottom, bottom + 0.05, 0.12, frame);
      bar(length / 2 - 0.02, length / 2 + 0.02, bottom, top, 0.065, frame);
      full(bottom, top, 0.012, glass);
    }
    if (kind === 'entry') {
      full(0, top, 0.075, edge);
      bar(0.16, 0.21, 0.72, Math.min(1.24, top), 0.13, frame);
    }
  }
  for (const [mat, matrices] of batches) {
    const mesh = new T.InstancedMesh(boxGeometry, mat, matrices.length);
    matrices.forEach((m, i) => mesh.setMatrixAt(i, m));
    scene.add(mesh);
  }
  scene.add(
    new T.HemisphereLight(night ? 0xffebd8 : 0xfffaff, night ? 0x877895 : 0xe4ded0, night ? 1.05 : 2.15),
  );
  const sun = new T.DirectionalLight(night ? 0xffcf8e : 0xfff4e0, night ? 0.72 : 1.3);
  sun.position.set(5, 9, 6);
  scene.add(sun);
  if (inside) {
    scene.background = new T.Color(night ? '#101d3d' : '#6fb6e6');
    scene.add(skyline(night));
  }
  return scene;
}

export function disposeScene(scene) {
  const resources = new Set();
  scene?.traverse((o) => {
    if (o.isInstancedMesh) o.dispose();
    if (o.isMesh) {
      resources.add(o.geometry);
      resources.add(o.material);
      if (o.material.map) resources.add(o.material.map);
    }
  });
  resources.forEach((r) => r.dispose());
}
