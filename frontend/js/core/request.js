const base = '';

async function request(method, path, body) {
  const opt = { method, headers: {} };
  if (body !== undefined) {
    opt.headers['Content-Type'] = 'application/json';
    opt.body = JSON.stringify(body);
  }
  let res;
  try {
    res = await fetch(base + path, opt);
  } catch (e) {
    throw new Error('无法连接到服务，请确认后端已启动');
  }
  let json;
  try {
    json = await res.json();
  } catch (e) {
    throw new Error(`响应解析失败（HTTP ${res.status}）`);
  }
  if (!res.ok || json.success === false || json.ok === false) {
    throw new Error(json.message || json.error || `请求失败（HTTP ${res.status}）`);
  }
  return json.data;
}

const get = (p) => request('GET', p);
const post = (p, b) => request('POST', p, b || {});
const put = (p, b) => request('PUT', p, b || {});
const del = (p) => request('DELETE', p);

/** 把对象转成查询串，跳过空值 */
function qs(params) {
  const parts = [];
  Object.keys(params || {}).forEach((k) => {
    const v = params[k];
    if (v === undefined || v === null || v === '') return;
    parts.push(`${encodeURIComponent(k)}=${encodeURIComponent(v)}`);
  });
  return parts.length ? '?' + parts.join('&') : '';
}

export { get, post, put, del, qs };
