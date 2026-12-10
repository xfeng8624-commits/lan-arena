/* 传输层：只做 HTTP 请求，不含任何游戏逻辑 */
const Net = {
  async get(url) {
    const r = await fetch(url, { cache: 'no-store' });
    return r.json();
  },
  async post(url, body) {
    const r = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body || {})
    });
    try { return await r.json(); } catch (e) { return { ok: false, error: 'network' }; }
  }
};
