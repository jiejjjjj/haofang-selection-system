import { catalogApi } from '../api/catalog.js';
import { systemApi } from '../api/system.js';
import { UI } from '../ui.js';

const { $, el, barChart, donut } = UI;

/* ================= 首页 ================= */
export async function renderHome() {
  try {
    const ov = await systemApi.overview();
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
    const rows = await catalogApi.layoutRank(10, algo);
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


export function bindHome() {
  // 首页
  $('#rankAlgo').addEventListener('change', loadRank);
  $('#rankRefresh').addEventListener('click', loadRank);
}
