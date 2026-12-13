import { favoritesApi } from '../api/favorites.js';
import { UI } from '../ui.js';

export async function addFav(uid) {
  try {
    const r = await favoritesApi.addFavorite(uid);
    UI.toast(r.duplicated ? '该房源已在收藏中' : '已加入收藏');
  } catch (e) { UI.toast(e.message, true); }
}
