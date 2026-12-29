import { UI } from '../ui.js';

export function tourButton(layout, unit = null, actions = {}) {
  const button = UI.el('button', { class: 'btn btn-primary tour-open', text: '3D 看房 · 室内全景' });
  if (!layout.rooms?.some((r) => r.access === -1)) {
    button.disabled = true;
    button.title = '该自定义图纸未配置门窗连接';
  }
  button.onclick = async () => {
    button.disabled = true;
    try {
      const { openTour } = await import('./viewer.js');
      if (button.isConnected) openTour(layout, unit, actions);
    } catch (error) {
      console.error(error);
      UI.toast('无法打开三维视图，请检查浏览器 WebGL 2 支持。仍可查看二维图。', true);
    } finally {
      button.disabled = false;
    }
  };
  return button;
}
