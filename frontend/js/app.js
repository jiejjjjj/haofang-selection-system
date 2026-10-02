/* =====================================================================
   主应用：视图路由、各页面渲染与交互逻辑。
   依赖 api.js（数据接口）与 ui.js（通用工具）。
   ===================================================================== */
(() => {
  const { $, $$, el, esc, barChart, donut, floorPlan, scoreBar, scorePill } = UI;

  /* ================= 全局状态 ================= */
  const state = {
    meta: null,
    projects: [],
    buildings: [],
    layouts: [],
    unitQuery: { page: 1 },
    compareMode: false,
    compareIds: [],
    compareResult: null,
    evLayoutId: null,
    evWeights: null,
    adWeights: null,
    currentView: 'home',
  };

  const VIEW_RENDERERS = {
    home: renderHome,
    projects: renderProjects,
    pick: renderPick,
    evaluate: renderEvaluate,
    advisor: renderAdvisor,
    compare: renderCompare,
    appointment: renderAppointment,
    favorites: renderFavorites,
    admin: renderAdmin,
  };

  /* ================= 视图切换 ================= */
  function goto(view, skipHash) {
    state.currentView = view;
    $$('.view').forEach((v) => v.classList.toggle('active', v.id === 'view-' + view));
    $$('.nav-item').forEach((n) => n.classList.toggle('active', n.dataset.view === view));
    if (!skipHash && ('#' + view) !== location.hash) {
      history.replaceState(null, '', '#' + view);
    }
    window.scrollTo({ top: 0, behavior: 'smooth' });
    const fn = VIEW_RENDERERS[view];
    if (fn) fn();
  }

  /* ================= 首页 ================= */
  async function renderHome() {
    try {
      const ov = await API.overview();
      const stats = $('#homeStats');
      stats.innerHTML = '';
      const cards = [
        { k: '示范楼盘', v: ov.project_count, s: `覆盖 ${ov.district_avg.length} 个区域` },
        { k: '在售房源', v: ov.unit_available, s: `房源总数 ${ov.unit_count} 套` },
        { k: '户型种类', v: ov.layout_count, s: `平均得分 ${ov.avg_score} 分` },
        { k: '价格区间', v: `${ov.price_min}–${ov.price_max}`, s: '单位：万元', small: '' },
        { k: '户型面积', v: `${ov.area_min}–${ov.area_max}`, s: '单位：平方米' },
        { k: '预约看房', v: ov.appointment_count, s: `待确认 ${ov.appointment_pending} 条` },
      ];
      cards.forEach((c) => {
        stats.appendChild(el('div', { class: 'stat-card' }, [
          el('div', { class: 'k', text: c.k }),
          el('div', { class: 'v', html: `${c.v}${c.k === '价格区间' ? '<small>万</small>' : c.k === '户型面积' ? '<small>㎡</small>' : ''}` }),
          el('div', { class: 's', text: c.s }),
        ]));
      });

      // 维度均分
      $('#dimChart').replaceWith(
        Object.assign(barChart(
          ov.dim_avg.map((d) => ({
            label: d.name, value: d.avg, text: d.avg.toFixed(1),
            color: UI.scoreColor(d.avg),
          })),
          { max: 100, suffix: ' 分' }
        ), { id: 'dimChart' })
      );

      // 等级分布环形图
      const gradeColors = { '优': '#c62828', '良': '#ef6c00', '中': '#f9a825', '合格': '#2e7d32', '待改进': '#546e7a' };
      const gItems = Object.keys(ov.by_grade).map((g) => ({
        name: g, value: ov.by_grade[g], color: gradeColors[g] || '#90a4ae',
      }));
      donut($('#gradeDonut'), gItems);
      const lg = $('#gradeLegend');
      lg.innerHTML = '';
      gItems.forEach((it) => {
        lg.appendChild(el('div', { class: 'lg-item' }, [
          el('span', { class: 'dot', style: `background:${it.color}` }),
          el('span', { text: `${it.name}：${it.value} 个户型` }),
        ]));
      });

      // 区域均价 + 面积分布
      $('#districtChart').replaceWith(
        Object.assign(barChart(
          ov.district_avg.map((d) => ({
            label: d.district, value: d.avg_price,
            text: (d.avg_price / 10000).toFixed(2) + ' 万',
          })),
          { suffix: '/㎡' }
        ), { id: 'districtChart' })
      );
      $('#areaChart').replaceWith(
        Object.assign(barChart(
          ov.area_dist.map((a) => ({ label: a.label, value: a.count, text: a.count + ' 个' })),
          { suffix: '' }
        ), { id: 'areaChart' })
      );

      loadRank();
    } catch (e) {
      UI.toast(e.message, true);
    }
  }

  async function loadRank() {
    const algo = $('#rankAlgo').value || 'quick';
    const list = $('#rankList');
    list.innerHTML = '';
    list.appendChild(UI.loading('正在用自研排序算法排序…'));
    const t0 = performance.now();
    try {
      const rows = await API.layoutRank(10, algo);
      const ms = (performance.now() - t0).toFixed(1);
      $('#rankTime').textContent = `前端实测往返 ${ms} ms`;
      list.innerHTML = '';
      rows.forEach((r, i) => {
        list.appendChild(el('div', { class: 'rank-row' + (i < 3 ? ` top${i + 1}` : '') }, [
          el('div', { class: 'rk', text: i + 1 }),
          el('div', { class: 'nm', text: r.name, title: r.name }),
          el('div', { class: 'sc', text: r.score }),
          el('div', { class: 'gr' }, [
            el('span', { class: 'score-pill', style: `background:${r.grade_color}`, text: r.grade }),
          ]),
        ]));
      });
    } catch (e) {
      list.innerHTML = '';
      list.appendChild(UI.empty(e.message));
    }
  }

  /* ================= 楼盘房源 ================= */
  async function renderProjects() {
    if (!state.meta) return;
    try {
      state.projects = await API.projects();
      const wrap = $('#projectCards');
      wrap.innerHTML = '';
      state.projects.forEach((p) => {
        const card = el('div', {
          class: 'project-card',
          onclick: () => { $('#fProject').value = p.id; onProjectChange(); goto('projects'); doSearch(1); },
        }, [
          el('div', { class: 'pc-top' }, [
            el('h3', { text: p.name }),
            el('div', { class: 'dist', text: `${p.district} · ${p.address}` }),
          ]),
          el('div', { class: 'pc-body' }, [
            el('div', { class: 'pc-price', html: `${(p.avg_price / 10000).toFixed(2)}<small> 万元/㎡ 均价</small>` }),
            el('div', { class: 'pc-meta' }, [
              el('span', { html: `总户数 <b>${p.total_units}</b>` }),
              el('span', { html: `在售 <b>${p.unit_available}</b> 套` }),
              el('span', { html: `面积 <b>${p.area_min}–${p.area_max}</b>㎡` }),
              el('span', { html: `总价 <b>${p.price_min}–${p.price_max}</b>万` }),
              el('span', { html: `容积率 <b>${p.plot_ratio}</b>` }),
              el('span', { html: `绿化率 <b>${(p.green_rate * 100).toFixed(0)}%</b>` }),
            ]),
            el('div', { class: 'pc-tags' }, (p.tags || []).map((t) => el('span', { class: 'tag', text: t }))),
          ]),
        ]);
        wrap.appendChild(card);
      });

      // 填充筛选下拉
      fillSelect($('#fProject'), state.projects.map((p) => ({ v: p.id, t: p.name })), '全部楼盘');
      fillSelect($('#fOrientation'), state.meta.orientations.map((o) => ({ v: o, t: o + '向' })), '全部朝向');
      fillSelect($('#fBedrooms'), state.meta.bedrooms.map((b) => ({ v: b, t: b + ' 室' })), '全部室数');
      fillSelect($('#fStatus'), state.meta.statuses.map((s) => ({ v: s, t: s })), '全部状态');
      fillAlgoSelect($('#fAlgorithm'));
      fillAlgoSelect($('#rankAlgo'));

      await onProjectChange();
      await doSearch(1);
    } catch (e) {
      UI.toast(e.message, true);
    }
  }

  function fillSelect(sel, items, placeholder) {
    const old = sel.value;
    sel.innerHTML = '';
    if (placeholder !== undefined) sel.appendChild(el('option', { value: '', text: placeholder }));
    items.forEach((it) => sel.appendChild(el('option', { value: it.v, text: it.t })));
    if (old) sel.value = old;
  }

  function fillAlgoSelect(sel) {
    const algos = state.meta.rules.sort_algorithms;
    sel.innerHTML = '';
    Object.keys(algos).forEach((k) => {
      sel.appendChild(el('option', { value: k, text: algos[k] }));
    });
    sel.value = 'quick';
  }

  async function onProjectChange() {
    const pid = $('#fProject').value;
    const blds = await API.buildings(pid || undefined);
    state.buildings = blds;
    fillSelect($('#fBuilding'), blds.map((b) => ({ v: b.id, t: `${b.name}（${b.floors}层，在售${b.unit_available}）` })), '全部楼栋');
    const lays = await API.layouts(pid || undefined);
    state.layouts = lays;
    fillSelect($('#fLayout'), lays.map((l) => ({ v: l.id, t: l.name })), '全部户型');
  }

  function collectQuery() {
    return {
      project_id: $('#fProject').value,
      building_id: $('#fBuilding').value,
      layout_id: $('#fLayout').value,
      orientation: $('#fOrientation').value,
      bedrooms: $('#fBedrooms').value,
      price_min: $('#fPriceMin').value,
      price_max: $('#fPriceMax').value,
      area_min: $('#fAreaMin').value,
      area_max: $('#fAreaMax').value,
      status: $('#fStatus').value,
      keyword: $('#fKeyword').value,
      sort_by: $('#fSortBy').value,
      order: $('#fOrder').value,
      algorithm: $('#fAlgorithm').value,
    };
  }

  async function doSearch(page) {
    const q = collectQuery();
    q.page = page || 1;
    state.unitQuery = q;
    const list = $('#unitList');
    list.innerHTML = '';
    list.appendChild(UI.loading());
    try {
      const res = await API.units(q);
      $('#unitCount').textContent = `${res.total} 套`;
      $('#unitAlgoHint').textContent = `排序算法：${res.algorithm_label}`;
      list.innerHTML = '';
      if (!res.items.length) {
        list.appendChild(UI.empty('没有符合条件的房源，请放宽筛选条件'));
      } else {
        res.items.forEach((it) => list.appendChild(unitCard(it)));
      }
      renderPager(res);
    } catch (e) {
      list.innerHTML = '';
      list.appendChild(UI.empty(e.message));
    }
  }

  function unitCard(it) {
    const u = it.unit, l = it.layout;
    const picked = state.compareIds.indexOf(l.id) >= 0;
    const card = el('div', { class: 'unit-card' + (picked ? ' picked' : '') });
    if (state.compareMode) {
      card.appendChild(el('input', {
        type: 'checkbox', class: 'uc-check', checked: picked,
        onchange: (e) => toggleCompare(l.id, e.target.checked),
      }));
    }
    card.appendChild(el('div', { class: 'uc-head' }, [
      el('div', { class: 'uc-title' }, [
        `${u.building_name} ${u.floor}层 ${u.room_no}室`,
        el('span', { class: 'sub', text: `${it.project_name} · ${l.name}` }),
      ]),
      el('div', {
        class: 'uc-score',
        style: `background:${it.grade_color}`,
      }, [
        el('div', { class: 'n', text: it.score }),
        el('div', { class: 'g', text: it.grade }),
      ]),
    ]));
    card.appendChild(el('div', { class: 'uc-price', html: `${(u.total_price / 10000).toFixed(1)}<small> 万元</small>` }));
    card.appendChild(el('div', { class: 'uc-meta' }, [
      el('span', { html: `单价 <b>${u.unit_price}</b> 元/㎡` }),
      el('span', { html: `建面 <b>${l.building_area}</b>㎡` }),
      el('span', { html: `套内 <b>${l.inner_area}</b>㎡` }),
      el('span', { html: `得房率 <b>${(l.efficiency * 100).toFixed(1)}%</b>` }),
      el('span', { html: `户型 <b>${l.bedrooms}室${l.living_rooms}厅${l.bathrooms}卫</b>` }),
      el('span', { html: `朝向 <b>${u.orientation}</b>` }),
    ]));
    card.appendChild(el('div', { class: 'pc-tags' }, [
      el('span', { class: 'tag ' + (u.status === '在售' ? '' : 'gray'), text: u.status }),
      ...(l.features || []).slice(0, 2).map((f) => el('span', { class: 'tag blue', text: f })),
    ]));
    card.appendChild(el('div', { class: 'uc-foot' }, [
      el('button', { class: 'btn btn-ghost', text: '详情', onclick: () => showUnitDetail(u.id) }),
      el('button', { class: 'btn btn-primary', text: '预约看房', onclick: () => quickAppoint(u.id) }),
    ]));
    return card;
  }

  function renderPager(res) {
    const pager = $('#unitPager');
    pager.innerHTML = '';
    if (res.pages <= 1) return;
    const add = (label, page, opts) => {
      const o = opts || {};
      pager.appendChild(el('button', {
        text: label, disabled: o.disabled, class: o.active ? 'active' : '',
        onclick: () => { if (!o.disabled && !o.active) doSearch(page); },
      }));
    };
    add('上一页', res.page - 1, { disabled: res.page <= 1 });
    const win = [];
    for (let i = 1; i <= res.pages; i++) {
      if (i === 1 || i === res.pages || Math.abs(i - res.page) <= 2) win.push(i);
    }
    let last = 0;
    win.forEach((p) => {
      if (last && p - last > 1) pager.appendChild(el('span', { class: 'pg-info', text: '…' }));
      add(String(p), p, { active: p === res.page });
      last = p;
    });
    add('下一页', res.page + 1, { disabled: res.page >= res.pages });
    pager.appendChild(el('span', { class: 'pg-info', text: `第 ${res.page} / ${res.pages} 页，共 ${res.total} 条` }));
  }

  function toggleCompare(lid, on) {
    const i = state.compareIds.indexOf(lid);
    if (on) {
      if (i < 0) {
        if (state.compareIds.length >= state.meta.max_compare) {
          UI.toast(`最多同时对比 ${state.meta.max_compare} 个户型`, true);
          return;
        }
        state.compareIds.push(lid);
      }
    } else if (i >= 0) {
      state.compareIds.splice(i, 1);
    }
    $('#btnGoCompare').style.display = state.compareIds.length ? '' : 'none';
    $('#btnGoCompare').textContent = `去对比（已选 ${state.compareIds.length}）`;
  }

  async function showUnitDetail(uid) {
    UI.modal('房源详情', UI.loading());
    try {
      const d = await API.unitDetail(uid);
      const u = d.unit, l = d.layout, r = d.report;
      const box = el('div');
      box.appendChild(el('div', { class: 'ev-head' }, [
        el('div', { class: 'ev-score-big', style: `background:${r.color}` }, [
          el('div', { class: 'n', text: r.total }),
          el('div', { class: 'g', text: r.grade }),
        ]),
        el('div', { class: 'ev-head-info' }, [
          el('h3', { text: `${d.project ? d.project.name : ''} ${u.building_name} ${u.floor}层 ${u.room_no}室` }),
          el('div', { class: 'meta', html: `${l.name}　|　建筑面积 ${l.building_area}㎡　|　套内 ${l.inner_area}㎡　|　得房率 ${(l.efficiency * 100).toFixed(1)}%` }),
          el('div', { class: 'meta', html: `朝向 ${u.orientation}　|　总价 <b style="color:#c62828">${(u.total_price / 10000).toFixed(1)} 万元</b>　|　单价 ${u.unit_price} 元/㎡　|　${u.status}` }),
        ]),
      ]));
      box.appendChild(floorPlan(l));
      box.appendChild(el('h3', { class: 'panel-title mt', text: '户型智能评估明细' }));
      const dl = el('div', { class: 'ev-dim-list' });
      r.dimensions.forEach((dm) => {
        dl.appendChild(el('div', { class: 'ev-dim' }, [
          el('div', { class: 'ev-dim-head' }, [
            el('div', { class: 'ev-dim-name' }, [dm.name, el('span', { class: 'w', text: `权重 ${(dm.weight * 100).toFixed(0)}%` })]),
            el('div', { class: 'ev-dim-score', style: `color:${UI.scoreColor(dm.score)}`, text: dm.score }),
          ]),
          scoreBar(dm.score),
          el('div', { class: 'ev-dim-reason', text: dm.reason }),
        ]));
      });
      box.appendChild(dl);
      box.appendChild(el('div', { class: 'ev-comment', text: r.comment }));
      box.appendChild(el('div', { class: 'filter-actions', style: 'margin-top:16px' }, [
        el('button', { class: 'btn btn-primary', text: '预约看房', onclick: () => { UI.closeModal(); quickAppoint(uid); } }),
        el('button', { class: 'btn btn-ghost', text: '收藏', onclick: () => addFav(uid) }),
      ]));
      UI.modal('房源详情', box);
    } catch (e) {
      UI.modal('房源详情', UI.empty(e.message));
    }
  }

  async function addFav(uid) {
    try {
      const r = await API.addFavorite(uid);
      UI.toast(r.duplicated ? '该房源已在收藏中' : '已加入收藏');
    } catch (e) { UI.toast(e.message, true); }
  }

  function quickAppoint(uid) {
    goto('appointment');
    setTimeout(() => { if ($('#apUnit')) $('#apUnit').value = uid; }, 60);
  }

  /* ================= 在线选房 ================= */
  async function renderPick() {
    if (!state.meta) return;
    const pp = $('#pickProject');
    if (!pp.options.length) {
      fillSelect(pp, state.projects.map((p) => ({ v: p.id, t: p.name })));
      pp.onchange = async () => {
        const blds = await API.buildings(pp.value);
        fillSelect($('#pickBuilding'), blds.map((b) => ({ v: b.id, t: `${b.name}（${b.floors}层）` })));
        loadGrid();
      };
      $('#pickBuilding').onchange = loadGrid;
    }
    if (state.projects.length && pp.value !== state.projects[0].id) pp.value = state.projects[0].id;
    const blds = await API.buildings(pp.value);
    fillSelect($('#pickBuilding'), blds.map((b) => ({ v: b.id, t: `${b.name}（${b.floors}层）` })));
    await loadGrid();
  }

  async function loadGrid() {
    const bid = $('#pickBuilding').value;
    const view = $('#buildingView');
    if (!bid) { view.innerHTML = ''; view.appendChild(UI.empty('请选择楼栋')); return; }
    view.innerHTML = '';
    view.appendChild(UI.loading());
    try {
      const g = await API.buildingGrid(bid);
      $('#pickStats').innerHTML = `${g.building.name}　可售 <b>${g.stats.available}</b> 套 / 共 ${g.stats.total} 套`;
      view.innerHTML = '';
      g.floors.forEach((f) => {
        const row = el('div', { class: 'floor-row' }, [
          el('div', { class: 'floor-no', text: f.floor + 'F' }),
          el('div', { class: 'floor-units' }, f.units.map((u) => el('div', {
            class: 'unit-chip st-' + u.status,
            title: `${u.layout_name}\n${u.building_area}㎡ ${u.bedrooms}室 ${u.orientation}向\n总价 ${(u.total_price / 10000).toFixed(1)} 万元\n状态：${u.status}`,
            onclick: () => showUnitDetail(u.unit_id),
          }, [
            el('div', { class: 'rn', text: u.room_no }),
            el('div', { class: 'ar', text: `${u.building_area}㎡` }),
          ]))),
        ]);
        view.appendChild(row);
      });
    } catch (e) {
      view.innerHTML = '';
      view.appendChild(UI.empty(e.message));
    }
  }

  /* ================= 户型智能评估 ================= */
  async function renderEvaluate() {
    if (!state.meta) return;
    if (!$('#evProject').options.length) {
      fillSelect($('#evProject'), state.projects.map((p) => ({ v: p.id, t: p.name })), '全部楼盘');
      $('#evProject').onchange = loadEvLayouts;
      buildWeightSliders();
    }
    await loadEvLayouts();
    if (state.evLayoutId) await loadEvResult(state.evLayoutId);
  }

  async function loadEvLayouts() {
    const pid = $('#evProject').value;
    const lays = await API.layouts(pid || undefined);
    const list = $('#evLayoutList');
    list.innerHTML = '';
    if (!lays.length) { list.appendChild(UI.empty('暂无户型')); return; }
    lays.forEach((l) => {
      list.appendChild(el('div', {
        class: 'layout-pick-item' + (l.id === state.evLayoutId ? ' active' : ''),
        onclick: () => { state.evLayoutId = l.id; loadEvLayouts(); loadEvResult(l.id); },
      }, [
        el('div', { class: 'lp-name', text: l.name }),
        el('div', { class: 'lp-meta' }, [
          el('span', { text: `${l.building_area}㎡ · ${l.bedrooms}室${l.bathrooms}卫 · ${l.orientation}向` }),
          el('span', { class: 'lp-score', style: `color:${l.grade_color}`, text: `${l.score}分` }),
        ]),
      ]));
    });
    if (!state.evLayoutId && lays.length) {
      state.evLayoutId = lays[0].id;
      loadEvLayouts();
      await loadEvResult(state.evLayoutId);
    }
  }

  async function loadEvResult(lid) {
    const box = $('#evResult');
    box.innerHTML = '';
    box.appendChild(UI.loading());
    try {
      const r = await API.evaluateLayout(lid);
      box.innerHTML = '';
      buildEvResult(box, r);
    } catch (e) {
      box.innerHTML = '';
      box.appendChild(UI.empty(e.message));
    }
  }

  function buildEvResult(box, r, weights) {
    const l = r.layout;
    box.appendChild(el('div', { class: 'ev-head' }, [
      el('div', { class: 'ev-score-big', style: `background:${r.color}` }, [
        el('div', { class: 'n', text: r.total }),
        el('div', { class: 'g', text: r.grade }),
      ]),
      el('div', { class: 'ev-head-info' }, [
        el('h3', { text: l.name }),
        el('div', { class: 'meta', html: `建筑面积 <b>${l.building_area}</b>㎡　套内 <b>${l.inner_area}</b>㎡　得房率 <b>${(l.inner_area / l.building_area * 100).toFixed(1)}%</b>` }),
        el('div', { class: 'meta', html: `${l.bedrooms}室${l.living_rooms}厅${l.bathrooms}卫　|　主朝向 ${l.orientation}　|　面宽 ${l.width}m　进深 ${l.depth}m` }),
        el('div', { class: 'pc-tags', style: 'margin-top:6px' }, (l.features || []).map((f) => el('span', { class: 'tag', text: f }))),
      ]),
    ]));
    box.appendChild(floorPlan(l));

    box.appendChild(el('h3', { class: 'panel-title mt', text: '六维度评分明细' }));
    const dl = el('div', { class: 'ev-dim-list' });
    r.dimensions.forEach((d) => {
      dl.appendChild(el('div', { class: 'ev-dim' }, [
        el('div', { class: 'ev-dim-head' }, [
          el('div', { class: 'ev-dim-name' }, [d.name, el('span', { class: 'w', text: `权重 ${(d.weight * 100).toFixed(0)}%　加权贡献 ${d.weighted} 分` })]),
          el('div', { class: 'ev-dim-score', style: `color:${UI.scoreColor(d.score)}`, text: d.score }),
        ]),
        scoreBar(d.score),
        el('div', { class: 'ev-dim-reason', text: d.reason }),
      ]));
    });
    box.appendChild(dl);

    box.appendChild(el('div', { class: 'ev-comment', text: r.comment }));

    const sum = el('div', { class: 'ev-summary' });
    const mkBox = (title, items, emptyText) => el('div', { class: 'ev-sumbox' }, [
      el('h4', { text: title }),
      items.length
        ? el('ul', {}, items.map((s) => el('li', { html: `<b>${esc(s.name)}</b> ${s.score} 分 — ${esc(s.reason)}` })))
        : el('div', { class: 'hint', text: emptyText }),
    ]);
    sum.appendChild(mkBox('优势项（≥80 分）', r.strengths, '没有达到 80 分的维度'));
    sum.appendChild(mkBox('短板项（&lt;70 分）', r.weaknesses, '没有低于 70 分的维度'));
    box.appendChild(sum);
  }

  const WEIGHT_DEFS = [
    { key: 'daylight', name: '采光条件', doc: '依据全屋外窗数量、南向可采光面宽占比以及是否存在暗厨暗卫综合评定。' },
    { key: 'ventilation', name: '通风效果', doc: '依据南北通透性、进深面宽比以及可实现双向通风的房间数量评定。' },
    { key: 'circulation', name: '空间动线', doc: '依据交通面积占比、动静分区清晰度以及是否设有独立玄关评定。' },
    { key: 'efficiency', name: '面积得房率', doc: '套内面积与建筑面积之比，反映公共分摊面积的实际使用效率。' },
    { key: 'functionality', name: '功能完备度', doc: '依据面积段应有的卧室数、卫浴数量、独立餐厅与阳台配置评定。' },
    { key: 'orientation', name: '朝向优劣', doc: '按主朝向的日照与能耗基准分评定，南向最优、北向最弱。' },
  ];

  function buildWeightSliders() {
    const w = state.meta.rules.evaluator.weights;
    state.evWeights = Object.assign({}, w);
    const grid = $('#evWeights');
    grid.innerHTML = '';
    WEIGHT_DEFS.forEach((d) => {
      const val = el('span', { class: 'weight-val', text: (w[d.key] * 100).toFixed(0) + '%' });
      const range = el('input', {
        type: 'range', min: 0, max: 50, step: 1, value: Math.round(w[d.key] * 100),
        oninput: (e) => {
          state.evWeights[d.key] = Number(e.target.value) / 100;
          val.textContent = e.target.value + '%';
          updateWeightSum();
        },
      });
      grid.appendChild(el('div', { class: 'weight-item' }, [
        el('div', { class: 'weight-head' }, [el('span', { text: d.name }), val]),
        range,
        el('div', { class: 'weight-doc', text: d.doc }),
      ]));
    });
    updateWeightSum();

    // 顾问权重
    const aw = state.meta.rules.advisor.weights;
    state.adWeights = Object.assign({}, aw);
    const agrid = $('#adWeights');
    agrid.innerHTML = '';
    AD_WEIGHT_DEFS.forEach((d) => {
      const av = el('span', { class: 'weight-val', text: (aw[d.key] * 100).toFixed(0) + '%' });
      agrid.appendChild(el('div', { class: 'weight-item' }, [
        el('div', { class: 'weight-head' }, [el('span', { text: d.name }), av]),
        el('input', {
          type: 'range', min: 0, max: 60, step: 1, value: Math.round(aw[d.key] * 100),
          oninput: (e) => { state.adWeights[d.key] = Number(e.target.value) / 100; av.textContent = e.target.value + '%'; },
        }),
        el('div', { class: 'weight-doc', text: d.doc }),
      ]));
    });
  }

  const AD_WEIGHT_DEFS = [
    { key: 'quality', name: '户型质量', doc: '直接采用六维度户型评估的综合得分。' },
    { key: 'budget', name: '预算契合', doc: '总价是否落在用户设定的预算区间内，越接近中位越优。' },
    { key: 'area', name: '面积契合', doc: '建筑面积是否匹配家庭结构对应的建议面积段。' },
    { key: 'floor', name: '楼层契合', doc: '楼层是否落在用户偏好区间，并考虑顶层与首层的固有风险。' },
    { key: 'orientation', name: '朝向契合', doc: '主朝向与用户偏好朝向的一致程度。' },
  ];

  function updateWeightSum() {
    const s = Object.values(state.evWeights).reduce((a, b) => a + b, 0);
    const el2 = $('#weightSum');
    el2.textContent = `当前权重合计 ${(s * 100).toFixed(0)}%，提交后系统会自动归一化`;
    el2.style.color = Math.abs(s - 1) < 0.001 ? '#2e7d32' : '#ef6c00';
  }

  /* ================= 智能选房顾问 ================= */
  async function renderAdvisor() {
    if (!state.meta) return;
    const ad = state.meta.rules.advisor;
    if (!$('#adFamily').options.length) {
      fillSelect($('#adFamily'), ad.families.map((f) => ({ v: f, t: f })));
      fillSelect($('#adOrientation'), ad.orientations.map((o) => ({ v: o, t: o + '向' })));
      fillSelect($('#adFloor'), ad.floor_prefs.map((f) => ({ v: f, t: f })));
      fillSelect($('#adBedrooms'), [1, 2, 3, 4].map((b) => ({ v: b, t: b + ' 室及以上' })), '不限');
      $('#adFamily').value = '三口之家';
      $('#adOrientation').value = '南';
      $('#adFloor').value = '中楼层';
      $('#adBedrooms').value = 2;
      // 面积提示
      const hint = ad.family_area;
      $('#adFamily').onchange = () => {
        const h = hint[$('#adFamily').value];
        if (h) {
          $('#adBudgetMin').placeholder = `${h[0]}㎡ 建议`;
          ui_familyHint(h);
        }
      };
    }
    if (!state.advisorDone) runAdvisor();
  }

  function ui_familyHint(h) {
    UI.toast(`「${$('#adFamily').value}」建议建筑面积 ${h[0]}–${h[1]} ㎡`);
  }

  async function runAdvisor() {
    const payload = {
      family: $('#adFamily').value,
      budget_min: Number($('#adBudgetMin').value || 0),
      budget_max: Number($('#adBudgetMax').value || 300),
      prefer_orientation: $('#adOrientation').value,
      floor_pref: $('#adFloor').value,
      min_bedrooms: Number($('#adBedrooms').value || 0),
      weights: state.adWeights || {},
    };
    const box = $('#advisorResult');
    box.innerHTML = '';
    box.appendChild(UI.loading('正在依据您的需求计算推荐得分…'));
    try {
      const res = await API.advise(payload, Number($('#adTopN').value));
      state.advisorDone = true;
      box.innerHTML = '';
      box.appendChild(el('div', { class: 'panel' }, [
        el('h3', { class: 'panel-title' }, [
          '选购建议', el('span', { class: 'hint', text: `共在 ${res.total_candidates} 套符合条件房源中筛选` }),
        ]),
        el('div', { class: 'advice-box', text: res.advice }),
      ]));
      const panel = el('div', { class: 'panel' }, [
        el('h3', { class: 'panel-title' }, ['推荐房源清单', el('span', { class: 'hint', text: `按推荐得分排序` })]),
      ]);
      const list = el('div', { class: 'rec-list' });
      res.recommendations.forEach((it, i) => {
        const u = it.unit, l = it.layout;
        const item = el('div', { class: 'rec-item' });
        item.appendChild(el('div', { class: 'rec-rank' + (i < 3 ? ` r${i + 1}` : ''), text: i + 1 }));
        const main = el('div', { class: 'rec-main' }, [
          el('div', { class: 'rec-title' }, [
            `${it.project_name} ${u.building_name} ${u.floor}层 ${u.room_no}室`,
            el('span', { class: 'sub', text: l.name }),
          ]),
          el('div', { class: 'rec-facts', html: `建筑面积 <b>${l.building_area}㎡</b>　户型 <b>${l.bedrooms}室${l.living_rooms}厅${l.bathrooms}卫</b>　朝向 <b>${u.orientation}</b>　总价 <b style="color:#c62828">${(u.total_price / 10000).toFixed(1)} 万元</b>　户型质量 <b>${it.quality} 分（${it.grade}）</b>` }),
        ]);
        const dims = el('div', { class: 'rec-dims' });
        it.dimensions.forEach((d) => {
          dims.appendChild(el('div', { class: 'rec-dim' }, [
            el('div', { class: 'rd-head' }, [
              el('span', { text: `${d.name}（权重 ${(d.weight * 100).toFixed(0)}%）` }),
              el('b', { style: `color:${UI.scoreColor(d.score)}`, text: d.score }),
            ]),
            scoreBar(d.score),
            el('div', { class: 'rd-reason', text: d.reason }),
          ]));
        });
        main.appendChild(dims);
        item.appendChild(main);
        item.appendChild(el('div', { class: 'rec-side' }, [
          el('div', { class: 'rec-score-big', text: it.score }),
          el('div', { class: 'lab', text: '推荐得分' }),
          el('button', { class: 'btn btn-sm btn-primary', text: '查看房源', onclick: () => showUnitDetail(u.id) }),
          el('button', { class: 'btn btn-sm btn-ghost', text: '预约', onclick: () => quickAppoint(u.id) }),
        ]));
        list.appendChild(item);
      });
      panel.appendChild(list);
      box.appendChild(panel);
      if (!res.recommendations.length) {
        box.appendChild(el('div', { class: 'panel' }, UI.empty('没有符合条件的房源，请放宽预算或减少卧室数要求')));
      }
    } catch (e) {
      box.innerHTML = '';
      box.appendChild(el('div', { class: 'panel' }, UI.empty(e.message)));
    }
  }

  /* ================= 户型对比 ================= */
  async function renderCompare() {
    if (!state.meta) return;
    const lays = await API.layouts();
    state.layouts = lays;

    // 支持深链：#compare=L001,L002 直接指定要对比的户型
    const m = (location.hash || '').match(/^#compare=([\w,\-]+)$/);
    if (m) {
      const ids = m[1].split(',').filter((x) => lays.some((l) => l.id === x));
      if (ids.length >= 2 && ids.join() !== state.compareIds.join()) {
        state.compareIds = ids.slice(0, state.meta.max_compare);
      }
    }

    const wrap = $('#comparePicker');
    wrap.innerHTML = '';
    lays.forEach((l) => {
      const on = state.compareIds.indexOf(l.id) >= 0;
      wrap.appendChild(el('div', {
        class: 'cmp-card' + (on ? ' on' : ''),
        onclick: () => {
          toggleCompare(l.id, !on);
          renderCompare();
        },
      }, [
        el('div', { class: 'cc-name', text: l.name }),
        el('div', { class: 'cc-meta' }, [
          el('span', { text: `${l.building_area}㎡ ${l.bedrooms}室` }),
          el('span', { style: `color:${l.grade_color};font-weight:700`, text: `${l.score}分 ${l.grade}` }),
        ]),
      ]));
    });
    $('#compareHint').textContent = `已选 ${state.compareIds.length} / ${state.meta.max_compare} 个户型`;
    if (state.compareIds.length >= 2) await loadCompare();
    else {
      const box = $('#compareResult');
      box.innerHTML = '';
      box.appendChild(el('div', { class: 'panel' }, UI.empty('请至少选择 2 个户型后生成对比报告')));
    }
  }

  async function loadCompare() {
    const box = $('#compareResult');
    box.innerHTML = '';
    box.appendChild(UI.loading('正在生成对比分析…'));
    try {
      const res = await API.compareLayouts(state.compareIds, state.evWeights);
      state.compareResult = res;
      box.innerHTML = '';
      const names = res.layouts.map((l) => l.name);

      // 概览
      const ovPanel = el('div', { class: 'panel' }, [el('h3', { class: 'panel-title', text: '综合对比总览' })]);
      const tbl = el('table', { class: 'cmp-table' });
      const thead = el('thead', {}, [el('tr', {}, [
        el('th', { text: '对比项' }),
        ...res.layouts.map((l) => el('th', {}, [
          el('div', { text: l.name }),
          el('div', { style: `font-size:11px;font-weight:400;color:${l.grade_color}`, text: `在售 ${l.unit_available} 套，最低 ${l.price_min} 万` }),
        ])),
      ])]);
      tbl.appendChild(thead);
      const tb = el('tbody');
      tb.appendChild(el('tr', {}, [
        el('td', { text: '综合得分' }),
        ...res.reports.map((r) => el('td', {
          class: r.layout_id === res.champion ? 'best' : '',
          style: `color:${r.color};font-weight:700`,
          text: `${r.total} 分（${r.grade}）`,
        })),
      ]));
      [
        ['建筑面积', (l) => l.building_area + ' ㎡'],
        ['套内面积', (l) => l.inner_area + ' ㎡'],
        ['得房率', (l) => (l.inner_area / l.building_area * 100).toFixed(1) + '%'],
        ['户型', (l) => `${l.bedrooms}室${l.living_rooms}厅${l.bathrooms}卫`],
        ['主朝向', (l) => l.orientation + '向'],
        ['面宽 × 进深', (l) => `${l.width} × ${l.depth} m`],
        ['建筑面积区间总价', (l) => `${l.price_min} 万起`],
        ['小区特色', (l) => (l.features || []).join('、') || '—'],
      ].forEach(([label, fn]) => {
        tb.appendChild(el('tr', {}, [
          el('td', { text: label }),
          ...res.layouts.map((l) => el('td', { text: fn(l) })),
        ]));
      });
      tbl.appendChild(tb);
      ovPanel.appendChild(el('div', { class: 'cmp-table-wrap' }, [tbl]));
      box.appendChild(ovPanel);

      // 分维度对比
      const dimPanel = el('div', { class: 'panel' }, [el('h3', { class: 'panel-title', text: '分维度得分对比（绿色为该维度最优）' })]);
      const dt = el('table', { class: 'cmp-table' });
      dt.appendChild(el('thead', {}, [el('tr', {}, [
        el('th', { text: '评估维度（权重）' }),
        ...res.layouts.map((l) => el('th', { text: l.name.split(' · ')[0] })),
      ])]));
      const dtb = el('tbody');
      res.matrix.forEach((row) => {
        dtb.appendChild(el('tr', {}, [
          el('td', { text: `${row.name}（${(row.weight * 100).toFixed(0)}%）` }),
          ...row.scores.map((s) => el('td', { class: s.best ? 'best' : '', text: s.value })),
        ]));
      });
      dt.appendChild(dtb);
      dimPanel.appendChild(el('div', { class: 'cmp-table-wrap' }, [dt]));
      box.appendChild(dimPanel);

      // 报告文本
      const rankPanel = el('div', { class: 'panel' }, [el('h3', { class: 'panel-title', text: '结构化对比报告与选房建议' })]);
      rankPanel.appendChild(el('div', { class: 'report-text', text: res.report_text }));
      box.appendChild(rankPanel);

      // 户型图并排
      const planPanel = el('div', { class: 'panel' }, [el('h3', { class: 'panel-title', text: '户型图对照' })]);
      const grid = el('div', { style: 'display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px' });
      res.layouts.forEach((l) => {
        const r = res.reports.find((x) => x.layout_id === l.id);
        grid.appendChild(el('div', {}, [
          el('div', { style: 'text-align:center;font-size:13px;font-weight:700;margin-bottom:8px' }, [
            l.name,
            el('span', { style: `margin-left:6px;color:${r.color}`, text: `${r.total} 分` }),
          ]),
          floorPlan(l, { maxWidth: 380 }),
        ]));
      });
      planPanel.appendChild(grid);
      box.appendChild(planPanel);
    } catch (e) {
      box.innerHTML = '';
      box.appendChild(el('div', { class: 'panel' }, UI.empty(e.message)));
    }
  }

  function exportCompare() {
    if (!state.compareResult) { UI.toast('请先生成对比报告', true); return; }
    const res = state.compareResult;
    const lines = ['肇庆市“好房子”项目 户型对比报告', '='.repeat(40), ''];
    lines.push('一、对比户型');
    res.layouts.forEach((l, i) => lines.push(`  ${i + 1}. ${l.name}`));
    lines.push('');
    lines.push('二、综合排名');
    res.ranking.forEach((r) => lines.push(`  第${r.rank}名 ${r.layout_name} — ${r.total} 分（${r.grade}）`));
    lines.push('');
    lines.push(res.report_text);
    lines.push('');
    lines.push('— 本报告由户型智能评估引擎自动生成 —');
    const blob = new Blob([lines.join('\n')], { type: 'text/plain;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = '户型对比报告.txt';
    a.click();
    URL.revokeObjectURL(a.href);
    UI.toast('报告已导出');
  }

  /* ================= 预约看房 ================= */
  async function renderAppointment() {
    if (!state.meta) return;
    if (!$('#apUnit').options.length) {
      const res = await API.units({ status: '在售', page_size: 200, sort_by: 'score' });
      fillSelect($('#apUnit'), res.items.map((it) => ({
        v: it.unit.id,
        t: `${it.project_name} ${it.unit.building_name} ${it.unit.floor}层 ${it.unit.room_no}室 · ${it.layout.name} · ${(it.unit.total_price / 10000).toFixed(1)}万`,
      })), '请选择房源');
      const now = new Date(Date.now() + 86400000);
      now.setMinutes(0, 0, 0);
      $('#apTime').value = now.toISOString().slice(0, 16);
      $('#apFilter').onchange = loadAppointments;
    }
    await loadAppointments();
  }

  async function loadAppointments() {
    const list = $('#apList');
    list.innerHTML = '';
    list.appendChild(UI.loading());
    try {
      const rows = await API.appointments($('#apFilter').value);
      list.innerHTML = '';
      if (!rows.length) { list.appendChild(UI.empty('暂无预约记录')); return; }
      rows.forEach((a) => list.appendChild(apptItem(a, true)));
    } catch (e) {
      list.innerHTML = '';
      list.appendChild(UI.empty(e.message));
    }
  }

  function apptItem(a, withActions) {
    const item = el('div', { class: 'appt-item' }, [
      el('div', { class: 'ap-head' }, [
        el('div', { class: 'ap-title', text: `${a.project_name} ${a.building_name} ${a.room_no}室` }),
        el('span', { class: 'st-badge sb-' + a.status, text: a.status }),
      ]),
      el('div', { class: 'ap-meta', html: `看房人 <b>${esc(a.visitor_name)}</b>　电话 <b>${esc(a.phone)}</b><br>看房时间 <b>${esc(a.visit_time)}</b>${a.remark ? `<br>备注：${esc(a.remark)}` : ''}` }),
    ]);
    if (a.notify) item.appendChild(el('div', { class: 'ap-notify', text: a.notify }));
    if (withActions && a.status !== '已完成' && a.status !== '已取消') {
      const acts = el('div', { class: 'ap-actions' });
      if (a.status === '待确认') {
        acts.appendChild(el('button', { class: 'btn btn-sm btn-primary', text: '确认预约', onclick: () => updAppt(a.id, '已确认') }));
      }
      if (a.status === '已确认') {
        acts.appendChild(el('button', { class: 'btn btn-sm btn-primary', text: '标记完成', onclick: () => updAppt(a.id, '已完成') }));
      }
      acts.appendChild(el('button', { class: 'btn btn-sm btn-danger', text: '取消预约', onclick: () => updAppt(a.id, '已取消') }));
      item.appendChild(acts);
    }
    return item;
  }

  async function updAppt(id, status) {
    try {
      await API.updateAppointment(id, status);
      UI.toast(`预约状态已更新为「${status}」`);
      if (state.currentView === 'appointment') loadAppointments();
      if (state.currentView === 'admin') renderAdmin();
    } catch (e) { UI.toast(e.message, true); }
  }

  async function submitAppointment() {
    const msg = $('#apMsg');
    msg.className = 'form-msg';
    msg.textContent = '';
    const payload = {
      unit_id: $('#apUnit').value,
      visitor_name: $('#apName').value.trim(),
      phone: $('#apPhone').value.trim(),
      visit_time: ($('#apTime').value || '').replace('T', ' '),
      remark: $('#apRemark').value.trim(),
    };
    if (!payload.unit_id) { msg.className = 'form-msg err'; msg.textContent = '请选择要预约的房源'; return; }
    try {
      const r = await API.createAppointment(payload);
      msg.className = 'form-msg ok';
      msg.textContent = `预约提交成功，预约编号 ${r.appointment.id}。${r.appointment.notify}`;
      $('#apRemark').value = '';
      UI.toast('预约提交成功');
      loadAppointments();
    } catch (e) {
      msg.className = 'form-msg err';
      msg.textContent = e.message;
    }
  }

  /* ================= 我的收藏 ================= */
  async function renderFavorites() {
    const list = $('#favList');
    list.innerHTML = '';
    list.appendChild(UI.loading());
    try {
      const rows = await API.favorites();
      list.innerHTML = '';
      if (!rows.length) { list.appendChild(UI.empty('还没有收藏任何房源，去楼盘房源页看看吧')); return; }
      rows.forEach((d) => {
        const u = d.unit, l = d.layout, r = d.report;
        const card = el('div', { class: 'unit-card' });
        card.appendChild(el('div', { class: 'uc-head' }, [
          el('div', { class: 'uc-title' }, [
            `${u.building_name} ${u.floor}层 ${u.room_no}室`,
            el('span', { class: 'sub', text: l.name }),
          ]),
          el('div', { class: 'uc-score', style: `background:${r.color}` }, [
            el('div', { class: 'n', text: r.total }),
            el('div', { class: 'g', text: r.grade }),
          ]),
        ]));
        card.appendChild(el('div', { class: 'uc-price', html: `${(u.total_price / 10000).toFixed(1)}<small> 万元</small>` }));
        card.appendChild(el('div', { class: 'uc-meta' }, [
          el('span', { html: `建面 <b>${l.building_area}</b>㎡` }),
          el('span', { html: `户型 <b>${l.bedrooms}室${l.bathrooms}卫</b>` }),
          el('span', { html: `朝向 <b>${u.orientation}</b>` }),
          el('span', { html: `状态 <b>${u.status}</b>` }),
        ]));
        card.appendChild(el('div', { class: 'uc-foot' }, [
          el('button', { class: 'btn btn-ghost', text: '详情', onclick: () => showUnitDetail(u.id) }),
          el('button', { class: 'btn btn-primary', text: '预约看房', onclick: () => quickAppoint(u.id) }),
          el('button', { class: 'btn btn-danger', text: '取消收藏', onclick: () => removeFav(u.id) }),
        ]));
        list.appendChild(card);
      });
    } catch (e) {
      list.innerHTML = '';
      list.appendChild(UI.empty(e.message));
    }
  }

  async function removeFav(uid) {
    try {
      await API.removeFavorite(uid);
      UI.toast('已取消收藏');
      renderFavorites();
    } catch (e) { UI.toast(e.message, true); }
  }

  /* ================= 后台管理 ================= */
  async function renderAdmin() {
    try {
      const d = await API.dashboard();
      const ov = d.overview;
      const stats = $('#adminStats');
      stats.innerHTML = '';
      [
        { k: '房源总数', v: ov.unit_count, s: `在售 ${ov.unit_available} 套` },
        { k: '户型种类', v: ov.layout_count, s: `平均得分 ${ov.avg_score} 分` },
        { k: '预约总量', v: ov.appointment_count, s: `待确认 ${ov.appointment_pending} 条` },
        { k: '收藏记录', v: ov.favorite_count, s: '演示会话' },
        { k: '总价区间', v: `${ov.price_min}–${ov.price_max}`, s: '单位：万元' },
        { k: '均价', v: ov.price_avg, s: '单位：万元' },
      ].forEach((c) => {
        stats.appendChild(el('div', { class: 'stat-card' }, [
          el('div', { class: 'k', text: c.k }),
          el('div', { class: 'v', text: c.v }),
          el('div', { class: 's', text: c.s }),
        ]));
      });

      const statusColors = { '在售': '#2e7d32', '已认购': '#ef6c00', '已签约': '#c62828', '锁定': '#90a4ae' };
      $('#adminStatusChart').replaceWith(
        Object.assign(barChart(
          Object.keys(ov.by_status).map((k) => ({
            label: k, value: ov.by_status[k], text: ov.by_status[k] + ' 套',
            color: statusColors[k] || '#0f6b5c',
          }))
        ), { id: 'adminStatusChart' })
      );
      $('#adminTimeline').replaceWith(
        Object.assign(barChart(
          d.timeline.map((t) => ({ label: t.date, value: t.count, text: t.count + ' 条' })),
          { suffix: '' }
        ), { id: 'adminTimeline' })
      );

      const recent = $('#adminRecent');
      recent.innerHTML = '';
      (d.recent_appointments.length ? d.recent_appointments : []).forEach((a) => recent.appendChild(apptItem(a, false)));
      if (!d.recent_appointments.length) recent.appendChild(UI.empty('暂无预约'));

      await loadAdminAppts();
    } catch (e) {
      UI.toast(e.message, true);
    }
  }

  async function loadAdminAppts() {
    const list = $('#adminApptList');
    list.innerHTML = '';
    try {
      const rows = await API.appointments($('#adminApFilter').value);
      if (!rows.length) { list.appendChild(UI.empty('暂无预约')); return; }
      rows.forEach((a) => {
        const item = apptItem(a, false);
        const acts = el('div', { class: 'ap-actions' });
        if (a.status === '待确认') acts.appendChild(el('button', { class: 'btn btn-sm btn-primary', text: '确认', onclick: () => updAppt(a.id, '已确认') }));
        if (a.status === '已确认') acts.appendChild(el('button', { class: 'btn btn-sm btn-primary', text: '完成', onclick: () => updAppt(a.id, '已完成') }));
        if (a.status !== '已取消') acts.appendChild(el('button', { class: 'btn btn-sm btn-danger', text: '取消', onclick: () => updAppt(a.id, '已取消') }));
        acts.appendChild(el('button', { class: 'btn btn-sm btn-ghost', text: '删除', onclick: () => delAppt(a.id) }));
        item.appendChild(acts);
        list.appendChild(item);
      });
    } catch (e) {
      list.innerHTML = '';
      list.appendChild(UI.empty(e.message));
    }
  }

  async function delAppt(id) {
    try {
      await API.deleteAppointment(id);
      UI.toast('预约记录已删除');
      renderAdmin();
    } catch (e) { UI.toast(e.message, true); }
  }

  /* ================= 事件绑定 ================= */
  function bindEvents() {
    $$('.nav-item').forEach((n) => {
      n.addEventListener('click', () => goto(n.dataset.view));
    });
    $$('[data-goto]').forEach((b) => {
      b.addEventListener('click', () => goto(b.dataset.goto));
    });

    // 房源筛选
    $('#fProject').addEventListener('change', async () => { await onProjectChange(); });
    $('#btnSearch').addEventListener('click', () => doSearch(1));
    $('#btnReset').addEventListener('click', async () => {
      ['fBuilding', 'fLayout', 'fOrientation', 'fBedrooms', 'fPriceMin', 'fPriceMax',
        'fAreaMin', 'fAreaMax', 'fStatus', 'fKeyword'].forEach((id) => { $('#' + id).value = ''; });
      $('#fSortBy').value = 'score'; $('#fOrder').value = 'desc'; $('#fAlgorithm').value = 'quick';
      await onProjectChange();
      doSearch(1);
    });
    $('#fCompareMode').addEventListener('change', (e) => {
      state.compareMode = e.target.checked;
      state.compareIds = [];
      $('#btnGoCompare').style.display = 'none';
      doSearch(state.unitQuery.page || 1);
    });
    $('#btnGoCompare').addEventListener('click', () => { goto('compare'); });
    $('#fKeyword').addEventListener('keydown', (e) => { if (e.key === 'Enter') doSearch(1); });

    // 首页
    $('#rankAlgo').addEventListener('change', loadRank);
    $('#rankRefresh').addEventListener('click', loadRank);

    // 评估权重
    $('#btnApplyWeights').addEventListener('click', () => {
      if (!state.evLayoutId) { UI.toast('请先选择一个户型', true); return; }
      applyWeights();
    });
    $('#btnResetWeights').addEventListener('click', () => {
      buildWeightSliders();
      applyWeights();
    });

    // 顾问
    $('#btnAdvisor').addEventListener('click', runAdvisor);

    // 对比
    $('#btnCompare').addEventListener('click', () => {
      if (state.compareIds.length < 2) { UI.toast('请至少选择 2 个户型', true); return; }
      loadCompare();
    });
    $('#btnClearCompare').addEventListener('click', () => {
      state.compareIds = [];
      state.compareResult = null;
      renderCompare();
    });
    $('#btnExportCompare').addEventListener('click', exportCompare);

    // 预约
    $('#btnAppointment').addEventListener('click', submitAppointment);

    // 后台
    $('#adminApFilter').addEventListener('change', loadAdminAppts);
    $('#btnAdminRefresh').addEventListener('click', renderAdmin);
    $('#btnReseed').addEventListener('click', async () => {
      if (!confirm('确定要重置为初始演示数据吗？当前预约与收藏记录将被清空。')) return;
      try {
        await API.seed();
        UI.toast('演示数据已重置');
        renderAdmin();
      } catch (e) { UI.toast(e.message, true); }
    });

    // 弹层
    $('#modalClose').addEventListener('click', UI.closeModal);
    $('#modalMask').addEventListener('click', (e) => { if (e.target.id === 'modalMask') UI.closeModal(); });
    document.addEventListener('keydown', (e) => { if (e.key === 'Escape') UI.closeModal(); });
  }

  async function applyWeights() {
    if (!state.evLayoutId) return;
    const box = $('#evResult');
    box.innerHTML = '';
    box.appendChild(UI.loading('正在按新权重重新计算…'));
    try {
      // 通过对比接口的 weights 参数复用同一套权重归一化逻辑，
      // 同时把权重缓存到 state，供户型对比页共享。
      const res = await API.compareLayouts([state.evLayoutId], state.evWeights);
      box.innerHTML = '';
      const r = res.reports[0];
      r.layout = res.layouts[0];
      buildEvResult(box, r);
      const names = Object.keys(state.evWeights).filter((k) => state.evWeights[k] > 0);
      UI.toast(`已按新权重重新评估（${names.length} 个维度参与加权）`);
    } catch (e) {
      box.innerHTML = '';
      box.appendChild(UI.empty(e.message));
    }
  }

  /* ================= 启动 ================= */
  async function boot() {
    try {
      state.meta = await API.meta();
      state.projects = state.meta.projects;
      $('#verBadge').textContent = 'v' + state.meta.app.version;
      document.title = state.meta.app.name;
      bindEvents();
      // 支持 #view 与 #view=param 形式的地址直达（便于分享与自动化测试）
      const hash = (location.hash || '').replace('#', '');
      const eq = hash.indexOf('=');
      const hview = eq > 0 ? hash.slice(0, eq) : hash;
      const hparam = eq > 0 ? hash.slice(eq + 1) : '';
      if (hash) {
        // 深链进入时关闭过渡动画，保证自动化截图稳定
        document.body.classList.add('no-anim');
      }
      if (hview === 'unit' && hparam) {
        goto('projects', true);
        showUnitDetail(hparam);
      } else {
        goto(VIEW_RENDERERS[hview] ? hview : 'home', true);
      }
    } catch (e) {
      document.querySelector('main').innerHTML =
        `<div class="panel"><div class="empty-tip">初始化失败：${esc(e.message)}<br><br>
         请确认已通过 <code>python -m main</code> 启动后端服务。</div></div>`;
    }
  }

  document.addEventListener('DOMContentLoaded', boot);
  window.__state = state;   // 便于自动化测试与截图脚本读取状态
})();
