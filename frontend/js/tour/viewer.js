import * as T from '../../vendor/three.module.min.js';
import { viewpoint, direction } from './position.js';
import { UI } from '../ui.js';
import { area, roomName } from './plan.js';
import { buildScene, disposeScene, finishes } from './scene.js';

const { el } = UI;
const clamp = (n, min, max) => Math.max(min, Math.min(n, max));

export function openTour(layout, unit = null, actions = {}) {
  const view = viewpoint(layout, unit);
  const renderer = new T.WebGLRenderer({ antialias: true, alpha: true });
  const canvas = renderer.domElement;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.65));
  const dialog = el('dialog', { class: 'tour', 'aria-label': '三维户型看房' });
  const stage = el('div', { class: 'tour-stage' }, canvas);
  const title = el('strong', {
    text: unit ? unit.building_name + ' ' + unit.room_no + '室 · ' + layout.name : layout.name,
  });
  const compass = el('div', { class: 'tour-compass' });
  const info = el('span');
  const hint = el('div', { class: 'tour-hint' });
  const map = el('div', { class: 'tour-map', 'aria-label': '房间导航' });
  const pointer = el('i', { class: 'tour-location' });
  const button = (text, onclick, attrs = {}) => el('button', { type: 'button', text, onclick, ...attrs });
  const home = button('返回鸟瞰', () => select(-1));
  const clock = button(
    '白天',
    () => {
      night = !night;
      clock.textContent = night ? '夜晚' : '白天';
      clock.setAttribute('aria-pressed', String(night));
      stage.classList.toggle('night', night);
      rebuild();
    },
    { title: '切换白天与夜晚', 'aria-pressed': 'false' },
  );
  const style = el(
    'select',
    { 'aria-label': '装修风格', onchange: rebuild },
    Object.keys(finishes).map((text) => el('option', { text })),
  );
  const choose = el('select', { 'aria-label': '选择房间', onchange: () => select(+choose.value) }, [
    el('option', { value: '-1', text: '整套鸟瞰' }),
    ...layout.rooms.map((r, i) => el('option', { value: i, text: roomName(layout, i) + ' · ' + area(r) })),
  ]);
  const close = button('关闭', () => dialog.close());
  const header = el('header', {}, [el('div', {}, [title, info]), close]);
  const balcony = layout.rooms.findIndex((r, i) => roomName(layout, i) === '阳台');
  const outlook = button('阳台看景', () => select(balcony));
  const controls = el('div', { class: 'tour-tools' }, [choose, home, outlook, style, clock]);
  if (actions.details)
    controls.append(
      button('查看详情', () => {
        dialog.close();
        actions.details();
      }),
    );
  if (actions.book)
    controls.append(
      button(
        '预约看房',
        () => {
          dialog.close();
          actions.book();
        },
        { class: 'tour-book' },
      ),
    );
  const zoom = el('div', { class: 'tour-zoom' }, [
    button('＋', () => scale(0.87), { 'aria-label': '放大' }),
    button('−', () => scale(1.15), { 'aria-label': '缩小' }),
    button('复位', () => select(index)),
  ]);
  stage.append(map, hint, zoom, compass);
  dialog.append(header, controls, stage);
  document.body.append(dialog);
  const { width: w, depth: d, rooms } = layout;
  map.style.aspectRatio = w + '/' + d;
  const tiles = [],
    labels = [];
  const pct = (n) => n * 100 + '%';
  rooms.forEach((r, i) => {
    const name = roomName(layout, i);
    const tile = button(name, () => select(i), { title: name + ' ' + area(r) });
    Object.assign(tile.style, {
      left: pct(r.x / w),
      bottom: pct(r.y / d),
      width: pct(r.w / w),
      height: pct(r.h / d),
    });
    map.append(tile);
    tiles.push(tile);
    const label = button(name, () => select(i), { class: 'tour-label' });
    label.append(el('small', { text: area(r) }));
    stage.append(label);
    labels.push(label);
  });
  map.append(pointer);

  const orbit = new T.OrthographicCamera(-1, 1, 1, -1, 0.1, 120);
  const eye = new T.PerspectiveCamera(78, 1, 0.035, 850);
  let index = -1,
    yaw,
    pitch,
    night = false,
    distance,
    scene,
    drag,
    frame;
  function select(i) {
    const changed = i < 0 !== index < 0;
    index = i;
    choose.value = String(i);
    home.hidden = map.hidden = i < 0;
    distance = 1;
    const r = rooms[i];
    yaw = i < 0 ? 0.26 : view.roomAngles[i];
    outlook.hidden = balcony < 0 || i === balcony;
    pitch = i < 0 ? 1.08 : i === balcony ? -0.105 - Math.min(0.56, view.elevation / 140) : -0.13;
    const context = unit
      ? unit.floor + '层 · ' + unit.orientation + '向 · ' + view.name + '示意'
      : '6 层示例 · ' + view.name + '示意';
    info.textContent =
      context +
      '  |  ' +
      (i < 0
        ? '整套鸟瞰 · 套内 ' + layout.inner_area + ' ㎡'
        : roomName(layout, i) + ' · ' + area(r) + ' · 360° 环视');
    hint.textContent = i < 0 ? '拖动旋转 · 滚轮缩放 · 点击房间进入全景' : '拖动环视 · 点击小地图切换房间';
    tiles.forEach((t, j) => t.classList.toggle('current', j === i));
    if (r) {
      pointer.style.left = pct((r.x + r.w / 2) / w);
      pointer.style.bottom = pct((r.y + r.h / 2) / d);
    }
    if (changed || !scene) rebuild();
    else draw();
  }
  // 房间切换只移动相机，切换视图或材质时才重建场景。
  function rebuild() {
    disposeScene(scene);
    scene = buildScene(layout, style.value, night, index >= 0, view);
    draw();
  }
  function scale(ratio) {
    distance = clamp(distance * ratio, index < 0 ? 0.55 : 0.52, index < 0 ? 1.8 : 1.3);
    draw();
  }
  function draw() {
    if (frame) return;
    frame = requestAnimationFrame(() => {
      frame = null;
      const W = stage.clientWidth,
        H = stage.clientHeight;
      if (!W || !H) return;
      const aspect = W / H;
      compass.textContent =
        index < 0 ? '主朝向 ' + view.orientation : '视线朝' + direction(yaw + view.rotation);
      if (index >= 0) {
        const r = rooms[index];
        eye.position.set(r.x + r.w / 2 - w / 2, 1.53, d / 2 - r.y - r.h / 2);
        eye.rotation.set(pitch, -yaw, 0, 'YXZ');
        eye.aspect = aspect;
        eye.fov = 78 * distance;
        eye.updateProjectionMatrix();
        pointer.style.transform = 'translate(-50%,50%) rotate(' + yaw + 'rad)';
      } else {
        const c = Math.abs(Math.cos(yaw)),
          s = Math.abs(Math.sin(yaw));
        const size =
          (Math.max(
            (w * c + d * s + 1.1) / aspect,
            (d * c + w * s) * Math.sin(pitch) + 1.25 * Math.cos(pitch) + 1.65,
          ) *
            distance) /
          2;
        Object.assign(orbit, { left: -size * aspect, right: size * aspect, top: size, bottom: -size });
        orbit.position.set(
          32 * Math.sin(yaw) * Math.cos(pitch),
          32 * Math.sin(pitch),
          32 * Math.cos(yaw) * Math.cos(pitch),
        );
        orbit.lookAt(0, 0.12, 0);
        orbit.updateProjectionMatrix();
        orbit.updateMatrixWorld();
      }
      labels.forEach((label, i) => {
        label.hidden = index >= 0;
        if (index >= 0) return;
        const r = rooms[i];
        const p = new T.Vector3(r.x + r.w / 2 - w / 2, 0.38, d / 2 - r.y - r.h / 2).project(orbit);
        label.style.left = pct((1 + p.x) / 2);
        label.style.top = pct((1 - p.y) / 2);
      });
      renderer.render(scene, index >= 0 ? eye : orbit);
    });
  }
  function resize() {
    renderer.setSize(stage.clientWidth, stage.clientHeight, false);
    draw();
  }
  canvas.onpointerdown = (e) => {
    canvas.setPointerCapture(e.pointerId);
    drag = { id: e.pointerId, x: e.clientX, y: e.clientY, yaw, pitch };
  };
  canvas.onpointermove = (e) => {
    if (!drag || e.pointerId !== drag.id) return;
    yaw = drag.yaw - (e.clientX - drag.x) * 0.008;
    const dy = (e.clientY - drag.y) * 0.006;
    pitch = index < 0 ? clamp(drag.pitch + dy, 0.58, 1.56) : clamp(drag.pitch + dy, -1.5, 1.5);
    draw();
  };
  canvas.onlostpointercapture = () => {
    drag = null;
  };
  canvas.onpointerup = (e) => {
    if (index >= 0 || !drag || Math.hypot(e.clientX - drag.x, e.clientY - drag.y) > 5) return;
    const bounds = canvas.getBoundingClientRect();
    const ray = new T.Raycaster();
    ray.setFromCamera(
      { x: (e.offsetX / bounds.width) * 2 - 1, y: 1 - (e.offsetY / bounds.height) * 2 },
      orbit,
    );
    const hit = ray.ray.intersectPlane(new T.Plane(new T.Vector3(0, 1, 0), 0), new T.Vector3());
    if (!hit) return;
    const x = hit.x + w / 2,
      y = d / 2 - hit.z;
    const i = rooms.findIndex((r) => x >= r.x && x <= r.x + r.w && y >= r.y && y <= r.y + r.h);
    if (i >= 0) select(i);
  };
  canvas.onwheel = (e) => {
    e.preventDefault();
    scale(e.deltaY > 0 ? 1.09 : 0.92);
  };
  dialog.onkeydown = (e) => {
    e.stopPropagation();
    if (e.target.tagName === 'SELECT') return;
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
      yaw += e.key === 'ArrowLeft' ? -0.15 : 0.15;
      draw();
    }
  };
  const observer = new ResizeObserver(resize);
  dialog.onclose = () => {
    observer.disconnect();
    cancelAnimationFrame(frame);
    disposeScene(scene);
    renderer.dispose();
    renderer.forceContextLoss();
    dialog.remove();
  };
  try {
    dialog.showModal();
    select(-1);
    resize();
    observer.observe(stage);
  } catch (error) {
    dialog.close();
    throw error;
  }
}
