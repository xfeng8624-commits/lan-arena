/* 学生端：键盘采集 -> 提交意图 -> 按快照重绘 */
(function () {
  const $ = id => document.getElementById(id);
  const TEAM_COLORS = ['#4a9eff', '#ff6b6b', '#6fcf97', '#f2c94c', '#bb6bd9', '#56ccf2'];

  let info = null;
  let token = null, myId = null, seq = 0;
  let snap = null;
  let smooth = {}, fx = [], prevHp = {}, prevAlive = {};
  let attack = false, dash = false;
  const keys = new Set();
  let selChar = 'liang', selTeam = null;
  let lastSend = 0;

  // ---------------- 界面 ----------------
  function buildChars() {
    const box = $('chars');
    box.innerHTML = '';
    info.chars.forEach(c => {
      const el = document.createElement('div');
      el.className = 'chr' + (c.id === selChar ? ' on' : '');
      el.dataset.id = c.id;
      el.innerHTML = '<div class="nm">' + c.name + '</div><div class="st">' + c.style + '</div>' +
        '<div class="bars">' +
        bar('体能', c.hp) + bar('速度', c.speed) + bar('伤害', c.dmg) +
        '</div>';
      el.onclick = () => {
        selChar = c.id;
        [...box.children].forEach(x => x.classList.toggle('on', x.dataset.id === c.id));
      };
      box.appendChild(el);
    });
  }

  function bar(label, v) {
    const w = Math.max(20, Math.min(100, (v - 0.9) / 0.3 * 100));
    return '<div class="bar"><i>' + label + '</i><u><b style="width:' + w + '%"></b></u></div>';
  }

  function buildTeams() {
    const box = $('teams');
    box.innerHTML = '';
    info.teams.forEach(t => {
      const el = document.createElement('button');
      el.className = 'tm';
      el.dataset.id = t.id;
      el.innerHTML = '<span class="dot" style="background:' + TEAM_COLORS[+t.id - 1] + '"></span>' +
        '第 ' + t.id + ' 组 <small data-cnt>' + t.count + '/5</small>';
      el.onclick = () => {
        if (el.classList.contains('full')) return;
        selTeam = t.id;
        [...box.children].forEach(x => x.classList.toggle('on', x.dataset.id === t.id));
      };
      box.appendChild(el);
    });
    if (!selTeam) {
      const first = box.querySelector('.tm:not(.full)');
      if (first) { selTeam = first.dataset.id; first.classList.add('on'); }
    }
  }

  function refreshTeams(counts) {
    if (!counts) return;
    [...$('teams').children].forEach(el => {
      const id = el.dataset.id;
      const n = counts[id] != null ? counts[id] : 0;
      const small = el.querySelector('[data-cnt]');
      if (small) small.textContent = n + '/5';
      const full = n >= 5;
      el.classList.toggle('full', full);
      if (full && selTeam === id) {
        selTeam = null;
        el.classList.remove('on');
      }
    });
    if (!selTeam && !$('login').classList.contains('hidden')) {
      const ok = $('teams').querySelector('.tm:not(.full)');
      if (ok) { selTeam = ok.dataset.id; ok.classList.add('on'); }
    }
  }

  function toast(msg) {
    const t = $('toast');
    t.textContent = msg;
    t.classList.add('on');
    clearTimeout(t._tm);
    t._tm = setTimeout(() => t.classList.remove('on'), 1800);
  }

  // ---------------- 加入 / 离开 ----------------
  async function doJoin() {
    const name = ($('nick').value || '').trim();
    if (!name) { $('err').textContent = '先填一个昵称'; return; }
    $('err').textContent = '';
    const r = await Net.post('/api/join', { name, team: selTeam, char: selChar });
    if (!r.ok) { $('err').textContent = r.error || '加入失败'; return; }
    token = r.token; myId = r.id; seq = 0;
    snap = r.state;
    smooth = {}; fx = []; prevHp = {}; prevAlive = {};
    seenEv.clear();
    $('feed').innerHTML = '';
    $('login').classList.add('hidden');
    $('hud').style.display = 'flex';
    $('board').classList.remove('hidden');
    $('feed').classList.remove('hidden');
    $('keys').classList.remove('hidden');
    if (Touch.enabled) { $('keys').classList.add('hidden'); Touch.show(true); }
    lastSend = 0;
  }

  async function doLeave(msg) {
    if (token) await Net.post('/api/leave', { token });
    token = null; myId = null; snap = null; smooth = {}; fx = [];
    $('login').classList.remove('hidden');
    $('hud').style.display = 'none';
    $('board').classList.add('hidden');
    $('feed').classList.add('hidden');
    $('keys').classList.add('hidden');
    if (Touch.enabled) Touch.show(false);
    if (msg) toast(msg);
  }

  // ---------------- 网络 ----------------
  async function poll() {
    try {
      if (!token) {
        snap = await Net.get('/api/state');
        refreshTeams(snap.counts);
        return;
      }
      let dx = (keys.has('d') ? 1 : 0) - (keys.has('a') ? 1 : 0);
      let dy = (keys.has('s') ? 1 : 0) - (keys.has('w') ? 1 : 0);
      if (Touch.enabled) {
        const t = Touch.consume();
        if (t.dx || t.dy) { dx = t.dx; dy = t.dy; }
        if (t.attack) attack = true;
        if (t.dash) dash = true;
      }
      const body = { token, seq: ++seq, dx, dy, attack, dash };
      attack = false; dash = false;
      const r = await Net.post('/api/input', body);
      if (!r.ok) {
        if (r.error === 'session') doLeave('会话已失效，请重新加入');
        return;
      }
      snap = r.state;
      feedTick();
      if (snap.mode === 'lobby' && snap.round >= info.config.rounds) {
        // 全部打完后自动回到登录
        if (token && !$('login').classList.contains('hidden')) { /* noop */ }
      }
    } catch (e) { /* 网络抖动忽略，下一次继续 */ }
  }

  // ---------------- 渲染循环 ----------------
  let lastFrame = performance.now();
  function frame(now) {
    const dt = Math.min(0.1, (now - lastFrame) / 1000);
    lastFrame = now;

    if (snap) {
      updateSmooth();
      updateFx(dt);
      Render.draw(snap, fx, myId, smooth);
      updateHud();
    }
    requestAnimationFrame(frame);
  }

  function updateSmooth() {
    const ids = new Set();
    (snap.players || []).forEach(p => {
      ids.add(p.id);
      if (!smooth[p.id]) { smooth[p.id] = { x: p.x, y: p.y }; }
      const s = smooth[p.id];
      const dist = Math.hypot(p.x - s.x, p.y - s.y);
      if (dist > 260) { s.x = p.x; s.y = p.y; }        // 重生等瞬移直接对齐
      else { s.x += (p.x - s.x) * 0.32; s.y += (p.y - s.y) * 0.32; }
    });
    Object.keys(smooth).forEach(k => { if (!ids.has(k)) delete smooth[k]; });
  }

  function updateFx(dt) {
    (snap.players || []).forEach(p => {
      const ph = prevHp[p.id];
      if (ph !== undefined && p.hp < ph - 0.5) {
        fx.push({ x: p.x, y: p.y - 58, text: '-' + Math.round(ph - p.hp), life: 0.85, max: 0.85, color: '#ff9a5c' });
        if (p.id === myId && ph - p.hp >= 8) hurtFlash();
      }
      prevHp[p.id] = p.hp;
      if (prevAlive[p.id] === true && p.alive === false) {
        fx.push({ x: p.x, y: p.y - 58, text: '击倒', life: 1.1, max: 1.1, color: '#ffd166', big: true });
      }
      prevAlive[p.id] = p.alive;
    });
    for (let i = fx.length - 1; i >= 0; i--) {
      fx[i].life -= dt;
      if (fx[i].life <= 0) fx.splice(i, 1);
    }
  }

  // ---------------- 击杀播报 / 受击反馈 ----------------
  const FEED_OK = new Set(['knockdown', 'first_blood', 'streak', 'gold_spawn', 'battle_start', 'battle_end']);
  const FEED_TEXT = {
    knockdown: e => '击倒  ' + e.a + ' → ' + e.b,
    first_blood: e => '首杀  ' + e.a + '  +1',
    streak: e => '连杀  ' + e.a + '  ×' + e.n,
    gold_spawn: () => '中场金箱刷新',
    battle_start: () => '开战',
    battle_end: () => '本局结束'
  };
  let seenEv = new Set();

  function feedTick() {
    const tag = (snap.round || 0) + ':' + (snap.phase || '');
    (snap.events || []).forEach(e => {
      if (!FEED_OK.has(e.type)) return;
      const k = tag + '|' + e.t + '|' + e.type + '|' + e.a + '|' + e.b + '|' + e.n;
      if (seenEv.has(k)) return;
      seenEv.add(k);
      pushFeed((FEED_TEXT[e.type] || (() => e.type))(e), e.type);
    });
    if (seenEv.size > 500) seenEv.clear();
  }

  function pushFeed(text, type) {
    const box = $('feed');
    if (!box || box.classList.contains('hidden')) return;
    const el = document.createElement('div');
    el.className = 'li ' + (type || '');
    el.textContent = text;
    box.appendChild(el);
    while (box.children.length > 5) box.removeChild(box.firstChild);
    setTimeout(() => {
      el.classList.add('out');
      setTimeout(() => el.remove(), 460);
    }, 4200);
  }

  function hurtFlash() {
    const f = $('flash');
    if (f) {
      f.classList.remove('on');
      void f.offsetWidth;
      f.classList.add('on');
    }
    const cv = $('cv');
    if (cv) {
      cv.classList.remove('shake');
      void cv.offsetWidth;
      cv.classList.add('shake');
    }
  }

  const PHASE_TEXT = { lobby: '等待开局', practice: '命中练习', ready: '准备', battle: '对战中', result: '结算' };

  function updateHud() {
    const phase = snap.phase || 'lobby';
    const storm = snap.storm || {};
    $('hudPhase').textContent = ((PHASE_TEXT[phase] || phase) + (storm.on ? ' · 缩圈' : ''));
    $('hudRound').textContent = snap.mode === 'match' ? (snap.round + '/' + snap.rounds) : '练习';
    const clock = $('hudClock');
    const t = Math.ceil(snap.ends_in || 0);
    $('hudTime').textContent = (snap.ends_in > 0) ? fmt(t) : '--:--';
    clock.classList.toggle('warn', (snap.ends_in > 0 && snap.ends_in <= 10) || !!storm.on);

    const me = (snap.players || []).find(p => p.id === myId);
    if (me) {
      const wpn = me.weapon === 'epic' ? '重刃' : (me.weapon ? '长棍' : '');
      $('hudMe').innerHTML = '第 <em>' + me.team + '</em> 组 · ' + me.name +
        (me.streak >= 2 ? ' · 连杀 <em>×' + me.streak + '</em>' : '') +
        (wpn ? ' · ' + wpn : '') +
        ' · 击倒 <em>' + me.kills + '</em>';
    } else {
      $('hudMe').textContent = '场上 ' + snap.online + ' 人';
    }

    const rows = $('boardRows');
    rows.innerHTML = '';
    (snap.teams || []).forEach(t => {
      const el = document.createElement('div');
      el.className = 'row' + (t.rank === 1 && t.score > 0 ? ' top1' : '');
      el.innerHTML = '<span class="dot" style="background:' + TEAM_COLORS[+t.team - 1] + '"></span>' +
        '<span class="nm">第 ' + t.team + ' 组</span><span class="sc">' + t.score + '</span>';
      rows.appendChild(el);
    });
  }

  function fmt(sec) {
    sec = Math.max(0, sec);
    const m = Math.floor(sec / 60), s = sec % 60;
    return (m < 10 ? '0' : '') + m + ':' + (s < 10 ? '0' : '') + s;
  }

  // ---------------- 键盘 ----------------
  const MAP = { w: 'w', a: 'a', s: 's', d: 'd', arrowup: 'w', arrowleft: 'a', arrowdown: 's', arrowright: 'd' };

  window.addEventListener('keydown', e => {
    const k = e.key.toLowerCase();
    if (MAP[k]) { keys.add(MAP[k]); e.preventDefault(); return; }
    if (k === 'j') { if (!e.repeat) attack = true; e.preventDefault(); return; }
    if (k === 'k') { if (!e.repeat) dash = true; e.preventDefault(); return; }
    if (k === 'escape' && token) { doLeave('已离开房间'); }
    if (k === 'enter' && !token && !$('login').classList.contains('hidden')) doJoin();
  });

  window.addEventListener('keyup', e => {
    const k = e.key.toLowerCase();
    if (MAP[k]) { keys.delete(MAP[k]); e.preventDefault(); }
  });

  window.addEventListener('blur', () => keys.clear());
  document.addEventListener('visibilitychange', () => { if (document.hidden) keys.clear(); });

  $('joinBtn').onclick = doJoin;

  // ---------------- 启动 ----------------
  (async function boot() {
    info = await Net.get('/api/info');
    buildChars();
    buildTeams();
    Touch.init();
    Render.init($('cv'));
    requestAnimationFrame(frame);
    setInterval(poll, 130);
  })();
})();