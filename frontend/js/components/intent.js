import { UI } from '../ui.js';
import { unitsApi } from '../api/units.js';

const { $, el } = UI;
let version = 0;

export function intentButton(unit, showDetail) {
  const button = el('button', { class: 'btn btn-ghost' });
  function refresh() {
    button.disabled = !unit.intent_at && (unit.status !== '在售' || unit.sold);
    button.textContent = button.disabled ? '不可选房' : unit.intent_at ? '取消意向' : '意向选房';
  }
  refresh();
  button.onclick = async () => {
    const selected = !unit.intent_at;
    const room = unit.building_name + ' ' + unit.room_no + '室';
    if (
      !confirm(
        selected
          ? '确认将 ' + room + ' 加入意向房源？登记意向不会锁定房源。'
          : '确认取消 ' + room + ' 的选房意向？',
      )
    )
      return;
    button.disabled = true;
    try {
      const record = await unitsApi.setIntent(unit.id, selected);
      unit.intent_at = record.intent_at;
      UI.toast(selected ? '选房成功，可在「在线选房」查看记录' : '已取消选房意向');
      renderIntentions(showDetail);
    } catch (error) {
      UI.toast(error.message, true);
    } finally {
      refresh();
    }
  };
  return button;
}

export async function renderIntentions(showDetail) {
  const list = $('#intentList');
  const current = ++version;
  try {
    const rows = await unitsApi.intentions();
    if (current !== version) return;
    list.replaceChildren(
      ...rows.map((u) =>
        el('div', { class: 'intent-row' }, [
          el('div', {}, [
            el('strong', { text: u.project_name + ' ' + u.building_name + ' ' + u.room_no + '室' }),
            el('p', {
              text:
                u.status +
                ' · ' +
                (u.total_price / 10000).toFixed(1) +
                ' 万元 · ' +
                new Date(u.intent_at * 1000).toLocaleString('zh-CN') +
                ' 选中',
            }),
          ]),
          el('button', {
            class: 'btn btn-sm btn-primary',
            text: '查看房源',
            onclick: () => showDetail(u.id),
          }),
          intentButton(u, showDetail),
        ]),
      ),
    );
    if (!rows.length) list.textContent = '点击下方房号，在详情中选择「意向选房」。登记意向不会锁定房源。';
  } catch (error) {
    if (current === version) list.textContent = error.message;
  }
}
