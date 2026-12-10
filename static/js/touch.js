/* 触摸层：虚拟摇杆 + 攻击/闪避按钮，只产出意图，不做任何判定 */
const Touch = (function () {
  const state = { dx: 0, dy: 0, attack: false, dash: false };
  let enabled = false;
  let stick, knob, active = false, pid = null, cx = 0, cy = 0;
  const R = 36, DEAD = 0.3;

  function probe() {
    const q = location.search;
    return ('ontouchstart' in window) || (navigator.maxTouchPoints || 0) > 0 || /[?&]touch=1/.test(q);
  }

  function center() {
    const r = stick.getBoundingClientRect();
    cx = r.left + r.width / 2;
    cy = r.top + r.height / 2;
  }

  function knobTo(x, y) {
    knob.style.transform = 'translate(-50%,-50%) translate(' + x + 'px,' + y + 'px)';
  }

  function follow(x, y) {
    let dx = x - cx, dy = y - cy;
    const d = Math.hypot(dx, dy);
    if (d > R) { dx = dx / d * R; dy = dy / d * R; }
    knobTo(dx, dy);
    const nx = dx / R, ny = dy / R;
    state.dx = Math.abs(nx) > DEAD ? Math.sign(nx) : 0;
    state.dy = Math.abs(ny) > DEAD ? Math.sign(ny) : 0;
  }

  function release() {
    active = false; pid = null;
    state.dx = state.dy = 0;
    knobTo(0, 0);
    stick.classList.remove('on');
  }

  function bindStick() {
    stick.addEventListener('pointerdown', e => {
      active = true; pid = e.pointerId;
      stick.classList.add('on');
      center();
      follow(e.clientX, e.clientY);
      try { stick.setPointerCapture(pid); } catch (err) {}
      e.preventDefault();
    });
    stick.addEventListener('pointermove', e => {
      if (!active || e.pointerId !== pid) return;
      follow(e.clientX, e.clientY);
      e.preventDefault();
    });
    ['pointerup', 'pointercancel'].forEach(t =>
      stick.addEventListener(t, e => { if (e.pointerId === pid) release(); }));
  }

  function bindButton(id, key) {
    const el = document.getElementById(id);
    if (!el) return;
    const down = e => { state[key] = true; el.classList.add('on'); e.preventDefault(); };
    const up = e => { el.classList.remove('on'); e.preventDefault(); };
    el.addEventListener('pointerdown', down);
    ['pointerup', 'pointercancel', 'pointerleave'].forEach(t => el.addEventListener(t, up));
    el.addEventListener('contextmenu', e => e.preventDefault());
  }

  return {
    get enabled() { return enabled; },

    init() {
      enabled = probe();
      if (!enabled) return;
      stick = document.getElementById('stick');
      knob = document.getElementById('knob');
      if (!stick || !knob) return;
      document.body.classList.add('touchmode');
      const sub = document.querySelector('.card .sub');
      if (sub) sub.innerHTML = '选择小组、角色并填写昵称。上场后左手<b>摇杆</b>移动，右手<b>攻击</b>、<b>闪避</b>。';
      bindStick();
      bindButton('btnAtk', 'attack');
      bindButton('btnDash', 'dash');
      const fs = document.getElementById('btnFs');
      if (fs) fs.onclick = () => {
        const d = document.documentElement;
        if (document.fullscreenElement) document.exitFullscreen();
        else if (d.requestFullscreen) d.requestFullscreen().catch(() => {});
      };
      window.addEventListener('orientationchange', () => setTimeout(() => { center(); knobTo(0, 0); }, 250));
      // 手机上不要弹出长按菜单、不要橡皮筋滚动
      document.addEventListener('gesturestart', e => e.preventDefault());
      document.addEventListener('touchmove', e => {
        if (e.target.closest && e.target.closest('.card')) return;   // 登录卡片允许滚动
        e.preventDefault();
      }, { passive: false });
    },

    show(on) {
      const box = document.getElementById('touch');
      if (box) box.classList.toggle('hidden', !(enabled && on));
      if (enabled && on) setTimeout(center, 60);
    },

    /** 取走这一帧的触摸意图（攻击、闪避是瞬时信号） */
    consume() {
      const out = { dx: state.dx, dy: state.dy, attack: state.attack, dash: state.dash };
      state.attack = false;
      state.dash = false;
      return out;
    }
  };
})();
