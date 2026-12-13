/* =====================================================================
   通用 UI 工具：DOM 构建、格式化、提示、弹层、户型图绘制。
   ===================================================================== */
export const UI = (() => {

  /* ---------------------------------------------------------- DOM */
  const $ = (sel, root) => (root || document).querySelector(sel);
  const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));

  /** 创建元素：el('div', {class:'x'}, [子元素或字符串]) */
  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach((k) => {
        const v = attrs[k];
        if (v === null || v === undefined || v === false) return;
        if (k === 'class') node.className = v;
        else if (k === 'html') node.innerHTML = v;
        else if (k === 'text') node.textContent = v;
        else if (k === 'style') node.setAttribute('style', v);
        else if (k.startsWith('on') && typeof v === 'function') node.addEventListener(k.slice(2).toLowerCase(), v);
        else node.setAttribute(k, v);
      });
    }
    appendAll(node, children);
    return node;
  }

  function appendAll(node, children) {
    if (children === null || children === undefined || children === false) return;
    if (Array.isArray(children)) { children.forEach((c) => appendAll(node, c)); return; }
    if (children instanceof Node) { node.appendChild(children); return; }
    node.appendChild(document.createTextNode(String(children)));
  }

  /** 安全转义（用于需要拼 HTML 的场景） */
  function esc(s) {
    return String(s === null || s === undefined ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  /* ---------------------------------------------------------- 格式化 */
  const money = (wan) => `${Number(wan).toFixed(1)} 万`;
  const moneyInt = (wan) => `${Math.round(Number(wan))} 万`;

  function priceYuan(yuan) { return (Number(yuan) / 10000).toFixed(1) + ' 万元'; }
  function num(v, digits) {
    const d = digits === undefined ? 1 : digits;
    return Number(v || 0).toFixed(d);
  }
  function pct(v, digits) {
    const d = digits === undefined ? 1 : digits;
    return (Number(v || 0) * 100).toFixed(d) + '%';
  }

  /** 评分颜色：分数越高越"红"（延续国内习惯，高分用暖色突出） */
  function scoreColor(s) {
    if (s >= 90) return '#c62828';
    if (s >= 80) return '#ef6c00';
    if (s >= 70) return '#f9a825';
    if (s >= 60) return '#2e7d32';
    return '#546e7a';
  }

  /* ---------------------------------------------------------- 提示 */
  let toastTimer = null;
  function toast(msg, isErr) {
    const t = $('#toast');
    t.textContent = msg;
    t.className = 'toast show' + (isErr ? ' err' : '');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { t.className = 'toast'; }, 2600);
  }

  /* ---------------------------------------------------------- 弹层 */
  function modal(title, contentNode) {
    $('#modalTitle').textContent = title;
    const body = $('#modalBody');
    body.innerHTML = '';
    if (typeof contentNode === 'string') body.innerHTML = contentNode;
    else if (contentNode instanceof Node) body.appendChild(contentNode);
    $('#modalMask').classList.add('show');
  }
  function closeModal() { $('#modalMask').classList.remove('show'); }

  /* ---------------------------------------------------------- 加载态 */
  function loading(text) {
    return el('div', { class: 'loading' }, [el('span', { class: 'spinner' }), text || '加载中…']);
  }
  function empty(text) { return el('div', { class: 'empty-tip', text: text || '暂无数据' }); }

  /* ---------------------------------------------------------- 条形图 */
  /**
   * 渲染横向条形图
   * @param {Array} rows  [{label, value, color?, suffix?}]
   */
  function barChart(rows, opts) {
    const o = opts || {};
    const max = o.max || Math.max(...rows.map((r) => r.value), 1);
    const wrap = el('div', { class: 'chart-bars' });
    rows.forEach((r) => {
      const w = Math.max((r.value / max) * 100, 1.5);
      const color = r.color || '#0f6b5c';
      wrap.appendChild(el('div', { class: 'bar-row' }, [
        el('div', { class: 'bar-label', text: r.label, title: r.label }),
        el('div', { class: 'bar-track' }, [
          el('div', { class: 'bar-fill', style: `width:${w}%;background:${color}` }),
        ]),
        el('div', { class: 'bar-value', text: (r.text !== undefined ? r.text : r.value) + (o.suffix || '') }),
      ]));
    });
    return wrap;
  }

  /* ---------------------------------------------------------- 环形图 */
  function donut(canvas, items) {
    const ctx = canvas.getContext('2d');
    const dpr = window.devicePixelRatio || 1;
    const size = 220;
    canvas.width = size * dpr;
    canvas.height = size * dpr;
    canvas.style.width = size + 'px';
    canvas.style.height = size + 'px';
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, size, size);

    const total = items.reduce((s, i) => s + i.value, 0);
    const cx = size / 2, cy = size / 2, R = 88, r = 56;
    if (total <= 0) {
      ctx.fillStyle = '#dfe6e4';
      ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = '#fff';
      ctx.beginPath(); ctx.arc(cx, cy, r, 0, Math.PI * 2); ctx.fill();
      return;
    }
    let start = -Math.PI / 2;
    items.forEach((it) => {
      const ang = (it.value / total) * Math.PI * 2;
      ctx.beginPath();
      ctx.arc(cx, cy, R, start, start + ang);
      ctx.arc(cx, cy, r, start + ang, start, true);
      ctx.closePath();
      ctx.fillStyle = it.color;
      ctx.fill();
      start += ang;
    });
    ctx.fillStyle = '#1c2a28';
    ctx.textAlign = 'center';
    ctx.font = '700 22px "Microsoft YaHei", sans-serif';
    ctx.fillText(String(total), cx, cy + 2);
    ctx.fillStyle = '#8a9c98';
    ctx.font = '11px "Microsoft YaHei", sans-serif';
    ctx.fillText('户型总数', cx, cy + 19);
  }

  /* ---------------------------------------------------------- 户型图绘制 */
  /**
   * 依据房间坐标绘制 2D 户型图（SVG）。
   * 坐标约定：左下角为原点，y 轴向上（与后端评估引擎一致）。
   *
   * @param {Object} layout 含 rooms/width/depth
   * @param {Object} opts   {highlight: 房间名数组}
   */
  function floorPlan(layout, opts) {
    const o = opts || {};
    const pad = 34;
    const maxW = o.maxWidth || 620;
    const scale = Math.min(maxW / layout.width, 420 / layout.depth);
    const W = layout.width * scale + pad * 2;
    const H = layout.depth * scale + pad * 2;

    const PALETTE = {
      '客厅': '#bbdefb', '餐厅': '#c8e6c9', '主卧': '#ffe0b2', '次卧': '#ffecb3',
      '书房': '#d1c4e9', '厨房': '#b2dfdb', '卫生间': '#b3e5fc',
      '阳台': '#dcedc8', '玄关': '#f0f4c3', '过道': '#eceff1',
    };

    const svg = [];
    svg.push(`<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" xmlns="http://www.w3.org/2000/svg" style="max-width:100%;height:auto">`);
    // 底衬
    svg.push(`<rect x="0" y="0" width="${W}" height="${H}" fill="#ffffff"/>`);
    // 户型整体轮廓
    svg.push(`<rect x="${pad}" y="${pad}" width="${layout.width * scale}" height="${layout.depth * scale}" fill="#fbfdfc" stroke="#0f6b5c" stroke-width="2.4"/>`);

    layout.rooms.forEach((r) => {
      // 坐标转换：y 轴翻转
      const x = pad + r.x * scale;
      const y = pad + (layout.depth - r.y - r.h) * scale;
      const w = r.w * scale;
      const h = r.h * scale;
      const color = PALETTE[r.name] || '#eeeeee';
      const isHi = o.highlight && o.highlight.indexOf(r.name) >= 0;
      svg.push(`<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${color}" stroke="#5c706c" stroke-width="1.1"${isHi ? ' stroke-width="2.2" stroke="#c62828"' : ''}/>`);
      // 外窗标记：贴在对应的边上
      const winLen = Math.min(w, h) * 0.5;
      for (let i = 0; i < r.windows; i++) {
        if (r.y <= 0.01) { // 南侧
          const wx = x + w * (0.5 + (i * 0.28) - 0.14) - winLen / 4;
          svg.push(`<line x1="${wx}" y1="${y + h}" x2="${wx + winLen / 2}" y2="${y + h}" stroke="#1565c0" stroke-width="3.4"/>`);
        }
        if (Math.abs((r.y + r.h) - layout.depth) <= 0.6) { // 北侧
          const wx = x + w * (0.5 + (i * 0.28) - 0.14) - winLen / 4;
          svg.push(`<line x1="${wx}" y1="${y}" x2="${wx + winLen / 2}" y2="${y}" stroke="#1565c0" stroke-width="3.4"/>`);
        }
        if (r.x <= 0.01) { // 西侧
          const wy = y + h * 0.5;
          svg.push(`<line x1="${x}" y1="${wy}" x2="${x}" y2="${wy + winLen / 2}" stroke="#1565c0" stroke-width="3.4"/>`);
        }
        if (Math.abs((r.x + r.w) - layout.width) <= 0.6) { // 东侧
          const wy = y + h * 0.5;
          svg.push(`<line x1="${x + w}" y1="${wy}" x2="${x + w}" y2="${wy + winLen / 2}" stroke="#1565c0" stroke-width="3.4"/>`);
        }
      }
      // 名称与面积
      const fs = Math.max(Math.min(w, h) * 0.17, 9.5);
      svg.push(`<text x="${x + w / 2}" y="${y + h / 2 - 1}" font-size="${fs}" fill="#1c2a28" text-anchor="middle" font-family="Microsoft YaHei, sans-serif" font-weight="600">${esc(r.name)}</text>`);
      svg.push(`<text x="${x + w / 2}" y="${y + h / 2 + fs + 1}" font-size="${fs * 0.82}" fill="#5c706c" text-anchor="middle" font-family="Microsoft YaHei, sans-serif">${(r.w * r.h).toFixed(1)}㎡</text>`);
    });

    // 朝向罗盘
    const cx = pad + layout.width * scale + 15;
    const cy = pad + 16;
    svg.push(`<g><line x1="${cx - 11}" y1="${cy}" x2="${cx + 11}" y2="${cy}" stroke="#90a4ae" stroke-width="1.4"/>`);
    svg.push(`<line x1="${cx}" y1="${cy - 11}" x2="${cx}" y2="${cy + 11}" stroke="#90a4ae" stroke-width="1.4"/>`);
    svg.push(`<text x="${cx}" y="${cy - 15}" font-size="10" fill="#c62828" text-anchor="middle" font-family="Microsoft YaHei,sans-serif" font-weight="700">北</text>`);
    svg.push(`<text x="${cx}" y="${cy + 24}" font-size="10" fill="#2e7d32" text-anchor="middle" font-family="Microsoft YaHei,sans-serif" font-weight="700">南</text>`);
    svg.push(`<text x="${cx - 17}" y="${cy + 4}" font-size="10" fill="#5c706c" text-anchor="middle" font-family="Microsoft YaHei,sans-serif">西</text>`);
    svg.push(`<text x="${cx + 17}" y="${cy + 4}" font-size="10" fill="#5c706c" text-anchor="middle" font-family="Microsoft YaHei,sans-serif">东</text>`);
    // 面宽/进深标注
    svg.push(`<text x="${pad + layout.width * scale / 2}" y="${H - 6}" font-size="10.5" fill="#5c706c" text-anchor="middle" font-family="Microsoft YaHei,sans-serif">面宽 ${layout.width} m</text>`);
    svg.push(`<text x="13" y="${pad + layout.depth * scale / 2}" font-size="10.5" fill="#5c706c" text-anchor="middle" font-family="Microsoft YaHei,sans-serif" transform="rotate(-90 13 ${pad + layout.depth * scale / 2})">进深 ${layout.depth} m</text>`);

    svg.push('</svg>');

    const wrap = el('div', { class: 'floorplan-wrap' });
    const holder = el('div', { html: svg.join('') });
    wrap.appendChild(holder);
    const legend = el('div', { class: 'floorplan-legend' });
    Object.keys(PALETTE).forEach((k) => {
      if (!layout.rooms.some((r) => r.name === k)) return;
      legend.appendChild(el('span', { class: 'lg' }, [
        el('i', { style: `background:${PALETTE[k]}` }), k,
      ]));
    });
    legend.appendChild(el('span', { class: 'lg' }, [
      el('i', { style: 'background:#1565c0' }), '外窗',
    ]));
    wrap.appendChild(legend);
    wrap.appendChild(el('div', {
      class: 'floorplan-note',
      text: '说明：矩形为各功能空间，蓝色短线表示外窗所在墙面；上方为北、下方为南，符合建筑制图习惯。',
    }));
    return wrap;
  }

  /* ---------------------------------------------------------- 评分条 */
  function scoreBar(score, color) {
    const c = color || scoreColor(score);
    return el('div', { class: 'ev-bar' }, [
      el('i', { style: `width:${Math.max(Math.min(score, 100), 0)}%;background:${c}` }),
    ]);
  }

  function scorePill(score, grade, color) {
    const c = color || scoreColor(score);
    return el('span', { class: 'score-pill', style: `background:${c}` }, `${score} 分 · ${grade}`);
  }

  return {
    $, $$, el, esc, appendAll,
    money, moneyInt, priceYuan, num, pct, scoreColor,
    toast, modal, closeModal, loading, empty,
    barChart, donut, floorPlan, scoreBar, scorePill,
  };
})();
