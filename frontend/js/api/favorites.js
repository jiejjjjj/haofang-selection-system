import { get, post, del } from '../core/request.js';

export const favoritesApi = {
  favorites: () => get('/api/favorites'),
  addFavorite: (uid) => post('/api/favorites', { unit_id: uid }),
  removeFavorite: (uid) => del(`/api/favorites/${uid}`),
};
